"""
The Door Stoppers calendar.

One shared list of events (stored in the bot's config) feeds:
  * the Calendar page on the dashboard (Google Calendar style), and
  * a silent sticky message in a Discord channel with a calendar picture,
    buttons and date pickers so members can add or change events there too.

Every change from either side bumps a revision number, re-draws the sticky
message and is picked up by the open dashboard page within a few seconds.
Bot-side code only; the web routes live in dashboard.py.
"""
import asyncio
import calendar as pycal
import copy
import io
import os
import re
import time
import uuid
from datetime import date, datetime, timedelta, timezone

import discord

try:
    from PIL import Image, ImageDraw, ImageFont
    HAVE_PIL = True
except Exception:  # Pillow missing: the channel falls back to a text calendar
    HAVE_PIL = False

try:
    from zoneinfo import ZoneInfo
except Exception:
    ZoneInfo = None

B = None  # the bot module, set by init()


def init(bot_module):
    global B
    B = bot_module


# ---------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------
TYPES = [
    {"key": "gig", "name": "Show / Gig", "color": "#F4B63F", "emoji": "🟡"},
    {"key": "rehearsal", "name": "Rehearsal", "color": "#7B61D9", "emoji": "🟣"},
    {"key": "release", "name": "Release", "color": "#E8576B", "emoji": "🔴"},
    {"key": "merch", "name": "Merch", "color": "#2FA6A0", "emoji": "🟢"},
    {"key": "meeting", "name": "Meeting", "color": "#3E8EDE", "emoji": "🔵"},
    {"key": "other", "name": "Other", "color": "#8A8496", "emoji": "⚪"},
]
TYPE_BY_KEY = {t["key"]: t for t in TYPES}
REPEATS = ("none", "weekly", "monthly", "yearly")
CAL_MARK = "📅 Calendar"
CAL_MARK_B = "-# 📅 Calendar dates"
MAX_EVENTS = 800
TZ_CHOICES = ["Asia/Manila", "Asia/Singapore", "Asia/Tokyo", "Asia/Dubai", "Europe/London", "America/New_York",
              "America/Chicago", "America/Los_Angeles", "Australia/Sydney", "UTC"]

DEFAULTS = {
    "channel_id": "",
    "message_id": "",
    "message2_id": "",
    "rev": 1,
    "tz": "Asia/Manila",
    "who": "everyone",          # everyone | roles
    "roles": [],                # role ids that may add events when who == "roles"
    "digest": {"on": True, "time": "08:00", "ping_role": ""},
    "reminder_min": 60,         # 0 = off
    "events": [],
    "state": {"last_digest": "", "last_day": "", "reminded": []},
}

_lock = None
_png_cache = {}
_sched = {"running": False, "dirty": False, "repost": False}


# ---------------------------------------------------------------------
# Config helpers
# ---------------------------------------------------------------------
def cal(cfg):
    c = cfg.setdefault("calendar", {})
    for k, v in DEFAULTS.items():
        if k not in c:
            c[k] = copy.deepcopy(v)
    for k, v in DEFAULTS["digest"].items():
        c["digest"].setdefault(k, v)
    for k, v in DEFAULTS["state"].items():
        c["state"].setdefault(k, v)
    return c


async def get_cal():
    return cal(await B.get_config())


def tzinfo(c):
    name = c.get("tz") or "Asia/Manila"
    if ZoneInfo:
        try:
            return ZoneInfo(name)
        except Exception:
            pass
    if name == "Asia/Manila":
        return timezone(timedelta(hours=8))
    return timezone.utc


def now_local(c):
    return datetime.now(tzinfo(c))


def today_date(c):
    return now_local(c).date()


def site_url():
    return (os.getenv("SITE_URL") or os.getenv("RENDER_EXTERNAL_URL") or "").rstrip("/")


# ---------------------------------------------------------------------
# Dates, times and text
# ---------------------------------------------------------------------
def D(s):
    y, m, d = (int(x) for x in s.split("-"))
    return date(y, m, d)


def valid_date(s):
    try:
        D(s)
        return True
    except Exception:
        return False


def fmt_time(t):
    h, m = (int(x) for x in t.split(":"))
    return f"{h % 12 or 12}:{m:02d} {'AM' if h < 12 else 'PM'}"


def fmt_short_time(t):
    h, m = (int(x) for x in t.split(":"))
    return f"{h % 12 or 12}{'' if m == 0 else ':%02d' % m}{'a' if h < 12 else 'p'}"


def fmt_day(d, long=False):
    if long:
        return f"{d.strftime('%A')}, {d.day} {d.strftime('%B %Y')}"
    return f"{d.strftime('%a')} {d.day} {d.strftime('%b')}"


def when_text(ev, day=None):
    s = D(ev["date"])
    if ev.get("all_day"):
        if ev.get("end_date"):
            e = D(ev["end_date"])
            return f"{fmt_day(s)} to {fmt_day(e)} · All day"
        return f"{fmt_day(s, True)} · All day"
    end = f" – {fmt_time(ev['end'])}" if ev.get("end") else ""
    return f"{fmt_day(s, True)} · {fmt_time(ev['start'])}{end}"


def parse_type(text):
    t = (text or "").strip().lower()
    if not t:
        return "other"
    for ty in TYPES:
        if t == ty["key"] or ty["name"].lower().startswith(t) or ty["key"].startswith(t):
            return ty["key"]
    if "show" in t or "gig" in t or "concert" in t:
        return "gig"
    return "other"


_T = re.compile(r"^\s*(\d{1,2})(?::(\d{2}))?\s*([ap])?\.?m?\.?\s*$", re.I)


def _one_time(txt):
    m = _T.match(txt or "")
    if not m:
        return None
    h, mi, suf = int(m.group(1)), int(m.group(2) or 0), (m.group(3) or "").lower()
    if mi > 59 or h > 24:
        return None
    return h, mi, suf


def parse_time_text(text):
    """'7pm', '19:00', '7:30 PM - 9 PM', '' (all day) -> (all_day, start, end)."""
    t = (text or "").strip().lower()
    if not t or t in ("all day", "allday", "all-day", "whole day"):
        return True, "", ""
    parts = re.split(r"\s*(?:-|–|—|\bto\b|\buntil\b)\s*", t, maxsplit=1)
    a = _one_time(parts[0])
    if not a:
        raise ValueError("I couldn't read that time. Try 7:00 PM or 7pm - 9pm, or leave it empty for all day.")
    h, mi, suf = a
    b = None
    if len(parts) > 1 and parts[1].strip():
        b = _one_time(parts[1])
        if not b:
            raise ValueError("I couldn't read the end time. Try 7pm - 9pm.")
        if not suf and b[2]:
            suf = b[2]  # "7-9pm" means 7pm to 9pm
    if suf == "p" and h < 12:
        h += 12
    elif suf == "a" and h == 12:
        h = 0
    if h > 23:
        raise ValueError("That start time isn't valid.")
    start, end = f"{h:02d}:{mi:02d}", ""
    if b:
        h2, m2, s2 = b
        if s2 == "p" and h2 < 12:
            h2 += 12
        elif s2 == "a" and h2 == 12:
            h2 = 0
        elif not s2 and h2 < 12 and h2 * 60 + m2 <= h * 60 + mi:
            h2 += 12
        if h2 > 23:
            raise ValueError("That end time isn't valid.")
        end = f"{h2:02d}:{m2:02d}"
        if end <= start:
            raise ValueError("The end time must be after the start time.")
    return False, start, end


