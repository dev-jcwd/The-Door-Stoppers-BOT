"""
The Door Stoppers merch shop.

Public pages (/shop ...): catalog, checkout, payment reference, order tracking.
Admin pages live in dashboard.py (behind the Discord login) and call the functions here.

Safety notes
  * No card or bank details are handled. Buyers pay in their own GCash/bank app by scanning your QR.
  * Prices are always recomputed on the server. The browser only sends product ids and quantities.
  * Orders are found by a long random link, never by order number alone.
  * Forms carry a signed, expiring token plus a hidden trap field; every public action is rate-limited.
  * Personal data is kept in your private Google Sheet (tab "Orders"), never printed in public pages.
  * Emails go out through Gmail's web API (Render's free plan blocks normal SMTP).
"""
import asyncio
import base64
from urllib.parse import urlparse
import csv
import html
import io
import json
import os
import re
import secrets
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

import requests
from flask import Blueprint, Response, abort, jsonify, make_response, redirect, render_template, request

B = None  # the bot module (set by register)
bp = Blueprint("shop", __name__)

ORDERS_TAB = "Orders"
STATUSES = [
    ("awaiting_payment", "Awaiting payment"),
    ("payment_submitted", "Checking payment"),
    ("paid", "Payment received"),
    ("preparing", "Preparing your order"),
    ("shipped", "Shipped"),
    ("ready_pickup", "Ready for pickup"),
    ("completed", "Completed"),
    ("cancelled", "Cancelled"),
]
STATUS_LABEL = dict(STATUSES)
PAID_STATES = {"paid", "preparing", "shipped", "ready_pickup", "completed"}
EMAIL_ON = {"paid", "preparing", "shipped", "ready_pickup", "completed", "cancelled"}
PAY_METHODS = ["GCash", "Maya", "BDO", "BPI", "UnionBank", "Landbank", "Metrobank", "Other bank or wallet"]
MAX_ITEMS = 20
MAX_TOTAL = 100000

ZONES = [("mm", "Metro Manila"), ("luzon", "Rest of Luzon"), ("visayas", "Visayas"), ("mindanao", "Mindanao"), ("island", "Far islands")]
_Z = {
    "mm": ["Metro Manila"],
    "luzon": "Abra,Albay,Apayao,Aurora,Bataan,Batangas,Benguet,Bulacan,Cagayan,Camarines Norte,Camarines Sur,Cavite,Ifugao,Ilocos Norte,Ilocos Sur,Isabela,Kalinga,La Union,Laguna,Mountain Province,Nueva Ecija,Nueva Vizcaya,Pampanga,Pangasinan,Quezon,Quirino,Rizal,Sorsogon,Tarlac,Zambales".split(","),
    "visayas": "Aklan,Antique,Bohol,Capiz,Cebu,Eastern Samar,Iloilo,Leyte,Negros Occidental,Negros Oriental,Northern Samar,Samar,Southern Leyte".split(","),
    "mindanao": "Agusan del Norte,Agusan del Sur,Bukidnon,Cotabato,Davao de Oro,Davao del Norte,Davao del Sur,Davao Occidental,Davao Oriental,Lanao del Norte,Lanao del Sur,Maguindanao del Norte,Maguindanao del Sur,Misamis Occidental,Misamis Oriental,Sarangani,South Cotabato,Sultan Kudarat,Surigao del Norte,Surigao del Sur,Zamboanga del Norte,Zamboanga del Sur,Zamboanga Sibugay".split(","),
    "island": "Basilan,Batanes,Biliran,Camiguin,Catanduanes,Dinagat Islands,Guimaras,Marinduque,Masbate,Occidental Mindoro,Oriental Mindoro,Palawan,Romblon,Siquijor,Sulu,Tawi-Tawi".split(","),
}
PROVINCES = {name: z for z, names in _Z.items() for name in names}
PROVINCE_LIST = sorted(PROVINCES, key=lambda n: (n != "Metro Manila", n))
# starting rates (pesos): parcel up to 1 kg, then each extra kg. Check these against your courier's rate card.
DEFAULT_RATES = {"mm": (100, 30), "luzon": (140, 40), "visayas": (160, 45), "mindanao": (180, 50), "island": (220, 60)}

DEFAULT_TERMS = "\n".join([
    "After you send your reference number, the shop checks it against the payment we received. You'll get an email once it's confirmed.",
    "The shop may cancel an order if it's needed, for example if an item is sold out or a payment can't be matched.",
    "If we cancel your order, a full refund of what you paid will be sent to you.",
    "Keep your order number and your private order link. You'll need them if you contact us.",
    "Questions or problems? Message us on TikTok, Instagram or Facebook, or use the Report a problem form.",
])

DEFAULTS = {
    "open": True,
    "name": "The Door Stoppers Merch",
    "tagline": "Official merch from the band. Pick what you like, pay with GCash, and track your order here.",
    "products": [],
    "sellers": [],          # {"code": "mel", "name": "Mel"}
    "payment": {"qr": "", "qr2": "", "method": "GCash", "number": "", "account_name": "", "note": ""},
    "delivery": {"pickup": True, "delivery": True, "fee": 0, "pickup_note": "We'll message you where and when to pick it up.",
                 "delivery_note": "Shipping fee is added to your total."},
    "email": {"on": True, "from_name": "The Door Stoppers", "reply_to": ""},
    "shipping": {"courier": "J&T Express", "free_over": 0, "default_weight": 300,
                 "rates": {k: {"base": v[0], "extra": v[1]} for k, v in DEFAULT_RATES.items()}},
    "notify_channel": "",
    "report_channel": "1559322818116591666",   # problem reports from the shop's "Report a problem" form are posted here
    "contact": {"tiktok": "https://tiktok.com/@the.door.stoppers", "instagram": "https://instagram.com/thedoorstoppers",
                "facebook": "https://facebook.com/share/1HFReA6rcF/"},
    "terms": DEFAULT_TERMS,
    "seq": 1000,
}


# ---------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------
def now_ts():
    return int(time.time())


def peso(n):
    return "₱{:,}".format(int(round(n or 0)))


def fmt_dt(ts):
    try:
        return datetime.fromtimestamp(int(ts), timezone(timedelta(hours=8))).strftime("%b %d, %Y %I:%M %p").replace(" 0", " ")
    except Exception:
        return ""


def slug(text, fallback="seller"):
    s = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")[:24]
    return s or fallback


_BASE = {"v": ""}


def site_url():
    """The public address of this site. Safe to call from background threads."""
    env = os.getenv("SITE_URL") or os.getenv("RENDER_EXTERNAL_URL")
    if env:
        return env.rstrip("/")
    try:
        base = request.host_url.rstrip("/")
        if "localhost" not in base and "127.0.0.1" not in base:
            base = base.replace("http://", "https://", 1)
        _BASE["v"] = base
    except RuntimeError:
        pass
    return _BASE["v"]


def run_on_bot(coro, timeout=60):
    return asyncio.run_coroutine_threadsafe(coro, B.bot.loop).result(timeout=timeout)


def shop_cfg(cfg):
    import copy
    s = cfg.setdefault("shop", {})
    for k, v in DEFAULTS.items():
        if k not in s:
            s[k] = copy.deepcopy(v)
    for k in ("payment", "delivery", "email", "shipping", "contact"):
        for kk, vv in DEFAULTS[k].items():
            s[k].setdefault(kk, copy.deepcopy(vv))
    for z, _n in ZONES:
        s["shipping"]["rates"].setdefault(z, {"base": DEFAULT_RATES[z][0], "extra": DEFAULT_RATES[z][1]})
    return s