_MONTHS = {n[:3].lower(): i for i, n in enumerate(pycal.month_name) if n}


def parse_date_text(text, today):
    """'2026-12-05', '12/5', 'Dec 5', '5 Dec 2026', 'today', 'tomorrow' -> date."""
    t = (text or "").strip().lower().rstrip(".")
    if t == "today":
        return today
    if t == "tomorrow":
        return today + timedelta(days=1)
    y = mo = d = None
    m = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", t)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if y is None:
        m = re.fullmatch(r"(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?", t)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            mo, d = (b, a) if a > 12 else (a, b)
            if m.group(3):
                y = int(m.group(3))
                y += 2000 if y < 100 else 0
    if mo is None:
        m = re.fullmatch(r"([a-z]{3,9})\s+(\d{1,2})(?:,?\s+(\d{4}))?", t)
        if m and m.group(1)[:3] in _MONTHS:
            mo, d = _MONTHS[m.group(1)[:3]], int(m.group(2))
            y = int(m.group(3)) if m.group(3) else None
        else:
            m = re.fullmatch(r"(\d{1,2})\s+([a-z]{3,9})(?:,?\s+(\d{4}))?", t)
            if m and m.group(2)[:3] in _MONTHS:
                mo, d = _MONTHS[m.group(2)[:3]], int(m.group(1))
                y = int(m.group(3)) if m.group(3) else None
    if mo is None:
        raise ValueError("I couldn't read that date. Try 2026-12-05 or Dec 5.")
    try:
        if y is None:
            out = date(today.year, mo, d)
            if out < today - timedelta(days=30):
                out = date(today.year + 1, mo, d)
            return out
        return date(y, mo, d)
    except ValueError:
        raise ValueError("That date doesn't exist. Try 2026-12-05 or Dec 5.")


# ---------------------------------------------------------------------
# Events
# ---------------------------------------------------------------------
_HHMM = re.compile(r"([01]\d|2[0-3]):[0-5]\d")


def clean_event(data):
    title = (data.get("title") or "").strip()
    if not title:
        raise ValueError("Give the event a title.")
    if len(title) > 100:
        raise ValueError("The title can be up to 100 characters.")
    ds = (data.get("date") or "").strip()
    if not valid_date(ds):
        raise ValueError("Pick a valid date.")
    all_day = bool(data.get("all_day"))
    start = (data.get("start") or "").strip()
    end = (data.get("end") or "").strip()
    end_date = (data.get("end_date") or "").strip()
    repeat = data.get("repeat") if data.get("repeat") in REPEATS else "none"
    if all_day:
        start = end = ""
        if end_date:
            if not valid_date(end_date):
                raise ValueError("The end date isn't valid.")
            if D(end_date) < D(ds):
                raise ValueError("The end date can't be before the start date.")
            if (D(end_date) - D(ds)).days > 60:
                raise ValueError("Multi-day events can last up to 60 days.")
            if end_date == ds:
                end_date = ""
        if repeat != "none":
            end_date = ""
    else:
        end_date = ""
        if not _HHMM.fullmatch(start):
            raise ValueError("Add a start time, or turn on All day.")
        if end and not _HHMM.fullmatch(end):
            raise ValueError("The end time isn't valid.")
        if end and end <= start:
            raise ValueError("The end time must be after the start time.")
    return {
        "title": title, "date": ds, "end_date": end_date, "all_day": all_day, "start": start, "end": end,
        "type": data.get("type") if data.get("type") in TYPE_BY_KEY else "other",
        "desc": (data.get("desc") or "").strip()[:1000], "location": (data.get("location") or "").strip()[:120],
        "repeat": repeat,
    }


def _matches(rep, s, day):
    if day < s:
        return False
    if rep == "weekly":
        return day.weekday() == s.weekday()
    if rep == "monthly":
        return day.day == s.day
    if rep == "yearly":
        return (day.month, day.day) == (s.month, s.day)
    return False


def occurrences(c, d0, d1):
    """Every event shown on each day between d0 and d1 (inclusive)."""
    out = []
    for ev in c["events"]:
        try:
            s = D(ev["date"])
        except Exception:
            continue
        rep = ev.get("repeat", "none")
        if rep == "none":
            e = D(ev["end_date"]) if ev.get("end_date") and valid_date(ev["end_date"]) else s
            n = max(1, (e - s).days + 1)
            for i in range(n):
                day = s + timedelta(days=i)
                if d0 <= day <= d1:
                    out.append({**ev, "day": day.isoformat(), "span_i": i, "span_n": n})
        else:
            day = max(d0, s)
            while day <= d1:
                if _matches(rep, s, day):
                    out.append({**ev, "day": day.isoformat(), "span_i": 0, "span_n": 1})
                day += timedelta(days=1)
    out.sort(key=lambda o: (o["day"], 0 if o.get("all_day") else 1, o.get("start", ""), o["title"].lower()))
    return out


def by_day(occ):
    out = {}
    for o in occ:
        out.setdefault(o["day"], []).append(o)
    return out


def find_event(c, eid):
    return next((e for e in c["events"] if e["id"] == eid), None)


async def _commit(c):
    c["rev"] = int(c.get("rev", 0)) + 1
    await B.save_config()
    schedule(False)


async def add_event(data, by_id="", by_name=""):
    c = await get_cal()
    ev = clean_event(data)
    if len(c["events"]) >= MAX_EVENTS:
        raise ValueError("The calendar is full. Delete some old events first.")
    ev.update(id=uuid.uuid4().hex[:8], by_id=str(by_id), by_name=(by_name or "")[:40], created=int(time.time()))
    c["events"].append(ev)
    await _commit(c)
    return ev


async def update_event(eid, data):
    c = await get_cal()
    ev = find_event(c, eid)
    if not ev:
        raise ValueError("That event no longer exists.")
    ev.update(clean_event(data))
    await _commit(c)
    return ev


async def delete_event(eid):
    c = await get_cal()
    ev = find_event(c, eid)
    if not ev:
        return False
    c["events"].remove(ev)
    await _commit(c)
    return True


# ---------------------------------------------------------------------
# Who may do what in Discord
# ---------------------------------------------------------------------
def _is_manager(m):
    p = getattr(m, "guild_permissions", None)
    return bool(p and (p.administrator or p.manage_guild or p.manage_messages))


def _has_role(m, c):
    ids = {str(r.id) for r in getattr(m, "roles", [])}
    return any(str(r) in ids for r in c.get("roles", []))


def can_add(m, c):
    return c.get("who") == "everyone" or _is_manager(m) or _has_role(m, c)


def can_edit(m, c, ev):
    return _is_manager(m) or _has_role(m, c) or (can_add(m, c) and ev.get("by_id") == str(m.id))


# ---------------------------------------------------------------------
# Drawing the calendar picture (Pillow)
# ---------------------------------------------------------------------
_FONT_FILES = {
    False: ["DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans.ttf",
            "LiberationSans-Regular.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", "Arial.ttf"],
    True: ["DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
           "LiberationSans-Bold.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", "Arial Bold.ttf"],
}
_fonts = {}


def _font(size, bold=False):
    key = (size, bold)
    if key not in _fonts:
        f, real = None, True
        for p in _FONT_FILES[bold]:
            try:
                f = ImageFont.truetype(p, size)
                break
            except Exception:
                continue
        if f is None:
            real = False
            try:
                f = ImageFont.load_default(size=size)
            except TypeError:
                f = ImageFont.load_default()
        _fonts[key] = (f, bold and not real)
    return _fonts[key]