def ship_fee(s, province, weight_g, subtotal):
    """Shipping fee in pesos for a province, parcel weight (grams) and items total. Returns (fee, zone_id)."""
    z = PROVINCES.get(province)
    if not z:
        raise ValueError("Please choose your province.")
    sh = s["shipping"]
    r = sh["rates"][z]
    fee = int(r["base"]) + int(r["extra"]) * max(0, -(-(int(weight_g) - 1000) // 1000))
    if int(sh.get("free_over") or 0) > 0 and subtotal >= int(sh["free_over"]):
        fee = 0
    return fee, z


def cfg():
    """The shop settings (a live dict kept in the bot's config)."""
    return shop_cfg(run_on_bot(B.get_config(), 15))


def mutate(fn):
    """Change the shop settings on the bot's loop and save them."""
    async def go():
        s = shop_cfg(await B.get_config())
        out = fn(s)
        await B.save_config()
        return out
    return run_on_bot(go(), 60)


# ---------------------------------------------------------------------
# Orders: kept in memory, mirrored to the "Orders" tab of your Google Sheet
# ---------------------------------------------------------------------
class OrderStore:
    def __init__(self):
        self.lock = threading.RLock()
        self.loaded = False
        self.orders = {}      # id -> order
        self.rows = {}        # id -> sheet row number
        self.ws = None
        self.file = "shop_orders.json"

    def _worksheet(self):
        if self.ws is not None:
            return self.ws
        import gspread
        gc = gspread.service_account(filename="google_credentials.json")
        sh = gc.open_by_key(B.GOOGLE_SHEET_ID)
        try:
            self.ws = sh.worksheet(ORDERS_TAB)
        except gspread.WorksheetNotFound:
            self.ws = sh.add_worksheet(title=ORDERS_TAB, rows=500, cols=9)
            self.ws.update(range_name="A1:I1", value_input_option="RAW", values=[["Order", "Data (do not edit)", "Status", "Seller", "Total", "Buyer", "Placed", "Payment ref", "Items"]])
        return self.ws

    def load(self):
        with self.lock:
            if self.loaded:
                return
            try:
                rows = self._worksheet().get_all_values()
                for i, r in enumerate(rows[1:], start=2):
                    if len(r) > 1 and r[0] and r[1].startswith("{"):
                        try:
                            o = json.loads(r[1])
                            self.orders[o["id"]] = o
                            self.rows[o["id"]] = i
                        except Exception:
                            continue
            except Exception as e:
                print(f"Shop: could not read the Orders sheet ({e}); using the local file.")
                try:
                    with open(self.file, encoding="utf-8") as f:
                        for o in json.load(f):
                            self.orders[o["id"]] = o
                except Exception:
                    pass
            self.loaded = True

    @staticmethod
    def _row(o):
        items = "; ".join(f"{i['qty']}x {i['name']}" + (f" ({i['option']})" if i.get("option") else "") for i in o["items"])
        return [o["id"], json.dumps(o, separators=(",", ":")), STATUS_LABEL.get(o["status"], o["status"]), o["seller"].get("name", ""), o["total"],
                o["buyer"]["name"], fmt_dt(o["created"]), (o.get("payment") or {}).get("ref", ""), items]

    def save(self, o):
        with self.lock:
            self.load()
            o["updated"] = now_ts()
            self.orders[o["id"]] = o
            try:
                ws = self._worksheet()
                if o["id"] in self.rows:
                    r = self.rows[o["id"]]
                    ws.update(range_name=f"A{r}:I{r}", values=[self._row(o)], value_input_option="RAW")
                else:
                    ws.append_row(self._row(o), value_input_option="RAW")
                    self.rows[o["id"]] = len(ws.col_values(1))
            except Exception as e:
                print(f"Shop: could not write order {o['id']} to Google Sheets: {e}")
            try:
                with open(self.file, "w", encoding="utf-8") as f:
                    json.dump(list(self.orders.values()), f)
            except Exception:
                pass

    def all(self):
        with self.lock:
            self.load()
            return sorted(self.orders.values(), key=lambda o: o["created"], reverse=True)

    def get(self, oid):
        with self.lock:
            self.load()
            return self.orders.get(oid)

    def by_token(self, token):
        with self.lock:
            self.load()
            for o in self.orders.values():
                if secrets.compare_digest(o["token"], token):
                    return o
        return None


STORE = OrderStore()


# ---------------------------------------------------------------------
# Email through Gmail's web API
# ---------------------------------------------------------------------
_tok = {"v": "", "exp": 0}


def mail_ready():
    return all(os.getenv(k) for k in ("GMAIL_CLIENT_ID", "GMAIL_CLIENT_SECRET", "GMAIL_REFRESH_TOKEN", "GMAIL_SENDER"))


def _access_token():
    if _tok["v"] and _tok["exp"] > time.time() + 60:
        return _tok["v"]
    r = requests.post("https://oauth2.googleapis.com/token", data={
        "client_id": os.getenv("GMAIL_CLIENT_ID"), "client_secret": os.getenv("GMAIL_CLIENT_SECRET"),
        "refresh_token": os.getenv("GMAIL_REFRESH_TOKEN"), "grant_type": "refresh_token"}, timeout=15)
    j = r.json()
    if "access_token" not in j:
        raise RuntimeError(j.get("error_description") or j.get("error") or "Google refused the Gmail login.")
    _tok["v"], _tok["exp"] = j["access_token"], time.time() + int(j.get("expires_in", 3000))
    return _tok["v"]


def send_email(to, subject, html_body, text_body, s=None):
    """Returns (ok, message). Never raises."""
    s = s or cfg()
    if not s["email"].get("on", True):
        return False, "Emails are turned off."
    if not mail_ready():
        return False, "Gmail isn't connected yet."
    try:
        msg = EmailMessage()
        sender = os.getenv("GMAIL_SENDER")
        msg["To"], msg["Subject"] = to, subject
        msg["From"] = f"{s['email'].get('from_name') or 'The Door Stoppers'} <{sender}>"
        msg["Auto-Submitted"] = "auto-generated"
        msg["X-Auto-Response-Suppress"] = "All"
        msg.set_content(text_body)
        msg.add_alternative(html_body, subtype="html")
        raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
        r = requests.post("https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
                          headers={"Authorization": f"Bearer {_access_token()}"}, json={"raw": raw}, timeout=20)
        if r.status_code >= 300:
            try:
                err = r.json()["error"]["message"]
            except Exception:
                err = r.text[:200]
            return False, f"Gmail said: {err}"
        return True, "Sent."
    except Exception as e:
        return False, f"Couldn't send: {e}"


def contact_links(s):
    names = (("tiktok", "TikTok"), ("instagram", "Instagram"), ("facebook", "Facebook"))
    return [(n, s["contact"][k]) for k, n in names if str(s["contact"].get(k) or "").startswith("https://")]


def _no_reply_html(s):
    e = html.escape
    rep = (site_url() + "/shop/report") if site_url() else ""
    links = " &middot; ".join(f'<a href="{e(u)}" style="color:#6b3fd1;font-weight:700;text-decoration:none">{e(n)}</a>' for n, u in contact_links(s))
    return ('<p style="margin:16px 0 0;font-size:13px;line-height:1.5;color:#6b6478"><b>Please don\'t reply to this email.</b> It\'s sent automatically and nobody reads it.'
            + (f' To reach us, message us on {links}' if links else " To reach us, use the report form") + (f', or <a href="{e(rep)}" style="color:#6b3fd1;font-weight:700;text-decoration:none">report a problem</a>.' if rep else ".") + '</p>')


def _no_reply_text(s):
    out = "\n\nPlease don't reply to this email. It's sent automatically and nobody reads it."
    cl = contact_links(s)
    if cl:
        out += " To reach us, message us here:\n" + "\n".join(f"{n}: {u}" for n, u in cl)
    if site_url():
        out += f"\nOr report a problem: {site_url()}/shop/report"
    return out + "\n"


def _email_page(title, intro_lines, rows, button, link, s):
    e = html.escape
    rows_html = "".join(f'<tr><td style="padding:6px 0;color:#6b6478">{e(k)}</td><td style="padding:6px 0;text-align:right;font-weight:600">{e(v)}</td></tr>' for k, v in rows)
    btn = (f'<p style="margin:26px 0"><a href="{e(link)}" style="background:#F4B63F;color:#1A1521;text-decoration:none;font-weight:700;'
           f'padding:14px 26px;border-radius:10px;display:inline-block">{e(button)}</a></p>') if link else ""
    intro = "".join(f'<p style="margin:0 0 12px;line-height:1.55">{e(x)}</p>' for x in intro_lines)
    base = site_url()
    logo = (f'<img src="{e(base)}/shop/assets/logo.png" width="34" height="48" alt="" style="vertical-align:middle;margin-right:14px;border:0">') if base else ""
    keep = '<p style="margin:0;font-size:12px;color:#8a8496">Keep this email. The button above is your private order page.</p>' if link else ""
    return (f'<div style="background:#f3f0f7;padding:28px 12px;font-family:Arial,Helvetica,sans-serif;color:#1A1521">'
            f'<div style="max-width:520px;margin:auto;background:#fff;border-radius:14px;overflow:hidden">'
            f'<div style="background:#1A1521;color:#F4B63F;padding:16px 26px;font-size:18px;font-weight:700">{logo}<span style="vertical-align:middle">{e(s["name"])}</span></div>'
            f'<div style="padding:26px"><h2 style="margin:0 0 14px;font-size:21px">{e(title)}</h2>{intro}'
            f'<table style="width:100%;border-top:1px solid #e6e1ee;margin-top:14px;font-size:14px">{rows_html}</table>{btn}'
            f'{keep}{_no_reply_html(s)}</div></div></div>')


def order_email(o, kind, s, extra=""):
    link = f"{site_url()}/shop/order/{o['token']}"
    rows = [("Order", o["id"]), ("Total", peso(o["total"]))]
    for i in o["items"]:
        rows.append((f"{i['qty']} × {i['name']}" + (f" ({i['option']})" if i.get("option") else ""), peso(i["line"])))
    if o["delivery"]["method"] == "delivery":
        rows.append(("Delivery to", o["delivery"]["address"][:80]))
    t = o["tracking"]
    if kind == "placed":
        subj, title = f"Order {o['id']} received: payment details inside", "We got your order"
        lines = [f"Hi {o['buyer']['name']}, thanks for ordering!", "Open your order page to see the QR code, pay, and send us your payment reference number."]
        btn = "Pay for my order"
    elif kind == "paid":
        subj, title = f"Payment received for order {o['id']}", "Payment received. Thank you!"
        lines = [f"Hi {o['buyer']['name']}, we've confirmed your payment.", "You can follow your order here any time. We'll email you when it moves."]
        btn = "Track my order"
    elif kind == "not_found":
        subj, title = f"We couldn't find the payment for order {o['id']}", "We couldn't find your payment yet"
        lines = [f"Hi {o['buyer']['name']}, we couldn't match the reference number you sent to a payment we received.", extra or "Please double-check the number and send it again on your order page, or message us on TikTok, Instagram or Facebook."]
        btn = "Check my order"
    elif kind == "shipped":
        subj, title = f"Order {o['id']} is on its way", "Your order has shipped"
        lines = [f"Hi {o['buyer']['name']}, your order is on its way."]
        if t.get("courier") or t.get("number"):
            lines.append("Courier: " + (t.get("courier") or "-") + (f" · Tracking number: {t['number']}" if t.get("number") else ""))
        btn = "Track my order"
    elif kind == "ready_pickup":
        subj, title = f"Order {o['id']} is ready for pickup", "Ready for pickup"
        lines = [f"Hi {o['buyer']['name']}, your order is ready.", s["delivery"].get("pickup_note", "")]
        btn = "See pickup details"
    elif kind == "preparing":
        subj, title = f"We're preparing order {o['id']}", "We're preparing your order"
        lines = [f"Hi {o['buyer']['name']}, we're packing your order now."]
        btn = "Track my order"
    elif kind == "completed":
        subj, title = f"Order {o['id']} is complete", "Order complete. Thank you!"
        lines = [f"Hi {o['buyer']['name']}, thank you for supporting The Door Stoppers!"]
        btn = "View my order"
    else:
        subj, title = f"Order {o['id']} was cancelled", "Your order was cancelled"
        lines = [f"Hi {o['buyer']['name']}, your order was cancelled." + (f" {extra}" if extra else ""), "If this is a mistake, message us on TikTok, Instagram or Facebook and we'll sort it out."]
        btn = "View my order"
    if extra and kind in ("paid", "preparing", "shipped", "ready_pickup", "completed"):
        lines.append(extra)
    lines = [x for x in lines if x]
    text = "\n\n".join(lines) + f"\n\nOrder {o['id']} · Total {peso(o['total'])}\n{btn}: {link}" + _no_reply_text(s)
    return subj, _email_page(title, lines, rows, btn, link, s), text


def email_buyer(o, kind, extra="", s=None):
    s = s or cfg()
    subj, h, t = order_email(o, kind, s, extra)
    ok, msg = send_email(o["buyer"]["email"], subj, h, t, s)
    o["history"].append({"ts": now_ts(), "status": "email", "by": "system", "note": f"Email '{kind}': {'sent' if ok else 'not sent, ' + msg}"})
    return ok, msg


SELLER_TEXT = {
    "placed": ("New order from your link", "Someone just ordered through your seller link. It's waiting for payment."),
    "payment_submitted": ("Payment reference sent", "The buyer sent their payment reference number. The band will check it and confirm."),
    "paid": ("Payment confirmed", "Payment for this order was confirmed. It counts as a sale for you."),
    "preparing": ("Order is being prepared", "The band is packing this order."),
    "shipped": ("Order shipped", "This order is on its way to the buyer."),
    "ready_pickup": ("Order ready for pickup", "This order is ready for the buyer to pick up."),
    "completed": ("Order completed", "This order is complete. Thank you!"),
    "not_found": ("Payment not found yet", "The band couldn't find the buyer's payment, so it's back to waiting for payment."),
    "cancelled": ("Order cancelled", "This order was cancelled."),
}


def email_seller(o, kind, s=None):
    """Tell the seller whose link was used. Sellers see the order number, items and buyer's first name only."""
    s = s or cfg()
    sel = seller_by_code(s, o["seller"].get("code"))
    if not sel or not sel.get("email") or kind not in SELLER_TEXT:
        return False, "No seller email."
    head, line = SELLER_TEXT[kind]
    rows = [("Order", o["id"]), ("Buyer", (o["buyer"]["name"].split() or ["-"])[0]), ("Status", STATUS_LABEL.get(o["status"], o["status"]))]
    for i in o["items"]:
        rows.append((f"{i['qty']} × {i['name']}" + (f" ({i['option']})" if i.get("option") else ""), peso(i["line"])))
    rows.append(("Order total", peso(o["total"])))
    lines = [f"Hi {sel['name']},", line]
    subj = f"{head}: {o['id']}"
    html_body = _email_page(head, lines, rows, "", "", s)
    text = "\n\n".join(lines) + "\n\n" + "\n".join(f"{k}: {v}" for k, v in rows) + _no_reply_text(s)
    return send_email(sel["email"], subj, html_body, text, s)


def _bg(fn, *a):
    threading.Thread(target=lambda: _safe(fn, *a), daemon=True).start()


def _safe(fn, *a):
    try:
        fn(*a)
    except Exception as e:
        print(f"Shop background task failed: {e}")


# ---------------------------------------------------------------------
# Discord notice (posted in your orders channel)
# ---------------------------------------------------------------------
def notify_discord(o, headline, color=0xF4B63F):
    s = cfg()
    cid = str(s.get("notify_channel") or "")
    if not cid.isdigit():
        return

    async def go():
        import discord
        ch = await B._resolve_channel(int(cid))
        if not ch:
            return
        e = discord.Embed(title=headline, color=color, url=f"{site_url_safe()}/admin/shop/order/{o['id']}")
        e.add_field(name="Order", value=o["id"], inline=True)
        e.add_field(name="Total", value=peso(o["total"]), inline=True)
        e.add_field(name="Sold by", value=o["seller"].get("name") or "Direct", inline=True)
        e.add_field(name="Items", value="\n".join(f"{i['qty']} × {i['name']}" + (f" ({i['option']})" if i.get("option") else "") for i in o["items"])[:1000], inline=False)
        p = o.get("payment") or {}
        if p.get("ref"):
            e.add_field(name="Payment", value=f"{p.get('method', '')} · ref `{p['ref']}` · {peso(p.get('amount') or o['total'])}", inline=False)
        e.set_footer(text=f"{o['buyer']['name']} · open the dashboard to confirm")
        await ch.send(embed=e)
    run_on_bot(go(), 30)


def site_url_safe():
    return site_url()


# ---------------------------------------------------------------------
# Order logic
# ---------------------------------------------------------------------
def seller_by_code(s, code):
    code = (code or "").strip().lower()
    return next((x for x in s["sellers"] if x["code"] == code), None)


def build_order(s, form, cart, seller):
    """Validate and price an order. Raises ValueError with a message for the buyer."""
    name = re.sub(r"\s+", " ", (form.get("name") or "").strip())
    email = (form.get("email") or "").strip().lower()
    phone = re.sub(r"[^\d+]", "", form.get("phone") or "")
    method = form.get("method") if form.get("method") in ("pickup", "delivery") else ""
    address = re.sub(r"[ \t]+", " ", (form.get("address") or "").strip())
    province = (form.get("province") or "").strip()
    note = (form.get("note") or "").strip()[:300]
    if not (2 <= len(name) <= 80):
        raise ValueError("Please enter your full name.")
    if not re.fullmatch(r"[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}", email) or len(email) > 120:
        raise ValueError("Please enter a valid email address. We send your order updates there.")
    if not (7 <= len(phone) <= 16):
        raise ValueError("Please enter a mobile number we can reach you on.")
    if method == "pickup" and not s["delivery"]["pickup"]:
        method = ""
    if method == "delivery" and not s["delivery"]["delivery"]:
        method = ""
    if not method:
        raise ValueError("Choose pickup or delivery.")
    if method == "delivery" and len(address) < 8:
        raise ValueError("Please enter your street, barangay and city.")
    if method == "delivery" and province not in PROVINCES:
        raise ValueError("Please choose your province so we can work out the shipping fee.")
    if not isinstance(cart, list) or not cart or len(cart) > MAX_ITEMS:
        raise ValueError("Your cart is empty.")
    prods = {p["id"]: p for p in s["products"]}
    items, merged, weight = [], {}, 0
    for line in cart:
        try:
            pid, qty = str(line.get("pid")), int(line.get("qty"))
        except Exception:
            raise ValueError("Something is wrong with your cart. Please start again.")
        opt = str(line.get("option") or "")[:40]
        p = prods.get(pid)
        if not p or not p.get("available", True):
            raise ValueError("One of the items is no longer available. Please check your cart.")
        if p.get("options") and opt not in p["options"]:
            raise ValueError(f"Please choose an option for {p['name']}.")
        if not p.get("options"):
            opt = ""
        key = (pid, opt)
        merged[key] = merged.get(key, 0) + qty
    for (pid, opt), qty in merged.items():
        p = prods[pid]
        if not (1 <= qty <= int(p.get("max_qty") or 10)):
            raise ValueError(f"You can order up to {int(p.get('max_qty') or 10)} of {p['name']}.")
        price = int(round(float(p["price"])))
        items.append({"pid": pid, "name": p["name"], "option": opt, "qty": qty, "price": price, "line": price * qty})
        weight += qty * int(p.get("weight") or s["shipping"]["default_weight"])
    subtotal = sum(i["line"] for i in items)
    fee, zone = ship_fee(s, province, weight, subtotal) if method == "delivery" else (0, "")
    total = subtotal + fee
    if total <= 0 or total > MAX_TOTAL:
        raise ValueError("That order total isn't valid. Please contact us to order this much.")
    return {
        "buyer": {"name": name, "email": email, "phone": phone},
        "delivery": {"method": method, "address": f"{address}, {province}" if method == "delivery" else "", "province": province, "zone": zone, "weight": weight, "note": note},
        "items": items, "subtotal": subtotal, "fee": fee, "total": total,
        "seller": {"code": seller["code"], "name": seller["name"]} if seller else {"code": "", "name": ""},
    }


def create_order(data):
    def seq(s):
        s["seq"] = int(s.get("seq") or 1000) + 1
        return s["seq"]
    n = mutate(seq)
    o = {"id": f"TDS-{n}", "token": secrets.token_urlsafe(18), "created": now_ts(), "updated": now_ts(), "status": "awaiting_payment",
         "payment": {}, "tracking": {"courier": "", "number": "", "note": ""}, "admin_note": "",
         "history": [{"ts": now_ts(), "status": "awaiting_payment", "by": "buyer", "note": "Order placed"}]}
    o.update(data)
    STORE.save(o)
    return o


def submit_payment(o, method, ref, amount):
    ref = re.sub(r"\s+", "", ref or "")
    if not re.fullmatch(r"[A-Za-z0-9\-_.]{6,40}", ref):
        raise ValueError("Enter the reference number exactly as shown on your receipt (letters and numbers, 6 to 40 characters).")
    if method not in PAY_METHODS:
        raise ValueError("Choose which app or bank you paid with.")
    try:
        amt = int(round(float(str(amount).replace(",", "")))) if str(amount).strip() else o["total"]
    except ValueError:
        raise ValueError("Enter the amount you sent, for example 500.")
    dups = [x["id"] for x in STORE.all() if x["id"] != o["id"] and (x.get("payment") or {}).get("ref", "").lower() == ref.lower()]
    o["payment"] = {"method": method, "ref": ref, "amount": amt, "submitted_at": now_ts(), "dup": dups}
    o["status"] = "payment_submitted"
    o["history"].append({"ts": now_ts(), "status": "payment_submitted", "by": "buyer", "note": f"Sent {method} reference {ref}"})
    STORE.save(o)
    return o


def admin_set_status(oid, status, by, note="", courier="", number="", email=True):
    """Move an order along. Returns (ok, message)."""
    o = STORE.get(oid)
    if not o:
        return False, "That order wasn't found."
    if status not in STATUS_LABEL:
        return False, "Unknown status."
    old = o["status"]
    o["status"] = status
    if courier or number:
        o["tracking"].update({"courier": courier.strip()[:40], "number": number.strip()[:60]})
    o["history"].append({"ts": now_ts(), "status": status, "by": by, "note": (note or "").strip()[:300]})
    msg = f"Order {oid} is now “{STATUS_LABEL[status]}”."
    if status == "paid" and old != "paid":
        o["payment"]["confirmed_by"], o["payment"]["confirmed_at"] = by, now_ts()
    if email and status in EMAIL_ON and status != old:
        ok, m = email_buyer(o, status, (note or "").strip())
        msg += " Email sent to the buyer." if ok else f" Email not sent: {m}"
    if status != old and status in SELLER_TEXT:
        _bg(email_seller, o, status)
    STORE.save(o)
    return True, msg


def admin_payment_not_found(oid, by, note=""):
    o = STORE.get(oid)
    if not o:
        return False, "That order wasn't found."
    p = o.get("payment") or {}
    o["history"].append({"ts": now_ts(), "status": "awaiting_payment", "by": by, "note": f"Could not find payment (ref {p.get('ref', '-')})" + (f". {note}" if note else "")})
    o["status"] = "awaiting_payment"
    o["payment"] = {}
    ok, m = email_buyer(o, "not_found", note)
    STORE.save(o)
    _bg(email_seller, o, "not_found")
    return True, "Moved back to awaiting payment. " + ("Email sent to the buyer." if ok else f"Email not sent: {m}")


def seller_stats():
    out = {}
    for o in STORE.all():
        k = o["seller"].get("code") or ""
        r = out.setdefault(k, {"code": k, "name": o["seller"].get("name") or "Direct (no seller link)", "orders": 0, "paid_orders": 0, "revenue": 0, "pending": 0})
        r["orders"] += 1
        if o["status"] in PAID_STATES:
            r["paid_orders"] += 1
            r["revenue"] += o["total"]
        elif o["status"] in ("awaiting_payment", "payment_submitted"):
            r["pending"] += 1
    return out


def _safe_cell(v):
    """Stop spreadsheet programs from running a buyer's text as a formula (=, +, -, @)."""
    v = "" if v is None else v
    return "'" + v if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r") else v


def export_csv():
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Order", "Placed", "Status", "Seller", "Buyer", "Email", "Phone", "Items", "Subtotal", "Delivery fee", "Total", "Method", "Address", "Payment app", "Payment ref", "Amount sent"])
    for o in reversed(STORE.all()):
        p = o.get("payment") or {}
        items = "; ".join(f"{i['qty']}x {i['name']}" + (f" ({i['option']})" if i.get("option") else "") for i in o["items"])
        w.writerow([_safe_cell(x) for x in [o["id"], fmt_dt(o["created"]), STATUS_LABEL[o["status"]], o["seller"].get("name", ""), o["buyer"]["name"], o["buyer"]["email"], o["buyer"]["phone"],
                    items, o["subtotal"], o["fee"], o["total"], o["delivery"]["method"], o["delivery"]["address"], p.get("method", ""), p.get("ref", ""), p.get("amount", "")]])
    return buf.getvalue()


# ---------------------------------------------------------------------
# Abuse protection
# ---------------------------------------------------------------------
_hits = defaultdict(deque)
_hl = threading.Lock()


def client_ip():
    return (request.headers.get("CF-Connecting-IP") or request.headers.get("X-Forwarded-For", "").split(",")[-1].strip() or request.remote_addr or "?")[:45]


def limited(bucket, limit, per=3600, count=True):
    """True when this visitor did `bucket` more than `limit` times in `per` seconds."""
    k = (bucket, client_ip())
    now = time.time()
    with _hl:
        q = _hits[k]
        while q and q[0] < now - per:
            q.popleft()
        if len(q) >= limit:
            return True
        if count:
            q.append(now)
        if len(_hits) > 5000:
            for kk in list(_hits)[:2000]:
                _hits.pop(kk, None)
    return False


def _signer(salt):
    from itsdangerous import URLSafeTimedSerializer
    return URLSafeTimedSerializer(B.app.secret_key, salt=salt)


def form_token():
    return _signer("shop-form").dumps(secrets.token_hex(4))


def token_ok(tok, min_age=2, max_age=3 * 3600):
    from itsdangerous import BadSignature
    try:
        _signer("shop-form").loads(tok or "", max_age=max_age)
        # too-fast submissions are bots; the age check uses the signed timestamp
        _, ts = _signer("shop-form").loads(tok, max_age=max_age, return_timestamp=True)
        return (datetime.now(timezone.utc) - ts).total_seconds() >= min_age
    except BadSignature:
        return False


def seller_cookie_get(s):
    from itsdangerous import BadSignature
    raw = request.cookies.get("tds_ref", "")
    try:
        code = _signer("shop-ref").loads(raw, max_age=30 * 86400)
    except BadSignature:
        return None
    return seller_by_code(s, code)


def seller_cookie_set(resp, code):
    resp.set_cookie("tds_ref", _signer("shop-ref").dumps(code), max_age=30 * 86400, httponly=True, samesite="Lax", secure=bool(os.getenv("RENDER")))


# ---------------------------------------------------------------------
# Images (served from this site so links never expire and nothing is hotlinked)
# ---------------------------------------------------------------------
_img = {}


def image_bytes(ref):
    hit = _img.get(ref)
    if hit and hit[0] > time.time():
        return hit[1], hit[2]
    url = ref
    if ref.startswith("asset:"):
        url = run_on_bot(B.resolve_image(ref), 30)
    if not url or not url.startswith("https://"):
        return None, None
    r = requests.get(url, timeout=12, stream=True)
    if r.status_code != 200:
        return None, None
    data = r.raw.read(6 * 1024 * 1024 + 1, decode_content=True)
    if len(data) > 6 * 1024 * 1024:
        return None, None
    ctype = "image/png" if data[:8] == b"\x89PNG\r\n\x1a\n" else "image/jpeg" if data[:3] == b"\xff\xd8\xff" else "image/gif" if data[:4] == b"GIF8" else "image/webp" if data[8:12] == b"WEBP" else None
    if not ctype:
        return None, None
    if len(_img) > 40:
        _img.clear()
    _img[ref] = (time.time() + 900, data, ctype)
    return data, ctype


# ---------------------------------------------------------------------
# Public pages
# ---------------------------------------------------------------------
def _public_catalog(s):
    return [{"id": p["id"], "name": p["name"], "price": int(round(float(p["price"]))), "options": p.get("options") or [],
             "max": int(p.get("max_qty") or 10), "w": int(p.get("weight") or s["shipping"]["default_weight"]), "desc": p.get("description", ""), "img": bool(p.get("image"))}
            for p in s["products"] if p.get("available", True)]


@bp.after_app_request
def _shop_headers(resp):
    if not request.path.startswith("/shop"):
        return resp
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "same-origin"
    resp.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    resp.headers["Content-Security-Policy"] = ("default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
                                               "font-src https://fonts.gstatic.com; script-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
    if "/assets/" not in request.path and "/img/" not in request.path:
        resp.headers["Cache-Control"] = "no-store"
    if request.path.startswith(("/shop/order", "/shop/find", "/shop/checkout")):
        resp.headers["X-Robots-Tag"] = "noindex, nofollow"
    else:
        resp.headers.pop("X-Robots-Tag", None)
    return resp


def _ship_public(s):
    sh = s["shipping"]
    return {"provinces": [[n, PROVINCES[n]] for n in PROVINCE_LIST], "rates": {z: [int(r["base"]), int(r["extra"])] for z, r in sh["rates"].items()},
            "free_over": int(sh.get("free_over") or 0), "courier": sh.get("courier", "")}


def _ctx(s, **kw):
    seller = seller_cookie_get(s)
    import tds_shop_ui
    return dict(shop=s, seller=seller, peso=peso, v=tds_shop_ui.V, **kw)


@bp.route("/shop")
def shop_home():
    s = cfg()
    q = request.args.get("s")
    if q:
        sel = seller_by_code(s, q)
        if sel:
            resp = redirect("/shop")
            seller_cookie_set(resp, sel["code"])
            return resp
    return render_template("shop_home.html", **_ctx(s, catalog=_public_catalog(s), ft=form_token(), prods=[p for p in s["products"] if p.get("available", True)]))


@bp.route("/shop/s/<code>")
def shop_seller_link(code):
    s = cfg()
    sel = seller_by_code(s, code)
    resp = redirect("/shop")
    if sel:
        seller_cookie_set(resp, sel["code"])
    return resp


@bp.route("/shop/img/<key>")
def shop_img(key):
    s = cfg()
    if key in ("qr", "qr2"):
        # the payment QR codes are only shown to people who have an order link
        o = STORE.by_token(request.args.get("t", ""))
        if not o:
            abort(404)
        ref = s["payment"].get(key)
    else:
        p = next((x for x in s["products"] if x["id"] == key), None)
        ref = p.get("image") if p else None
    if not ref:
        abort(404)
    try:
        data, ctype = image_bytes(ref)
    except Exception:
        data = None
    if not data:
        abort(404)
    r = Response(data, mimetype=ctype)
    r.headers["Cache-Control"] = "private, max-age=600" if key in ("qr", "qr2") else "public, max-age=600"
    return r


@bp.route("/shop/checkout", methods=["GET", "POST"])
def shop_checkout():
    s = cfg()
    if not s["open"]:
        return redirect("/shop")
    if request.method == "GET":
        return render_template("shop_checkout.html", **_ctx(s, catalog=_public_catalog(s), ship=_ship_public(s), ft=form_token(), error=None, f={}))
    f = request.form
    if request.content_length and request.content_length > 20000:
        abort(413)
    seller = seller_by_code(s, f.get("ref")) or seller_cookie_get(s)
    err = None
    if f.get("website"):            # trap field that real people never see
        return redirect("/shop")
    if not token_ok(f.get("ft")):
        err = "That page expired. Please press the button again."
    elif limited("order", 8, count=False) or limited("order_try", 60):
        err = "You've placed several orders just now. Please wait a bit and try again."
    else:
        try:
            cart = json.loads(f.get("cart") or "[]")
            data = build_order(s, f, cart, seller)
            o = create_order(data)
            limited("order", 8)     # only real orders count toward the order limit
            _bg(lambda: (email_buyer(o, "placed", "", s), STORE.save(o)))
            _bg(notify_discord, o, f"🛍️ New order {o['id']}", 0xF4B63F)
            _bg(email_seller, o, "placed")
            return redirect(f"/shop/order/{o['token']}?new=1")
        except ValueError as e:
            err = str(e)
        except Exception as e:
            print(f"Shop checkout failed: {e}")
            err = "Something went wrong on our side. Please try again in a minute."
    return render_template("shop_checkout.html", **_ctx(s, catalog=_public_catalog(s), ship=_ship_public(s), ft=form_token(), error=err, f=f)), 400


@bp.route("/shop/order/<token>")
def shop_order(token):
    if limited("view", 120, 600):
        abort(429)
    o = STORE.by_token(token)
    if not o:
        abort(404)
    s = cfg()
    steps = ["Order placed", "Payment", "Confirmed", "Packing", "On its way" if o["delivery"]["method"] == "delivery" else "Ready", "Done"]
    stage = {"awaiting_payment": 1, "payment_submitted": 1, "paid": 2, "preparing": 3, "shipped": 4, "ready_pickup": 4, "completed": 5}.get(o["status"], 0)
    return render_template("shop_order.html", **_ctx(s, o=o, steps=steps, stage=stage, ft=form_token(), methods=PAY_METHODS, status_label=STATUS_LABEL, fmt_dt=fmt_dt,
                                                   error=request.args.get("e"), ok=request.args.get("ok"), has_qr=bool(s["payment"].get("qr")), has_qr2=bool(s["payment"].get("qr2"))))


@bp.route("/shop/order/<token>/pay", methods=["POST"])
def shop_pay(token):
    o = STORE.by_token(token)
    if not o:
        abort(404)
    f = request.form
    base = f"/shop/order/{token}"
    if f.get("website"):
        return redirect(base)
    if o["status"] not in ("awaiting_payment", "payment_submitted"):
        return redirect(base)
    if not token_ok(f.get("ft")) or limited("pay", 12):
        return redirect(base + "?e=" + "That page expired or you tried too many times. Please try again in a few minutes.")
    try:
        submit_payment(o, f.get("method", ""), f.get("ref", ""), f.get("amount", ""))
    except ValueError as e:
        return redirect(base + "?e=" + str(e))
    _bg(notify_discord, o, f"💸 Payment reference for {o['id']}", 0x23855A)
    _bg(email_seller, o, "payment_submitted")
    return redirect(base + "?ok=1")


EMAIL_RE = re.compile(r"[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}")


def _post_report(s, text, email, oid):
    cid = str(s.get("report_channel") or "")
    if not cid.isdigit():
        return False
    o = STORE.get(oid) if oid else None

    async def go():
        import discord
        ch = await B._resolve_channel(int(cid))
        if not ch:
            raise RuntimeError("The bot can't see the report channel.")
        e = discord.Embed(title="New report from the shop", color=0xF4B63F, description=discord.utils.escape_markdown(text)[:1800])
        e.add_field(name="Email", value=discord.utils.escape_markdown(email) if email else "Not given", inline=True)
        if oid:
            e.add_field(name="Order", value=f"[{oid}]({site_url_safe()}/admin/shop/order/{oid})" if o else f"{oid} (no such order)", inline=True)
        else:
            e.add_field(name="Order", value="Not given", inline=True)
        e.set_footer(text="Sent from the Report a problem form. Reply by email or on their socials.")
        await ch.send(embed=e, allowed_mentions=discord.AllowedMentions.none())
    try:
        run_on_bot(go(), 20)
        return True
    except Exception as ex:
        print(f"Shop report could not be posted: {ex}")
        return False


@bp.route("/shop/report", methods=["GET", "POST"])
def shop_report():
    s = cfg()
    if request.method == "GET":
        m = re.fullmatch(r"(?:TDS-?)?(\d{3,8})", (request.args.get("order") or "").strip().upper())
        return render_template("shop_report.html", **_ctx(s, ft=form_token(), error=None, f={"order": f"TDS-{m.group(1)}" if m else ""}, sent=bool(request.args.get("sent"))))
    f = request.form
    if request.content_length and request.content_length > 10000:
        abort(413)
    if f.get("website"):
        return redirect("/shop")
    text = re.sub(r"[ \t]+", " ", (f.get("issue") or "").replace("\r", "").strip())
    email = (f.get("email") or "").strip()
    raw_order = (f.get("order") or "").strip().upper()
    m = re.fullmatch(r"(?:TDS-?)?(\d{3,8})", raw_order)
    oid = f"TDS-{m.group(1)}" if m else ""
    err = None
    if not token_ok(f.get("ft")):
        err = "That page expired. Please press the button again."
    elif len(text) < 5:
        err = "Tell us what happened, even in a few words."
    elif len(text) > 1000:
        err = "That's a bit long. Please keep it under 1,000 characters."
    elif email and (len(email) > 120 or not EMAIL_RE.fullmatch(email)):
        err = "That email address doesn't look right. You can also leave it empty."
    elif raw_order and not m:
        err = "Order numbers look like TDS-1001. You can also leave it empty."
    elif limited("report", 5):
        err = "You've sent several reports just now. Please wait a while, or message us on TikTok, Instagram or Facebook."
    elif not _post_report(s, text, email, oid):
        err = "We couldn't send your report right now. Please message us on TikTok, Instagram or Facebook instead."
    if err:
        return render_template("shop_report.html", **_ctx(s, ft=form_token(), error=err, f=f, sent=False)), 400
    return redirect("/shop/report?sent=1")


@bp.route("/shop/find", methods=["POST"])
def shop_find():
    f = request.form
    if limited("find", 10) or not token_ok(f.get("ft"), 1):
        return redirect("/shop?e=1")
    oid = (f.get("order") or "").strip().upper()
    email = (f.get("email") or "").strip().lower()
    o = STORE.get(oid if oid.startswith("TDS-") else "TDS-" + oid)
    if o and o["buyer"]["email"] == email:
        return redirect(f"/shop/order/{o['token']}")
    return redirect("/shop?nf=1")


@bp.route("/shop/assets/shop.css")
def shop_css():
    import tds_shop_ui
    return Response(tds_shop_ui.CSS, mimetype="text/css", headers={"Cache-Control": "public, max-age=3600"})


@bp.route("/shop/assets/shop.js")
def shop_js():
    import tds_shop_ui
    return Response(tds_shop_ui.JS, mimetype="application/javascript", headers={"Cache-Control": "public, max-age=3600"})


_LOGO_PNG = {}


@bp.route("/shop/assets/logo.png")
def shop_logo_png():
    """PNG version of the door logo for emails (email apps don't show SVG)."""
    if "b" not in _LOGO_PNG:
        from PIL import Image, ImageDraw
        k, w, h = 8, 34, 48
        im = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        c, lw = (244, 182, 63, 255), 3 * k // 2
        W, H = w * k, h * k
        d.rectangle([lw, lw, W - lw, H - lw], outline=c, width=lw)
        for a, b in ((0.13, 0.47), (0.52, 0.86)):
            p1, p2 = (W * 0.2, H * a), (W * 0.8, H * b)
            d.rectangle([p1, p2], outline=c, width=lw)
            d.line([p1, p2], fill=c, width=lw)
            d.line([(p2[0], p1[1]), (p1[0], p2[1])], fill=c, width=lw)
        r = H * 0.03
        d.ellipse([W * 0.88 - r, H * 0.5 - r, W * 0.88 + r, H * 0.5 + r], outline=c, width=lw)
        out = io.BytesIO()
        im.resize((w * 3, h * 3), Image.LANCZOS).save(out, "PNG")
        _LOGO_PNG["b"] = out.getvalue()
    return Response(_LOGO_PNG["b"], mimetype="image/png", headers={"Cache-Control": "public, max-age=86400"})


@bp.route("/shop/assets/logo.svg")
def shop_logo():
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="-6 -6 286 422"><g fill="none" stroke="#F4B63F" stroke-width="10"><rect x="4.5" y="4.5" width="265" height="401"/>'
           '<rect x="59" y="52" width="158" height="140"/><path d="M59 52L217 192M217 52L59 192"/><rect x="59" y="217" width="158" height="140"/><path d="M59 217L217 357M217 217L59 357"/>'
           '<circle cx="243" cy="205" r="12"/></g></svg>')
    return Response(svg, mimetype="image/svg+xml", headers={"Cache-Control": "public, max-age=86400"})


@bp.route("/robots.txt")
def robots():
    return Response("User-agent: *\nAllow: /shop$\nDisallow: /shop/order\nDisallow: /shop/checkout\nDisallow: /admin\n", mimetype="text/plain")


def register(app, bot_module):
    global B
    B = bot_module
    B.app = app
    from jinja2 import ChoiceLoader, DictLoader
    import tds_shop_ui
    app.jinja_env.loader = ChoiceLoader([DictLoader(tds_shop_ui.TEMPLATES), app.jinja_env.loader])
    app.jinja_env.filters["peso"] = peso
    app.register_blueprint(bp)
    register_admin(app)


# =====================================================================
# Admin pages (inside the Discord-login dashboard)
# =====================================================================
admin_bp = Blueprint("shopadmin", __name__)


def _D():
    import dashboard
    return dashboard


def _guarded(f):
    import functools

    @functools.wraps(f)
    def w(*a, **k):
        return _D().guard(f)(*a, **k)
    return w


def _form(name, n=200):
    v = (request.form.get(name, "") or "").replace("\r\n", "\n").strip()
    if len(v) > n:
        raise ValueError(f"“{name}” is too long (max {n} characters).")
    return v


def _terms():
    lines = [re.sub(r"\s+", " ", l).strip() for l in (request.form.get("terms", "") or "").split("\n")]
    lines = [l for l in lines if l]
    if len(lines) > 12 or any(len(l) > 300 for l in lines):
        raise ValueError("Shop rights & terms: use at most 12 lines of 300 characters each.")
    return "\n".join(lines) or DEFAULT_TERMS


def _social(name, *domains):
    """A profile link: https only, and only on the platform's own domain. Tracking junk after ? is dropped."""
    v = _form("c_" + name, 200)
    if not v:
        return ""
    if not v.startswith("http"):
        v = "https://" + v.lstrip("/")
    u = urlparse(v)
    host = (u.hostname or "").lower()
    if u.scheme != "https" or not any(host == d or host.endswith("." + d) for d in domains):
        raise ValueError(f"The {name.title()} link must start with https:// and be a {domains[0]} address.")
    return f"https://{host}{u.path}"[:200]


def _money(name, default=0):
    raw = (request.form.get(name, "") or "").replace(",", "").replace("₱", "").strip()
    if not raw:
        return default
    try:
        v = int(round(float(raw)))
    except ValueError:
        raise ValueError("Enter prices as plain numbers, for example 500.")
    if v < 0 or v > MAX_TOTAL:
        raise ValueError("That amount isn't valid.")
    return v


@admin_bp.route("/admin/shop")
@_guarded
def admin_shop():
    D = _D()
    s = cfg()
    tab = request.args.get("tab", "orders")
    orders = STORE.all()
    stats = seller_stats()
    f_status, f_seller, q = request.args.get("status", ""), request.args.get("seller", "_"), (request.args.get("q") or "").strip().lower()
    shown = orders
    if f_status == "todo":
        shown = [o for o in shown if o["status"] == "payment_submitted"]
    elif f_status in STATUS_LABEL:
        shown = [o for o in shown if o["status"] == f_status]
    if f_seller != "_":
        shown = [o for o in shown if (o["seller"].get("code") or "") == f_seller]
    if q:
        shown = [o for o in shown if q in o["id"].lower() or q in o["buyer"]["name"].lower() or q in o["buyer"]["email"] or q in (o.get("payment") or {}).get("ref", "").lower()]
    refs = [p.get("image") for p in s["products"]] + [s["payment"].get("qr"), s["payment"].get("qr2")]
    img_map = run_on_bot(D._img_map(refs), 60)
    base = site_url()
    return D.page("shop_admin.html", active="shop", tab=tab, s=s, orders=shown[:300], total_orders=len(orders), stats=stats,
                  todo=sum(1 for o in orders if o["status"] == "payment_submitted"),
                  revenue=sum(o["total"] for o in orders if o["status"] in PAID_STATES),
                  f_status=f_status, f_seller=f_seller, q=q, statuses=STATUSES, status_label=STATUS_LABEL, fmt_dt=fmt_dt, peso=peso, base=base,
                  channels=D.channel_options(D.primary_guild()), img_map=img_map, can_upload=bool(B.ASSET_CHANNEL_ID), mail_ready=mail_ready(),
                  zones=ZONES, pay_methods=PAY_METHODS, merch_count=len(run_on_bot(B.get_config(), 15)["merch"]["products"]))


@admin_bp.route("/admin/shop/order/<oid>")
@_guarded
def admin_order(oid):
    D = _D()
    o = STORE.get(oid)
    if not o:
        return D.back((False, "That order wasn't found."), "/admin/shop")
    s = cfg()
    p = o.get("payment") or {}
    dups = [STORE.get(x) for x in p.get("dup", []) if STORE.get(x)]
    return D.page("shop_order_admin.html", active="shop", o=o, s=s, statuses=STATUSES, status_label=STATUS_LABEL, fmt_dt=fmt_dt, peso=peso, dups=dups,
                  link=f"{site_url()}/shop/order/{o['token']}", sellers=s["sellers"], mail_ready=mail_ready(), paid_states=PAID_STATES)


@admin_bp.route("/admin/shop/order/<oid>/do", methods=["POST"])
@_guarded
def admin_order_do(oid):
    D = _D()
    by = session_name()
    act = request.form.get("act")
    to = f"/admin/shop/order/{oid}"
    try:
        if act == "paid":
            return D.back(admin_set_status(oid, "paid", by, _form("note", 300), email=bool(request.form.get("email"))), to)
        if act == "notfound":
            return D.back(admin_payment_not_found(oid, by, _form("note", 300)), to)
        if act == "status":
            st = request.form.get("status", "")
            return D.back(admin_set_status(oid, st, by, _form("note", 300), _form("courier", 40), _form("number", 60), email=bool(request.form.get("email"))), to)
        o = STORE.get(oid)
        if not o:
            return D.back((False, "That order wasn't found."), "/admin/shop")
        if act == "seller":
            sel = seller_by_code(cfg(), request.form.get("seller", ""))
            old = o["seller"].get("name") or "Direct"
            o["seller"] = {"code": sel["code"], "name": sel["name"]} if sel else {"code": "", "name": ""}
            o["history"].append({"ts": now_ts(), "status": "note", "by": by, "note": f"Seller changed from {old} to {o['seller'].get('name') or 'Direct'}"})
            STORE.save(o)
            return D.back((True, "Seller updated."), to)
        if act == "fee":
            if o["status"] not in ("awaiting_payment", "payment_submitted"):
                raise ValueError("The fee can only be changed before payment is confirmed.")
            new = _money("fee")
            old = o["fee"]
            o["fee"], o["total"] = new, o["subtotal"] + new
            o["history"].append({"ts": now_ts(), "status": "note", "by": by, "note": f"Shipping fee changed from {peso(old)} to {peso(new)}. New total {peso(o['total'])}"})
            STORE.save(o)
            return D.back((True, f"Shipping fee is now {peso(new)}. Tell the buyer the new total ({peso(o['total'])}). Their order page already shows it."), to)
        if act == "note":
            o["admin_note"] = _form("note", 600)
            STORE.save(o)
            return D.back((True, "Note saved."), to)
        if act == "resend":
            ok, m = email_buyer(o, "placed" if o["status"] in ("awaiting_payment", "payment_submitted") else o["status"] if o["status"] in EMAIL_ON else "paid")
            STORE.save(o)
            return D.back((ok, "Email sent." if ok else m), to)
    except ValueError as e:
        return D.back((False, str(e)), to)
    return D.back((False, "Nothing happened."), to)


def session_name():
    from flask import session
    return session.get("name") or "Admin"


@admin_bp.route("/admin/shop/sellers/save", methods=["POST"])
@_guarded
def admin_seller_save():
    D = _D()
    try:
        name = _form("name", 40)
        if not name:
            raise ValueError("Enter the seller's name.")
        code = slug(_form("code", 24) or name)
        old = _form("old", 24)
        email = _form("email", 120).lower()
        if not re.fullmatch(r"[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}", email):
            raise ValueError("Enter the seller's email address. Their order alerts are sent there.")

        def f(s):
            if any(x["code"] == code and x["code"] != old for x in s["sellers"]):
                raise ValueError("That link name is already used by another seller.")
            if old:
                for x in s["sellers"]:
                    if x["code"] == old:
                        x["code"], x["name"], x["email"] = code, name, email
            else:
                if len(s["sellers"]) >= 12:
                    raise ValueError("You can have up to 12 sellers.")
                s["sellers"].append({"code": code, "name": name, "email": email})
        mutate(f)
        return D.back((True, f"Saved {name}. Their link is {site_url()}/shop/s/{code}"), "/admin/shop?tab=sellers")
    except ValueError as e:
        return D.back((False, str(e)), "/admin/shop?tab=sellers")


@admin_bp.route("/admin/shop/sellers/delete", methods=["POST"])
@_guarded
def admin_seller_delete():
    D = _D()
    code = _form("code", 24)
    mutate(lambda s: s.__setitem__("sellers", [x for x in s["sellers"] if x["code"] != code]))
    return D.back((True, "Seller removed. Their past orders keep their name."), "/admin/shop?tab=sellers")


@admin_bp.route("/admin/shop/products/save", methods=["POST"])
@_guarded
def admin_product_save():
    D = _D()
    to = "/admin/shop?tab=products"
    try:
        name = _form("name", 80)
        if not name:
            raise ValueError("Give the product a name.")
        price = _money("price")
        if price <= 0:
            raise ValueError("Enter a price above 0.")
        opts = [x.strip()[:30] for x in re.split(r"[,\n]", _form("options", 300)) if x.strip()][:20]
        pid = _form("id", 40)
        data = {"name": name, "price": price, "options": opts, "option_label": _form("option_label", 20), "description": _form("description", 300),
                "image": _form("image", 300), "max_qty": max(1, min(50, _money("max_qty", 10) or 10)), "weight": max(0, _money("weight", 0)), "available": bool(request.form.get("available"))}

        def f(s):
            if pid and pid != "new":
                for p in s["products"]:
                    if p["id"] == pid:
                        p.update(data)
                        return
            if len(s["products"]) >= 60:
                raise ValueError("You can have up to 60 products.")
            data["id"] = "p" + secrets.token_hex(3)
            s["products"].append(data)
        mutate(f)
        return D.back((True, f"Saved {name}."), to)
    except ValueError as e:
        return D.back((False, str(e)), to)


@admin_bp.route("/admin/shop/products/delete", methods=["POST"])
@_guarded
def admin_product_delete():
    D = _D()
    pid = _form("id", 40)
    mutate(lambda s: s.__setitem__("products", [p for p in s["products"] if p["id"] != pid]))
    return D.back((True, "Product deleted. Past orders keep their details."), "/admin/shop?tab=products")


@admin_bp.route("/admin/shop/products/move", methods=["POST"])
@_guarded
def admin_product_move():
    pid, d = _form("id", 40), -1 if request.form.get("d") == "up" else 1

    def f(s):
        ps = s["products"]
        i = next((k for k, p in enumerate(ps) if p["id"] == pid), None)
        if i is not None and 0 <= i + d < len(ps):
            ps[i], ps[i + d] = ps[i + d], ps[i]
    mutate(f)
    return redirect("/admin/shop?tab=products")


@admin_bp.route("/admin/shop/products/import", methods=["POST"])
@_guarded
def admin_product_import():
    D = _D()

    async def go():
        full = await B.get_config()
        s = shop_cfg(full)
        n = 0
        for m in full["merch"]["products"]:
            pid = "m_" + re.sub(r"\W", "", m["id"])[:30]
            if any(p["id"] == pid for p in s["products"]):
                continue
            digits = re.sub(r"[^\d.]", "", str(m.get("price", "")))
            s["products"].append({"id": pid, "name": m.get("name") or m.get("label"), "price": int(round(float(digits or 0))), "options": [], "option_label": "",
                                  "description": re.sub(r"[*~_`]", "", m.get("note") or "")[:300], "image": m.get("image", ""), "max_qty": 10, "available": True})
            n += 1
        await B.save_config()
        return n
    n = run_on_bot(go(), 60)
    return D.back((True, f"Added {n} item(s) from your Discord merch panel. Check the prices and add sizes where needed.") if n else (True, "Everything from your merch panel is already here."), "/admin/shop?tab=products")


@admin_bp.route("/admin/shop/settings", methods=["POST"])
@_guarded
def admin_settings():
    D = _D()
    to = "/admin/shop?tab=settings"
    try:
        F = request.form
        vals = dict(
            open=bool(F.get("open")), name=_form("name", 60) or DEFAULTS["name"], tagline=_form("tagline", 200),
            notify_channel=_form("notify_channel", 25),
            payment=dict(qr=_form("qr", 300), qr2=_form("qr2", 300), method=_form("pay_method", 30) or "GCash", number=_form("number", 40), account_name=_form("account_name", 60), note=_form("pay_note", 200)),
            delivery=dict(pickup=bool(F.get("pickup")), delivery=bool(F.get("delivery")), pickup_note=_form("pickup_note", 200), delivery_note=_form("delivery_note", 200)),
            email=dict(on=bool(F.get("email_on")), from_name=_form("from_name", 40) or "The Door Stoppers", reply_to=""),
            report_channel=_form("report_channel", 25), terms=_terms(),
            contact=dict(tiktok=_social("tiktok", "tiktok.com"), instagram=_social("instagram", "instagram.com"), facebook=_social("facebook", "facebook.com", "fb.com", "fb.me")))
        vals["shipping"] = dict(courier=_form("courier", 40), free_over=_money("free_over"), default_weight=max(50, _money("default_weight", 300) or 300),
                                rates={z: {"base": _money(f"base_{z}"), "extra": _money(f"extra_{z}")} for z, _n in ZONES})
        if not (vals["delivery"]["pickup"] or vals["delivery"]["delivery"]):
            raise ValueError("Turn on pickup, delivery, or both.")

        def f(s):
            for k, v in vals.items():
                if isinstance(v, dict):
                    s[k].update(v)
                else:
                    s[k] = v
        mutate(f)
        return D.back((True, "Shop settings saved."), to)
    except ValueError as e:
        return D.back((False, str(e)), to)


@admin_bp.route("/admin/shop/email-test", methods=["POST"])
@_guarded
def admin_email_test():
    D = _D()
    to_addr = _form("to", 120)
    s = cfg()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", to_addr):
        return D.back((False, "Enter a valid email address to send the test to."), "/admin/shop?tab=settings")
    ok, m = send_email(to_addr, "Test email from your shop", _email_page("It works!", ["Your shop can send emails through Gmail."], [("Shop", s["name"])], "", "", s),
                       "Your shop can send emails through Gmail.", s)
    return D.back((ok, f"Test email sent to {to_addr}. Check the inbox and the spam folder." if ok else m), "/admin/shop?tab=settings")


@admin_bp.route("/admin/shop/export.csv")
@_guarded
def admin_export():
    return Response("﻿" + export_csv(), mimetype="text/csv", headers={"Content-Disposition": "attachment; filename=tds-orders.csv"})


def register_admin(app):
    app.register_blueprint(admin_bp)