def _hex(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _mix(h, t=0.82):
    r, g, b = _hex(h)
    return (int(r + (255 - r) * t), int(g + (255 - g) * t), int(b + (255 - b) * t))


def _ink_on(h):
    r, g, b = _hex(h)
    return (26, 21, 33) if (0.299 * r + 0.587 * g + 0.114 * b) > 150 else (255, 255, 255)


def _text(d, xy, s, size, fill, bold=False, anchor="la"):
    f, fake = _font(size, bold)
    d.text(xy, s, font=f, fill=fill, anchor=anchor, stroke_width=1 if fake else 0, stroke_fill=fill)


def _width(d, s, size, bold=False):
    return d.textlength(s, font=_font(size, bold)[0])


def _fit(d, s, size, maxw, bold=False):
    if _width(d, s, size, bold) <= maxw:
        return s
    while s and _width(d, s + "…", size, bold) > maxw:
        s = s[:-1]
    return s.rstrip() + "…"


def _door(d, x, y, w, h, color, lw):
    d.rectangle([x, y, x + w, y + h], outline=color, width=lw)
    px0, px1 = x + w * 0.22, x + w * 0.78
    for (a, b) in ((0.12, 0.47), (0.53, 0.88)):
        y0, y1 = y + h * a, y + h * b
        d.rectangle([px0, y0, px1, y1], outline=color, width=max(1, lw - 1))
        d.line([px0, y0, px1, y1], fill=color, width=max(1, lw - 1))
        d.line([px1, y0, px0, y1], fill=color, width=max(1, lw - 1))
    kx, ky, kr = x + w * 0.89, y + h * 0.5, max(3, w * 0.045)
    d.ellipse([kx - kr, ky - kr, kx + kr, ky + kr], outline=color, width=max(1, lw - 1))


def render_png(weeks, occ_by_day, y, m, today):
    W, PAD, HEAD, WD, ROW, LEG = 1200, 20, 118, 44, 156, 64
    n = len(weeks)
    H = HEAD + WD + n * ROW + LEG
    img = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(img)
    plum, grey, line = (26, 21, 33), (112, 117, 122), (218, 220, 224)
    d.rectangle([0, 0, W, 9], fill=_hex("#F4B63F"))
    _door(d, PAD + 12, 30, 40, 62, plum, 4)
    month = pycal.month_name[m]
    _text(d, (PAD + 74, 26), month, 50, plum, True)
    _text(d, (PAD + 74 + _width(d, month, 50, True) + 14, 38), str(y), 40, grey)
    _text(d, (PAD + 76, 84), "The Door Stoppers calendar", 22, grey)
    pill = "Synced with the website"
    pw = _width(d, pill, 20) + 52
    d.rounded_rectangle([W - PAD - pw, 38, W - PAD, 78], radius=20, fill=(241, 238, 245))
    d.ellipse([W - PAD - pw + 16, 52, W - PAD - pw + 28, 64], fill=_hex("#23855A"))
    _text(d, (W - PAD - pw + 38, 58), pill, 20, (60, 64, 67), anchor="lm")

    colw = (W - 2 * PAD) / 7
    gx0, gy0 = PAD, HEAD + WD
    for i, name in enumerate(("SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT")):
        _text(d, (PAD + colw * (i + 0.5), HEAD + WD / 2), name, 19, grey, True, anchor="mm")
    for r, week in enumerate(weeks):
        for ci, day in enumerate(week):
            x0, y0 = gx0 + ci * colw, gy0 + r * ROW
            if day.month != m:
                d.rectangle([x0, y0, x0 + colw, y0 + ROW], fill=(248, 249, 250))
            cx = x0 + colw / 2
            label = f"{day.strftime('%b')} {day.day}" if day.day == 1 else str(day.day)
            if day == today:
                rr = 22 if day.day != 1 else 30
                d.rounded_rectangle([cx - max(rr, _width(d, label, 26, True) / 2 + 12), y0 + 7, cx + max(rr, _width(d, label, 26, True) / 2 + 12), y0 + 49],
                                    radius=21, fill=_hex("#F4B63F"))
                _text(d, (cx, y0 + 28), label, 26, plum, True, anchor="mm")
            else:
                _text(d, (cx, y0 + 28), label, 26, (60, 64, 67) if day.month == m else (154, 160, 166), day.day == 1, anchor="mm")
            evs = occ_by_day.get(day.isoformat(), [])
            show = evs if len(evs) <= 3 else evs[:2]
            cy = y0 + 56
            for o in show:
                col = TYPE_BY_KEY.get(o.get("type"), TYPE_BY_KEY["other"])["color"]
                bx0, bx1 = x0 + 6, x0 + colw - 6
                if o.get("all_day"):
                    d.rounded_rectangle([bx0, cy, bx1, cy + 28], radius=6, fill=_hex(col))
                    _text(d, (bx0 + 9, cy + 14), _fit(d, o["title"], 19, bx1 - bx0 - 18, True), 19, _ink_on(col), True, anchor="lm")
                else:
                    d.rounded_rectangle([bx0, cy, bx1, cy + 28], radius=6, fill=_mix(col))
                    d.rounded_rectangle([bx0, cy, bx0 + 6, cy + 28], radius=3, fill=_hex(col))
                    t = f"{fmt_short_time(o['start'])} {o['title']}"
                    _text(d, (bx0 + 14, cy + 14), _fit(d, t, 19, bx1 - bx0 - 22), 19, plum, anchor="lm")
                cy += 32
            if len(evs) > 3:
                _text(d, (x0 + 12, cy + 14), f"+{len(evs) - 2} more", 19, (95, 99, 104), True, anchor="lm")
    for r in range(n + 1):
        d.line([gx0, gy0 + r * ROW, gx0 + 7 * colw, gy0 + r * ROW], fill=line, width=2)
    for ci in range(8):
        d.line([gx0 + ci * colw, gy0, gx0 + ci * colw, gy0 + n * ROW], fill=line, width=2)

    lx, ly = PAD + 4, gy0 + n * ROW + 32
    for t in TYPES:
        d.rounded_rectangle([lx, ly - 8, lx + 16, ly + 8], radius=4, fill=_hex(t["color"]))
        _text(d, (lx + 26, ly), t["name"], 20, (60, 64, 67), anchor="lm")
        lx += 26 + _width(d, t["name"], 20) + 34
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return buf.getvalue()


def text_month(weeks, occ_by_day, m, today):
    """Plain-text fallback when Pillow is not installed."""
    rows = ["Su  Mo  Tu  We  Th  Fr  Sa"]
    for week in weeks:
        cells = []
        for day in week:
            if day.month != m:
                cells.append("  ")
                continue
            mark = "*" if occ_by_day.get(day.isoformat()) else ("•" if day == today else " ")
            cells.append(f"{day.day:2d}{mark}")
        rows.append(" ".join(cells))
    return "```\n" + "\n".join(rows) + "\n```\n`*` has events · `•` today"


# ---------------------------------------------------------------------
# Embeds and components
# ---------------------------------------------------------------------
def _ym(y, m):
    return f"{y:04d}-{m:02d}"


def _shift(y, m, k):
    t = y * 12 + (m - 1) + k
    return t // 12, t % 12 + 1


def upcoming_lines(c, today, limit=8, days=60):
    occ = [o for o in occurrences(c, today, today + timedelta(days=days)) if o.get("span_i", 0) == 0 or o["day"] == today.isoformat()]
    lines = []
    for o in occ[:limit]:
        dd = D(o["day"])
        label = "Today" if dd == today else "Tomorrow" if dd == today + timedelta(days=1) else fmt_day(dd)
        when = "All day" if o.get("all_day") else fmt_time(o["start"])
        lines.append(f"{TYPE_BY_KEY[o['type']]['emoji']} **{label}** · {when} · {o['title']}")
    if len(occ) > limit:
        lines.append(f"…and {len(occ) - limit} more. Open the month to see everything.")
    return lines


async def build_month(c, y, m, sticky=False):
    """Returns (embed, png_bytes_or_None, view) for the month y-m."""
    today = today_date(c)
    weeks = pycal.Calendar(firstweekday=6).monthdatescalendar(y, m)
    occ = occurrences(c, weeks[0][0], weeks[-1][-1])
    od = by_day(occ)
    png = None
    if HAVE_PIL:
        key = (c.get("rev"), y, m, today.isoformat())
        png = _png_cache.get(key)
        if png is None:
            png = await asyncio.to_thread(render_png, weeks, od, y, m, today)
            if len(_png_cache) > 8:
                _png_cache.clear()
            _png_cache[key] = png
    is_now = (y, m) == (today.year, today.month)
    if is_now:
        lines = upcoming_lines(c, today)
        head = "**Coming up**"
    else:
        first, last = date(y, m, 1), date(y, m, pycal.monthrange(y, m)[1])
        mo = occurrences(c, first, last)
        lines = [f"{TYPE_BY_KEY[o['type']]['emoji']} **{fmt_day(D(o['day']))}** · "
                 f"{'All day' if o.get('all_day') else fmt_time(o['start'])} · {o['title']}" for o in mo[:10]]
        if len(mo) > 10:
            lines.append(f"…and {len(mo) - 10} more.")
        head = f"**{pycal.month_name[m]} {y}**"
    body = "\n".join(lines) if lines else "Nothing planned yet. Press **Add event** or pick a date below."
    desc = f"{head}\n{body}"
    if not HAVE_PIL:
        desc = text_month(weeks, od, m, today) + "\n" + desc
    embed = discord.Embed(title="📅 The Door Stoppers Calendar", description=desc[:4000], color=0xF4B63F)
    if png:
        embed.set_image(url="attachment://calendar.png")
    embed.set_footer(text=f"{CAL_MARK} · always in sync with the website")
    return embed, png, build_view(c, y, m, od)


def build_view(c, y, m, od):
    ym = _ym(y, m)
    v = discord.ui.View(timeout=None)
    py, pm = _shift(y, m, -1)
    ny, nm = _shift(y, m, 1)
    v.add_item(discord.ui.Button(label="◀", style=discord.ButtonStyle.secondary, custom_id=f"tds:cal:go:{_ym(py, pm)}", row=0))
    v.add_item(discord.ui.Button(label="Today", style=discord.ButtonStyle.secondary, custom_id="tds:cal:go:today", row=0))
    v.add_item(discord.ui.Button(label="▶", style=discord.ButtonStyle.secondary, custom_id=f"tds:cal:go:{_ym(ny, nm)}", row=0))
    v.add_item(discord.ui.Button(label="Add event", emoji="➕", style=discord.ButtonStyle.success, custom_id="tds:cal:add:", row=0))
    url = site_url()
    if url:
        v.add_item(discord.ui.Button(label="Website", style=discord.ButtonStyle.link, url=f"{url}/admin/calendar", row=0))
    last = pycal.monthrange(y, m)[1]
    today = today_date(c)

    def opts(a, b):
        out = []
        for dn in range(a, b + 1):
            dd = date(y, m, dn)
            evs = od.get(dd.isoformat(), [])
            label = f"{dd.strftime('%a')}, {dd.strftime('%b')} {dn}" + (" (today)" if dd == today else "")
            desc = (f"{len(evs)} event{'s' if len(evs) != 1 else ''}: " + ", ".join(e["title"] for e in evs))[:100] if evs else "Nothing yet. Pick it to add an event."
            out.append(discord.SelectOption(label=label, value=dd.isoformat(), description=desc, emoji="📌" if evs else None))
        return out

    v.add_item(discord.ui.Select(custom_id=f"tds:cal:pick:{ym}:1", placeholder=f"📆 Pick a date · {pycal.month_abbr[m]} 1–16", options=opts(1, 16), row=1))
    v.add_item(discord.ui.Select(custom_id=f"tds:cal:pick:{ym}:2", placeholder=f"📆 Pick a date · {pycal.month_abbr[m]} 17–{last}", options=opts(17, last), row=2))
    seen, evopts = set(), []
    for o in sorted((o for lst in od.values() for o in lst), key=lambda o: (o["day"], o.get("start", ""))):
        if o["id"] in seen or o["day"][:7] != ym:
            continue
        seen.add(o["id"])
        evopts.append(discord.SelectOption(
            label=f"{D(o['day']).day} {pycal.month_abbr[m]} · {o['title']}"[:100], value=o["id"],
            description=(TYPE_BY_KEY[o["type"]]["name"] + " · " + ("All day" if o.get("all_day") else fmt_time(o["start"])))[:100],
            emoji=TYPE_BY_KEY[o["type"]]["emoji"]))
        if len(evopts) == 25:
            break
    if evopts:
        v.add_item(discord.ui.Select(custom_id=f"tds:cal:ev:{ym}", placeholder="✏️ Open or edit an event", options=evopts, row=3))
    return v


def _event_options(od, ym, m):
    seen, out = set(), []
    for o in sorted((o for lst in od.values() for o in lst), key=lambda o: (o["day"], o.get("start", ""))):
        if o["id"] in seen or o["day"][:7] != ym:
            continue
        seen.add(o["id"])
        out.append(discord.SelectOption(
            label=f"{D(o['day']).day} {pycal.month_abbr[m]} · {o['title']}"[:100], value=o["id"],
            description=(TYPE_BY_KEY[o["type"]]["name"] + " · " + ("All day" if o.get("all_day") else fmt_time(o["start"])))[:100],
            emoji=TYPE_BY_KEY[o["type"]]["emoji"]))
        if len(out) == 25:
            break
    return out


def _date_button(y, m, dn, od, today, row):
    dd = date(y, m, dn)
    has = bool(od.get(dd.isoformat()))
    style = discord.ButtonStyle.success if dd == today else (discord.ButtonStyle.primary if has else discord.ButtonStyle.secondary)
    return discord.ui.Button(label=f"{dd.strftime('%a')} {dn}", style=style, custom_id=f"tds:cal:day:{dd.isoformat()}", row=row)


def build_sticky_views(c, y, m, od):
    """The sticky calendar is two messages: the picture with the first 20 dates, then the remaining dates.
    Discord allows 25 buttons per message, so a month needs two. Pressing a date opens the add-event popup."""
    ym = _ym(y, m)
    today = today_date(c)
    last = pycal.monthrange(y, m)[1]
    a = discord.ui.View(timeout=None)
    py, pm = _shift(y, m, -1)
    ny, nm = _shift(y, m, 1)
    a.add_item(discord.ui.Button(label="◀", style=discord.ButtonStyle.secondary, custom_id=f"tds:cal:go:{_ym(py, pm)}", row=0))
    a.add_item(discord.ui.Button(label="Today", style=discord.ButtonStyle.secondary, custom_id="tds:cal:go:today", row=0))
    a.add_item(discord.ui.Button(label="▶", style=discord.ButtonStyle.secondary, custom_id=f"tds:cal:go:{_ym(ny, nm)}", row=0))
    a.add_item(discord.ui.Button(label="Add event", emoji="➕", style=discord.ButtonStyle.success, custom_id="tds:cal:add:", row=0))
    url = site_url()
    if url:
        a.add_item(discord.ui.Button(label="Website", style=discord.ButtonStyle.link, url=f"{url}/admin/calendar", row=0))
    for i, dn in enumerate(range(1, 21)):
        a.add_item(_date_button(y, m, dn, od, today, 1 + i // 5))
    b = discord.ui.View(timeout=None)
    for i, dn in enumerate(range(21, last + 1)):
        b.add_item(_date_button(y, m, dn, od, today, i // 5))
    evopts = _event_options(od, ym, m)
    if evopts:
        b.add_item(discord.ui.Select(custom_id=f"tds:cal:ev:{ym}", placeholder="✏️ Open or edit an event", options=evopts, row=3))
    return a, b


async def build_sticky(c):
    today = today_date(c)
    embed, png, _ = await build_month(c, today.year, today.month)
    weeks = pycal.Calendar(firstweekday=6).monthdatescalendar(today.year, today.month)
    od = by_day(occurrences(c, weeks[0][0], weeks[-1][-1]))
    a, b = build_sticky_views(c, today.year, today.month, od)
    text = f"{CAL_MARK_B} · tap a date to add an event or see what's on · 🟢 today · 🔵 has events"
    return embed, png, a, b, text


def event_embed(ev, saved=False):
    ty = TYPE_BY_KEY.get(ev.get("type"), TYPE_BY_KEY["other"])
    e = discord.Embed(title=("✅ Saved · " if saved else "") + ev["title"], color=int(ty["color"].lstrip("#"), 16))
    e.add_field(name="When", value=when_text(ev), inline=False)
    e.add_field(name="Type", value=f"{ty['emoji']} {ty['name']}", inline=True)
    if ev.get("repeat", "none") != "none":
        e.add_field(name="Repeats", value=ev["repeat"].capitalize(), inline=True)
    if ev.get("location"):
        e.add_field(name="Where", value=ev["location"], inline=True)
    if ev.get("desc"):
        e.add_field(name="Details", value=ev["desc"][:1000], inline=False)
    if ev.get("by_name"):
        e.set_footer(text=f"Added by {ev['by_name']}")
    return e


class EventModal(discord.ui.Modal):
    def __init__(self, ev=None, default_date=""):
        ttl = "Edit event" if ev else "Add an event"
        if not ev and valid_date(default_date or ""):
            ttl = f"New event · {fmt_day(D(default_date))}"
        super().__init__(title=ttl[:45], custom_id=f"tds:calm:{uuid.uuid4().hex[:8]}")
        self.ev = ev
        tt = ""
        if ev and not ev.get("all_day"):
            tt = fmt_time(ev["start"]) + (f" - {fmt_time(ev['end'])}" if ev.get("end") else "")
        self.f_title = discord.ui.TextInput(label="What's happening?", default=ev["title"] if ev else None, max_length=100, placeholder="Band rehearsal")
        self.f_date = discord.ui.TextInput(label="Date", default=(ev["date"] if ev else default_date) or None, max_length=20, placeholder="2026-12-05 or Dec 5")
        self.f_time = discord.ui.TextInput(label="Time (empty = all day)", default=tt or None, required=False, max_length=30, placeholder="7:00 PM - 9:00 PM")
        self.f_type = discord.ui.TextInput(label="Type", default=TYPE_BY_KEY.get(ev["type"], TYPE_BY_KEY["other"])["name"] if ev else None,
                                           required=False, max_length=20, placeholder="Gig, Rehearsal, Release, Merch, Meeting or Other")
        self.f_desc = discord.ui.TextInput(label="Details (optional)", style=discord.TextStyle.paragraph, default=ev.get("desc") if ev else None,
                                           required=False, max_length=500, placeholder="Where, who, what to bring…")
        for f in (self.f_title, self.f_date, self.f_time, self.f_type, self.f_desc):
            self.add_item(f)

    async def on_submit(self, interaction):
        try:
            c = await get_cal()
            today = today_date(c)
            day = parse_date_text(self.f_date.value, today)
            all_day, st, en = parse_time_text(self.f_time.value)
            data = {"title": self.f_title.value, "date": day.isoformat(), "all_day": all_day, "start": st, "end": en,
                    "type": parse_type(self.f_type.value), "desc": self.f_desc.value,
                    "location": self.ev.get("location", "") if self.ev else "",
                    "repeat": self.ev.get("repeat", "none") if self.ev else "none",
                    "end_date": self.ev.get("end_date", "") if self.ev else ""}
            if self.ev:
                live = find_event(c, self.ev["id"])
                if not live:
                    raise ValueError("That event was deleted while you were editing.")
                if not can_edit(interaction.user, c, live):
                    raise ValueError("You can only change events you added.")
                ev = await update_event(live["id"], data)
            else:
                if not can_add(interaction.user, c):
                    raise ValueError("You don't have permission to add events.")
                ev = await add_event(data, interaction.user.id, interaction.user.display_name)
        except ValueError as e:
            await interaction.response.send_message(f"⚠️ {e}", ephemeral=True)
            return
        await interaction.response.send_message(embed=event_embed(ev, saved=True), ephemeral=True)


# ---------------------------------------------------------------------
# Button and select handling
# ---------------------------------------------------------------------
async def _show(interaction, embed, view, png=None):
    is_eph = bool(interaction.message and interaction.message.flags.ephemeral)
    f = discord.File(io.BytesIO(png), "calendar.png") if png else None
    if is_eph:
        await interaction.response.defer()
        await interaction.edit_original_response(embed=embed, view=view, attachments=[f] if f else [])
    else:
        await interaction.response.defer(ephemeral=True)
        kw = {"file": f} if f else {}
        await interaction.followup.send(embed=embed, view=view, ephemeral=True, **kw)


async def _show_month(interaction, c, y, m):
    embed, png, view = await build_month(c, y, m)
    await _show(interaction, embed, view, png)


async def _show_day(interaction, c, iso):
    dd = D(iso)
    evs = occurrences(c, dd, dd)
    lines = [f"{TYPE_BY_KEY[o['type']]['emoji']} **{'All day' if o.get('all_day') else fmt_time(o['start'])}** · {o['title']}"
             + (f"\n　{o['location']}" if o.get("location") else "") for o in evs]
    e = discord.Embed(title=f"📆 {fmt_day(dd, True)}", color=0xF4B63F,
                      description="\n".join(lines) if lines else "Nothing planned for this day yet.")
    v = discord.ui.View(timeout=None)
    v.add_item(discord.ui.Button(label="Add event on this day", emoji="➕", style=discord.ButtonStyle.success, custom_id=f"tds:cal:add:{iso}", row=0))
    v.add_item(discord.ui.Button(label="Back to month", style=discord.ButtonStyle.secondary, custom_id=f"tds:cal:go:{iso[:7]}", row=0))
    seen = []
    for o in evs:
        if o["id"] not in [s["id"] for s in seen]:
            seen.append(o)
    if seen:
        v.add_item(discord.ui.Select(
            custom_id=f"tds:cal:ev:{iso[:7]}", placeholder="✏️ Open or edit an event", row=1,
            options=[discord.SelectOption(label=o["title"][:100], value=o["id"], emoji=TYPE_BY_KEY[o["type"]]["emoji"],
                                          description=("All day" if o.get("all_day") else fmt_time(o["start"]))) for o in seen[:25]]))
    await _show(interaction, e, v)


async def _show_event(interaction, c, eid):
    ev = find_event(c, eid)
    if not ev:
        await interaction.response.send_message("That event no longer exists.", ephemeral=True)
        return
    v = discord.ui.View(timeout=None)
    if can_edit(interaction.user, c, ev):
        v.add_item(discord.ui.Button(label="Edit", emoji="✏️", style=discord.ButtonStyle.primary, custom_id=f"tds:cal:edit:{eid}", row=0))
        v.add_item(discord.ui.Button(label="Delete", emoji="🗑️", style=discord.ButtonStyle.danger, custom_id=f"tds:cal:del:{eid}", row=0))
    v.add_item(discord.ui.Button(label="Back", style=discord.ButtonStyle.secondary, custom_id=f"tds:cal:dayv:{ev['date']}", row=0))
    await _show(interaction, event_embed(ev), v)


async def handle_interaction(interaction, cid):
    parts = cid.split(":")
    action = parts[2] if len(parts) > 2 else ""
    arg = ":".join(parts[3:])
    c = await get_cal()
    today = today_date(c)
    values = (interaction.data or {}).get("values") or []
    if action == "go":
        if arg == "today" or not re.fullmatch(r"\d{4}-\d{2}", arg):
            y, m = today.year, today.month
        else:
            y, m = int(arg[:4]), int(arg[5:7])
        await _show_month(interaction, c, y, m)
    elif action == "add":
        if not can_add(interaction.user, c):
            await interaction.response.send_message("Only selected roles can add events here. Ask an admin.", ephemeral=True)
            return
        await interaction.response.send_modal(EventModal(None, arg if valid_date(arg) else ""))
    elif action == "day" and valid_date(arg):
        if occurrences(c, D(arg), D(arg)):
            await _show_day(interaction, c, arg)
        elif can_add(interaction.user, c):
            await interaction.response.send_modal(EventModal(None, arg))
        else:
            await interaction.response.send_message("Only selected roles can add events here. Ask an admin.", ephemeral=True)
    elif action == "pick" and values and valid_date(values[0]):
        await _show_day(interaction, c, values[0])
        if not (interaction.message and interaction.message.flags.ephemeral):
            schedule(False)  # clears the picker's selection on the shared message
    elif action == "dayv" and valid_date(arg):
        await _show_day(interaction, c, arg)
    elif action == "ev" and values:
        await _show_event(interaction, c, values[0])
        if not (interaction.message and interaction.message.flags.ephemeral):
            schedule(False)
    elif action == "edit":
        ev = find_event(c, arg)
        if not ev:
            await interaction.response.send_message("That event no longer exists.", ephemeral=True)
        elif not can_edit(interaction.user, c, ev):
            await interaction.response.send_message("You can only change events you added.", ephemeral=True)
        else:
            await interaction.response.send_modal(EventModal(ev))
    elif action == "del":
        ev = find_event(c, arg)
        if not ev or not can_edit(interaction.user, c, ev):
            await interaction.response.send_message("You can't delete that event.", ephemeral=True)
            return
        v = discord.ui.View(timeout=None)
        v.add_item(discord.ui.Button(label="Yes, delete it", style=discord.ButtonStyle.danger, custom_id=f"tds:cal:delok:{arg}"))
        v.add_item(discord.ui.Button(label="Keep it", style=discord.ButtonStyle.secondary, custom_id=f"tds:cal:dayv:{ev['date']}"))
        await _show(interaction, discord.Embed(title=f"Delete “{ev['title']}”?", description="This removes it from the calendar and the website.", color=0xC93C4B), v)
    elif action == "delok":
        ev = find_event(c, arg)
        if ev and can_edit(interaction.user, c, ev):
            await delete_event(arg)
            await _show(interaction, discord.Embed(title="🗑️ Event deleted", color=0x23855A), discord.ui.View(timeout=None))
        else:
            await interaction.response.send_message("That event is already gone.", ephemeral=True)


# ---------------------------------------------------------------------
# Keeping the channel's sticky calendar up to date
# ---------------------------------------------------------------------
def _is_cal_message(m):
    if not (B.bot.user and m.author.id == B.bot.user.id):
        return False
    if (m.content or "").startswith(CAL_MARK_B):
        return True
    return any(e.footer and (e.footer.text or "").startswith(CAL_MARK) for e in m.embeds)


def schedule(repost=False):
    _sched["dirty"] = True
    _sched["repost"] = _sched["repost"] or repost
    if not _sched["running"]:
        _sched["running"] = True
        asyncio.ensure_future(_worker())


async def _worker():
    try:
        while _sched["dirty"]:
            _sched["dirty"] = False
            await asyncio.sleep(2.5 if _sched["repost"] else 1.2)
            if _sched["dirty"]:
                continue
            repost, _sched["repost"] = _sched["repost"], False
            await refresh(repost)
    except Exception as e:
        print(f"Calendar refresh error: {e}")
    finally:
        _sched["running"] = False


def _channel_id(c):
    s = str(c.get("channel_id") or "")
    return int(s) if s.isdigit() else 0


async def refresh(repost=False, force=False):
    """Edit the sticky calendar in place, or move it to the bottom of the channel."""
    global _lock
    if _lock is None:
        _lock = asyncio.Lock()
    c = await get_cal()
    cid = _channel_id(c)
    if not cid:
        return (False, "No calendar channel is set.")
    ch = await B._resolve_channel(cid)
    if not ch:
        return (False, "I can't see that channel.")
    async with _lock:
        embed, png, va, vb, text = await build_sticky(c)

        def file():
            return discord.File(io.BytesIO(png), "calendar.png") if png else None

        async def fetch(key):
            if c.get(key) and not force:
                try:
                    return await ch.fetch_message(int(c[key]))
                except Exception:
                    return None
            return None

        ma, mb = await fetch("message_id"), await fetch("message2_id")
        recent = [m async for m in ch.history(limit=1)]
        at_bottom = bool(mb and recent and recent[0].id == mb.id)
        if ma and mb and (at_bottom or not repost):
            try:
                kw = {"attachments": [file()]} if png else {}
                await ma.edit(embed=embed, view=va, **kw)
                await mb.edit(content=text, view=vb)
                return (True, "Calendar updated.")
            except Exception as e:
                print(f"Calendar edit failed, posting a new one: {e}")
        old = [m async for m in ch.history(limit=40) if _is_cal_message(m)]
        kw = {"file": file()} if png else {}
        new_a = await ch.send(embed=embed, view=va, silent=True, **kw)
        new_b = await ch.send(content=text, view=vb, silent=True)
        for m in old:
            try:
                await m.delete()
            except Exception:
                pass
        if c.get("message_id") != str(new_a.id) or c.get("message2_id") != str(new_b.id):
            c["message_id"], c["message2_id"] = str(new_a.id), str(new_b.id)
            await B.save_config()
        return (True, "Calendar posted.")


async def set_channel(channel_id):
    """Move the sticky calendar to another channel (or remove it when channel_id is empty)."""
    c = await get_cal()
    old = _channel_id(c)
    new = int(channel_id) if str(channel_id or "").isdigit() else 0
    if old and old != new:
        och = await B._resolve_channel(old)
        if och:
            async for m in och.history(limit=40):
                if _is_cal_message(m):
                    try:
                        await m.delete()
                    except Exception:
                        pass
    c["channel_id"] = str(new) if new else ""
    c["message_id"] = ""
    c["message2_id"] = ""
    await B.save_config()
    if new:
        return await refresh(force=True)
    return (True, "Calendar removed from Discord.")


def channel_id_now(cfg):
    return _channel_id(cal(cfg))


# ---------------------------------------------------------------------
# Daily digest, reminders and housekeeping
# ---------------------------------------------------------------------
async def _send(ch, c, embed=None, content=None):
    role = str(c["digest"].get("ping_role") or "")
    mentions = discord.AllowedMentions.none()
    if role.isdigit():
        content = f"<@&{role}> " + (content or "")
        mentions = discord.AllowedMentions(roles=[discord.Object(id=int(role))], everyone=False, users=False)
    await ch.send(content=content, embed=embed, allowed_mentions=mentions)


async def tick():
    c = await get_cal()
    cid = _channel_id(c)
    now = now_local(c)
    today = now.date()
    st = c["state"]
    changed = False
    if st.get("last_day") != today.isoformat():
        st["last_day"] = today.isoformat()
        cutoff = today - timedelta(days=400)
        keep = [e for e in c["events"] if e.get("repeat", "none") != "none" or (e.get("end_date") or e["date"]) >= cutoff.isoformat()]
        if len(keep) != len(c["events"]):
            c["events"] = keep
            c["rev"] += 1
        st["reminded"] = [k for k in st.get("reminded", []) if k.split("@")[-1] >= (today - timedelta(days=1)).isoformat()]
        changed = True
        if cid:
            schedule(False)  # new day: today's highlight moves
    if cid:
        ch = await B._resolve_channel(cid)
        occ = occurrences(c, today, today)
        dg = c["digest"]
        if ch and dg.get("on") and st.get("last_digest") != today.isoformat() and re.fullmatch(r"\d\d:\d\d", dg.get("time", "")):
            hh, mm = (int(x) for x in dg["time"].split(":"))
            start = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
            if start <= now <= start + timedelta(hours=4):
                st["last_digest"] = today.isoformat()
                changed = True
                if occ:
                    lines = [f"{TYPE_BY_KEY[o['type']]['emoji']} **{'All day' if o.get('all_day') else fmt_time(o['start'])}** · {o['title']}"
                             + (f" · {o['location']}" if o.get("location") else "") for o in occ]
                    e = discord.Embed(title=f"📅 Today · {fmt_day(today, True)}", description="\n".join(lines)[:4000], color=0xF4B63F)
                    await _send(ch, c, e)
                    schedule(True)  # keep the calendar at the bottom
        rem = int(c.get("reminder_min") or 0)
        if ch and rem > 0:
            for o in occ:
                if o.get("all_day"):
                    continue
                hh, mm = (int(x) for x in o["start"].split(":"))
                mins = (now.replace(hour=hh, minute=mm, second=0, microsecond=0) - now).total_seconds() / 60
                key = f"{o['id']}@{today.isoformat()}"
                if 0 <= mins <= rem and key not in st["reminded"]:
                    st["reminded"].append(key)
                    changed = True
                    left = max(1, int(round(mins)))
                    e = discord.Embed(title=f"⏰ {o['title']}", color=int(TYPE_BY_KEY[o['type']]['color'].lstrip('#'), 16),
                                      description=f"Starts at **{fmt_time(o['start'])}** · in {left} min" + (f"\n📍 {o['location']}" if o.get("location") else ""))
                    await _send(ch, c, e)
                    schedule(True)
    if changed:
        await B.save_config()


async def calendar_loop():
    await B.bot.wait_until_ready()
    while True:
        try:
            await tick()
        except Exception as e:
            print(f"Calendar loop error: {e}")
        await asyncio.sleep(30)


async def on_channel_message(message):
    """Called by the bot for every message: keeps the calendar at the bottom of its channel."""
    try:
        cfg = await B.get_config()
        if message.guild and message.channel.id == _channel_id(cal(cfg)) and message.author.id != B.bot.user.id:
            schedule(True)
    except Exception:
        pass



# ---------------------------------------------------------------------
# Slash commands: /calendar show, /calendar post, /calendar add
# ---------------------------------------------------------------------
def _parse_month(text, today):
    t = (text or "").strip().lower()
    if not t or t == "this":
        return today.year, today.month
    if t == "next":
        return _shift(today.year, today.month, 1)
    if t in ("last", "previous", "prev"):
        return _shift(today.year, today.month, -1)
    m = re.fullmatch(r"(\d{4})-(\d{1,2})", t)
    if m and 1 <= int(m.group(2)) <= 12:
        return int(m.group(1)), int(m.group(2))
    m = re.fullmatch(r"([a-z]{3,9})(?:\s+(\d{4}))?", t)
    if m and m.group(1)[:3] in _MONTHS:
        return int(m.group(2) or today.year), _MONTHS[m.group(1)[:3]]
    raise ValueError("Try a month like 2026-12, Dec, next or last.")


def register_commands(bot):
    try:
        from discord import app_commands
    except Exception:
        return False
    if getattr(bot, "calendar_commands_registered", False):
        return True
    bot.calendar_commands_registered = True
    group = app_commands.Group(name="calendar", description="The Door Stoppers calendar")

    @group.command(name="show", description="See the calendar. Only you can see it.")
    @app_commands.describe(month="Optional: 2026-12, Dec, next or last")
    async def show(interaction, month: str = ""):
        c = await get_cal()
        try:
            y, m = _parse_month(month, today_date(c))
        except ValueError as e:
            await interaction.response.send_message(f"⚠️ {e}", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)
        embed, png, view = await build_month(c, y, m)
        kw = {"file": discord.File(io.BytesIO(png), "calendar.png")} if png else {}
        await interaction.followup.send(embed=embed, view=view, ephemeral=True, **kw)

    @group.command(name="add", description="Add an event to the calendar.")
    async def add(interaction):
        c = await get_cal()
        if not can_add(interaction.user, c):
            await interaction.response.send_message("Only selected roles can add events here. Ask an admin.", ephemeral=True)
            return
        await interaction.response.send_modal(EventModal(None, ""))

    @group.command(name="post", description="Admins: keep the calendar at the bottom of this channel.")
    async def post(interaction):
        p = interaction.user.guild_permissions
        if not (p.administrator or p.manage_guild):
            await interaction.response.send_message("Only admins can place the calendar.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)
        ok, msg = await set_channel(interaction.channel_id)
        await interaction.followup.send(("✅ " if ok else "⚠️ ") + (f"The calendar now lives in <#{interaction.channel_id}>." if ok else msg), ephemeral=True)

    @group.command(name="remove", description="Admins: take the calendar out of Discord. Events are kept.")
    async def remove(interaction):
        p = interaction.user.guild_permissions
        if not (p.administrator or p.manage_guild):
            await interaction.response.send_message("Only admins can do that.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)
        ok, msg = await set_channel("")
        await interaction.followup.send(msg, ephemeral=True)

    bot.tree.add_command(group)
    return True


async def sync_commands(bot):
    """Make the slash commands show up right away in every server the bot is in."""
    for g in list(bot.guilds):
        try:
            bot.tree.copy_global_to(guild=g)
            await bot.tree.sync(guild=g)
        except Exception as e:
            print(f"Calendar: could not sync slash commands in {g.name}: {e}")

async def start(bot):
    """Call once from on_ready."""
    if not hasattr(bot, "calendar_loop_started"):
        bot.calendar_loop_started = True
        bot.loop.create_task(calendar_loop())
        try:
            if register_commands(bot):
                await sync_commands(bot)
        except Exception as e:
            print(f"Calendar slash commands unavailable: {e}")
    c = await get_cal()
    if _channel_id(c):
        schedule(False)


# ---------------------------------------------------------------------
# Data for the dashboard (these run on the bot's loop)
# ---------------------------------------------------------------------
async def api_events(start_iso, end_iso):
    c = await get_cal()
    d0, d1 = D(start_iso), D(end_iso)
    if (d1 - d0).days > 100:
        d1 = d0 + timedelta(days=100)
    return {"ok": True, "rev": c["rev"], "today": today_date(c).isoformat(), "events": occurrences(c, d0, d1)}


async def api_rev():
    c = await get_cal()
    return {"ok": True, "rev": c["rev"], "today": today_date(c).isoformat()}


async def settings_view():
    c = await get_cal()
    return c


async def save_settings(form):
    c = await get_cal()
    tz = form.get("tz", "Asia/Manila")
    c["tz"] = tz if tz in TZ_CHOICES else "Asia/Manila"
    c["who"] = "roles" if form.get("who") == "roles" else "everyone"
    c["roles"] = [r for r in form.getlist("roles") if r.isdigit()][:25] if hasattr(form, "getlist") else []
    c["digest"]["on"] = bool(form.get("digest_on"))
    t = form.get("digest_time", "08:00")
    c["digest"]["time"] = t if re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", t or "") else "08:00"
    pr = form.get("ping_role", "")
    c["digest"]["ping_role"] = pr if pr.isdigit() else ""
    try:
        r = int(form.get("reminder_min", 0))
    except ValueError:
        r = 0
    c["reminder_min"] = r if r in (0, 10, 15, 30, 60, 120, 1440) else 0
    c["rev"] += 1
    await B.save_config()
    schedule(False)
