"""Storefront and admin templates, CSS and JS for tds_shop.py (served from this file, no build step)."""
import hashlib

CSS = r"""
:root{--bg:#17121E;--bg2:#1F1828;--card:#271F33;--line:#3A3047;--tx:#F3EEF8;--dim:#ADA3BF;--brass:#F4B63F;--brassHi:#FFCB63;--ink:#2B1D02;--ok:#4DC38A;--bad:#FF8A95;
--display:"Bricolage Grotesque","Hanken Grotesk",system-ui,sans-serif;--body:"Hanken Grotesk",system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%;scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--tx);font:16px/1.55 var(--body);min-height:100vh;display:flex;flex-direction:column}
a{color:inherit}h1,h2,h3{font-family:var(--display);letter-spacing:-.02em;margin:0;line-height:1.1}
button,input,select,textarea{font:inherit;color:inherit}
:focus-visible{outline:3px solid rgba(244,182,63,.7);outline-offset:2px}
.hidden{display:none!important}.wrap{width:min(1080px,100% - 32px);margin:0 auto}
.sr{position:absolute;left:-9999px;width:1px;height:1px;overflow:hidden}
.hp{position:absolute;left:-9999px;top:auto;width:1px;height:1px;overflow:hidden}

/* top bar */
.bar{position:sticky;top:0;z-index:30;background:rgba(23,18,30,.92);backdrop-filter:blur(8px);border-bottom:1px solid var(--line)}
.bar .wrap{display:flex;align-items:center;justify-content:space-between;gap:14px;height:64px}
.brand{display:flex;align-items:center;gap:12px;text-decoration:none;font:700 18px var(--display);min-width:0}
.brand img{height:38px;width:auto;flex:none}.brand span{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.nav{display:flex;gap:6px;align-items:center}
.nav a{padding:9px 14px;border-radius:99px;text-decoration:none;font-weight:600;color:var(--dim)}
.nav a:hover{color:var(--tx)}
.cartbtn{background:var(--brass);color:var(--ink)!important;font-weight:800!important;display:inline-flex;gap:8px;align-items:center}
.cartbtn:hover{background:var(--brassHi)}
.cartbtn b{background:var(--ink);color:var(--brass);border-radius:99px;min-width:22px;height:22px;display:grid;place-items:center;font-size:12.5px;padding:0 6px}
.cartbtn b:empty,.cartbtn b[data-n="0"]{display:none}

.seller{background:linear-gradient(90deg,#3A2B14,#2A2112);border-bottom:1px solid #5A4318;color:#FFE2A4;font-weight:600;font-size:14.5px}
.seller .wrap{padding:9px 0;display:flex;gap:8px;align-items:center}.seller i{width:8px;height:8px;border-radius:50%;background:var(--brass);flex:none}

/* hero */
.hero{padding:54px 0 30px;position:relative}
.hero h1{font-size:clamp(36px,7vw,68px);font-weight:800;max-width:14ch}
.hero p{color:var(--dim);font-size:18px;max-width:52ch;margin:16px 0 0}
.closed{margin:22px 0 0;padding:14px 18px;border:1px solid #6B4A52;background:#2E1C25;border-radius:12px;color:#FFC3CA;font-weight:600}

/* product doors */
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:22px;padding:14px 0 70px}
.door{background:var(--card);border:1px solid var(--line);border-radius:140px 140px 18px 18px;overflow:hidden;display:flex;flex-direction:column;position:relative;transition:border-color .2s,transform .2s}
.door:hover{border-color:#6B5688;transform:translateY(-3px)}
.door .ph{aspect-ratio:1/1.05;background:#120E19;display:grid;place-items:center;overflow:hidden}
.door .ph img{width:100%;height:100%;object-fit:cover;display:block}
.door .ph span{color:var(--dim);font:700 15px var(--display)}
.door .in{padding:16px 18px 18px;display:grid;gap:10px;flex:1;align-content:start}
.door h3{font-size:20px}.price{font:800 22px var(--display);color:var(--brass)}
.door p{margin:0;color:var(--dim);font-size:14.5px}
.row{display:flex;gap:10px;align-items:center}
select,input[type=text],input[type=email],input[type=tel],input[type=number],textarea{width:100%;background:#120E19;border:1px solid var(--line);border-radius:10px;padding:12px 14px;font-size:16px}
select{appearance:none;background-image:linear-gradient(45deg,transparent 50%,var(--dim) 50%),linear-gradient(135deg,var(--dim) 50%,transparent 50%);background-position:calc(100% - 20px) 50%,calc(100% - 14px) 50%;background-size:6px 6px;background-repeat:no-repeat;padding-right:36px}
textarea{resize:vertical;min-height:84px}
.qty{display:inline-flex;align-items:center;border:1px solid var(--line);border-radius:99px;background:#120E19;flex:none}
.qty button{width:38px;height:40px;background:none;border:0;font-size:20px;cursor:pointer;color:var(--tx)}
.qty button:hover{color:var(--brass)}.qty output{min-width:26px;text-align:center;font-weight:700}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:10px;padding:13px 22px;border-radius:12px;border:0;font-weight:800;cursor:pointer;background:var(--brass);color:var(--ink);text-decoration:none;font-size:16px}
.btn:hover{background:var(--brassHi)}.btn:disabled{opacity:.55;cursor:wait}
.btn.ghost{background:transparent;border:1px solid var(--line);color:var(--tx);font-weight:700}.btn.ghost:hover{border-color:var(--brass);background:transparent}
.btn.block{width:100%}.btn.sm{padding:9px 14px;font-size:14px}
.add{flex:1;white-space:nowrap;padding:13px 14px}.knob{width:14px;height:14px;border-radius:50%;background:var(--ink);box-shadow:inset 0 0 0 3px rgba(255,255,255,.25);flex:none}
.empty{padding:50px 20px;text-align:center;color:var(--dim);border:2px dashed var(--line);border-radius:18px}
.empty b{display:block;color:var(--tx);font:700 22px var(--display);margin-bottom:6px}

.dock{position:fixed;left:0;right:0;bottom:0;z-index:40;padding:12px 16px calc(12px + env(safe-area-inset-bottom));background:rgba(23,18,30,.96);border-top:1px solid var(--line);transform:translateY(110%);transition:transform .25s}
.dock.on{transform:none}.dock .wrap{display:flex;align-items:center;justify-content:space-between;gap:14px}
.dock b{font:800 18px var(--display)}.dock small{color:var(--dim);display:block}
.flash{position:fixed;left:50%;bottom:92px;transform:translateX(-50%) translateY(20px);background:var(--ok);color:#06241A;padding:10px 18px;border-radius:99px;font-weight:700;opacity:0;pointer-events:none;transition:.25s;z-index:60}
.flash.on{opacity:1;transform:translateX(-50%)}

/* panels */
.panel{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:24px}
.panel h2{font-size:22px;margin-bottom:6px}.panel .hint{color:var(--dim);font-size:14.5px;margin:0 0 18px}
.two{display:grid;grid-template-columns:minmax(0,1.15fr) minmax(0,.85fr);gap:24px;align-items:start;padding:34px 0 80px}
.stack{display:grid;gap:20px}
.field{display:grid;gap:6px;margin-bottom:16px}.field label,.field .lbl{font-weight:700;font-size:14.5px}.field small{color:var(--dim)}
.split{display:grid;grid-template-columns:1fr 1fr;gap:14px}
.choice{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.choice label{border:1px solid var(--line);border-radius:12px;padding:14px;cursor:pointer;display:grid;gap:2px;background:#120E19}
.choice label:has(input:checked){border-color:var(--brass);background:#2A2112}
.choice input{position:absolute;opacity:0;pointer-events:none}.choice b{font-size:16px}.choice small{color:var(--dim)}
.err{background:#3A1B24;border:1px solid #7A3340;color:#FFC3CA;padding:12px 16px;border-radius:12px;margin-bottom:18px;font-weight:600}
.okbox{background:#15301F;border:1px solid #2B6B47;color:#B8F0D2;padding:12px 16px;border-radius:12px;margin-bottom:18px;font-weight:600}
.lines{display:grid;gap:0}
.line{display:grid;grid-template-columns:1fr auto;gap:4px 14px;padding:14px 0;border-bottom:1px solid var(--line);align-items:center}
.line:last-child{border-bottom:0}.line b{font-weight:700}.line small{color:var(--dim);display:block}.line .amt{font-weight:700;text-align:right}
.line .ctl{grid-column:1/-1;display:flex;gap:12px;align-items:center}
.link{background:none;border:0;color:var(--dim);text-decoration:underline;cursor:pointer;font-size:14px;padding:0}.link:hover{color:var(--bad)}
.sum{display:grid;gap:8px;padding-top:14px;border-top:1px solid var(--line);margin-top:6px}
.sum div{display:flex;justify-content:space-between;color:var(--dim)}.sum .t{color:var(--tx);font:800 22px var(--display)}
.aside{position:sticky;top:84px}

/* order page */
.ohead{padding:36px 0 10px}.ohead h1{font-size:clamp(30px,5vw,44px)}.ohead p{color:var(--dim);margin:8px 0 0}
.badge{display:inline-flex;gap:8px;align-items:center;padding:6px 14px;border-radius:99px;font-weight:800;font-size:14px;background:#2A2112;color:#FFD98A;border:1px solid #5A4318}
.badge.good{background:#15301F;color:#B8F0D2;border-color:#2B6B47}.badge.bad{background:#3A1B24;color:#FFC3CA;border-color:#7A3340}
.steps{display:grid;grid-template-columns:repeat(6,1fr);gap:6px;margin:26px 0 8px;counter-reset:s}
.steps li{list-style:none;text-align:center;font-size:12.5px;color:var(--dim);position:relative;padding-top:30px;font-weight:600}
.steps li::before{content:"";position:absolute;top:6px;left:50%;width:14px;height:14px;margin-left:-7px;border-radius:50%;background:var(--line);z-index:1}
.steps li::after{content:"";position:absolute;top:12px;left:-50%;width:100%;height:2px;background:var(--line)}
.steps li:first-child::after{display:none}
.steps li.done{color:var(--tx)}.steps li.done::before,.steps li.done::after{background:var(--brass)}
.steps li.now::before{box-shadow:0 0 0 5px rgba(244,182,63,.25)}
.steps.cancel li{opacity:.4}
.qrbox{display:grid;gap:14px;justify-items:center;text-align:center;padding:10px 0}
.qrbox img{width:min(330px,100%);border-radius:14px;background:#fff;padding:10px;display:block}
.amount{font:800 34px var(--display);color:var(--brass)}
.more{width:100%;border-top:1px solid var(--line);padding-top:14px}.more summary{cursor:pointer;font-weight:700;color:var(--brass);list-style:none;text-align:center}.more summary::-webkit-details-marker{display:none}.more[open] summary{margin-bottom:10px}
.kv{display:grid;gap:0;width:100%;text-align:left}.kv div{display:flex;justify-content:space-between;gap:16px;padding:9px 0;border-bottom:1px solid var(--line)}.kv div:last-child{border:0}.kv span{color:var(--dim)}.kv b{text-align:right;word-break:break-word}
.how{margin:0;padding-left:22px;display:grid;gap:8px;color:var(--dim)}.how b{color:var(--tx)}
.hist{display:grid;gap:12px;margin:0;padding:0;list-style:none}.hist li{display:grid;grid-template-columns:auto 1fr;gap:12px}.hist i{width:10px;height:10px;border-radius:50%;background:var(--brass);margin-top:7px}.hist small{color:var(--dim);display:block}
.find{border-top:1px solid var(--line);padding:46px 0 60px}.find h2{font-size:26px;margin-bottom:6px}.find p{color:var(--dim);margin:0 0 18px}
.find form{display:grid;grid-template-columns:1fr 1.4fr auto;gap:12px;align-items:start;max-width:760px}
footer{margin-top:auto;border-top:1px solid var(--line);padding:26px 0 34px;color:var(--dim);font-size:13.5px}
footer .wrap{display:flex;gap:18px;justify-content:space-between;flex-wrap:wrap}
@media(max-width:820px){.two{grid-template-columns:1fr}.aside{position:static}.find form{grid-template-columns:1fr}.steps li{font-size:11px}.nav a:not(.cartbtn){display:none}.hero{padding-top:34px}}
@media(max-width:520px){.split,.choice{grid-template-columns:1fr}.steps{grid-template-columns:repeat(3,1fr);row-gap:20px}.steps li::after{display:none}.brand span{max-width:130px}}
.success{text-align:center;padding:44px 0 8px}
.success .lab{color:var(--dim);font-weight:700;font-size:15px}
.success .num{font-family:var(--display);font-weight:800;line-height:1;color:var(--brass);font-size:clamp(46px,13vw,128px);letter-spacing:-.03em;margin:6px 0 10px;word-break:break-all}
.success h1{font-size:clamp(28px,5vw,44px);margin:6px 0 10px}
.success p{color:var(--dim);max-width:58ch;margin:0 auto 14px;font-size:17px}
.success .tick{display:inline-grid;place-items:center;width:54px;height:54px;border-radius:50%;background:#15301F;border:1px solid #2B6B47;color:#B8F0D2;font-size:28px;font-weight:800;margin-bottom:8px}
.terms{margin:0;padding-left:20px;display:grid;gap:8px;color:var(--dim)}.terms b{color:var(--tx)}
.flinks{display:flex;gap:14px;flex-wrap:wrap}.flinks a{font-weight:700}
@media(prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important;scroll-behavior:auto}}
"""

JS = r"""
(function(){
'use strict';
var KEY='tds_cart_v1';
function load(){try{var c=JSON.parse(localStorage.getItem(KEY)||'[]');return Array.isArray(c)?c:[]}catch(e){return[]}}
function save(c){try{localStorage.setItem(KEY,JSON.stringify(c))}catch(e){}}
var cat={};try{JSON.parse(document.getElementById('catalog').textContent).forEach(function(p){cat[p.id]=p})}catch(e){}
var peso=function(n){return '₱'+Math.round(n).toLocaleString('en-US')};
function clean(c){return c.filter(function(l){var p=cat[l.pid];return p&&l.qty>0&&(!p.options.length||p.options.indexOf(l.option)>-1)}).map(function(l){return{pid:l.pid,option:l.option||'',qty:Math.min(l.qty,cat[l.pid].max)}})}
function count(c){return c.reduce(function(a,l){return a+l.qty},0)}
function sub(c){return c.reduce(function(a,l){return a+cat[l.pid].price*l.qty},0)}
function $(s,r){return (r||document).querySelector(s)}function $$(s,r){return Array.prototype.slice.call((r||document).querySelectorAll(s))}
var cart=clean(load());save(cart);
function paint(){var n=count(cart);$$('.cartbtn b').forEach(function(b){b.textContent=n||'';b.dataset.n=n});
 var d=$('.dock');if(d){d.classList.toggle('on',n>0);var t=$('.dock b');if(t)t.textContent=peso(sub(cart));var s=$('.dock small');if(s)s.textContent=n+(n===1?' item':' items')+' in your cart'}}
function flash(m){var f=$('.flash');if(!f)return;f.textContent=m;f.classList.add('on');clearTimeout(flash.t);flash.t=setTimeout(function(){f.classList.remove('on')},1800)}
var page=document.body.dataset.page;

if(page==='home'){
 $$('.door[data-pid]').forEach(function(card){
  var q=1,out=$('output',card),p=cat[card.dataset.pid];
  $$('.qty button',card).forEach(function(b){b.addEventListener('click',function(){q=Math.max(1,Math.min(p.max,q+(b.dataset.d==='+'?1:-1)));out.textContent=q})});
  $('.add',card).addEventListener('click',function(){
   var sel=$('select',card),opt=sel?sel.value:'';
   if(sel&&!opt){sel.focus();flash('Choose an option first');return}
   var hit=cart.filter(function(l){return l.pid===p.id&&l.option===opt})[0];
   if(hit)hit.qty=Math.min(p.max,hit.qty+q);else cart.push({pid:p.id,option:opt,qty:q});
   save(cart);paint();flash('Added to your cart');q=1;out.textContent=1});
 });
}

if(page==='checkout'){
 var list=$('#cartlist'),form=$('#orderform'),ship={provinces:[],rates:{},free_over:0},zoneOf={};try{ship=JSON.parse($('#ship').textContent);ship.provinces.forEach(function(p){zoneOf[p[0]]=p[1]})}catch(e){}
 function weight(){return cart.reduce(function(a,l){return a+cat[l.pid].w*l.qty},0)}
 function quote(){var pv=$('#prov'),z=pv&&zoneOf[pv.value];if(!z)return null;var r=ship.rates[z],f=r[0]+r[1]*Math.max(0,Math.ceil((weight()-1000)/1000));if(ship.free_over>0&&sub(cart)>=ship.free_over)f=0;return f}
 function draw(){
  list.innerHTML='';
  if(!cart.length){$('#has').classList.add('hidden');$('#none').classList.remove('hidden');return}
  $('#has').classList.remove('hidden');$('#none').classList.add('hidden');
  cart.forEach(function(l,i){var p=cat[l.pid],row=document.createElement('div');row.className='line';
   row.innerHTML='<div><b></b><small></small></div><div class="amt"></div><div class="ctl"><span class="qty"><button type="button" data-d="-" aria-label="One less">−</button><output>'+l.qty+'</output><button type="button" data-d="+" aria-label="One more">+</button></span><button type="button" class="link">Remove</button></div>';
   $('b',row).textContent=p.name;$('small',row).textContent=(l.option?l.option+' · ':'')+peso(p.price)+' each';$('.amt',row).textContent=peso(p.price*l.qty);
   $$('.qty button',row).forEach(function(b){b.addEventListener('click',function(){l.qty=Math.max(1,Math.min(p.max,l.qty+(b.dataset.d==='+'?1:-1)));save(cart);paint();draw()})});
   $('.link',row).addEventListener('click',function(){cart.splice(i,1);save(cart);paint();draw()});
   list.appendChild(row)});
  totals()}
 function totals(){var m=($('input[name=method]:checked')||{}).value,q=m==='delivery'?quote():0,f=q||0,s=sub(cart);
  $('#s-sub').textContent=peso(s);$('#s-fee').textContent=q===null?'Choose your province':(q?peso(q):'Free');$('#s-total').textContent=q===null?peso(s)+' + shipping':peso(s+f);
  $('#addr').classList.toggle('hidden',m!=='delivery');$('#addr textarea').required=(m==='delivery');$('#prov').required=(m==='delivery');
  $('#row-fee').classList.toggle('hidden',m!=='delivery')}
 $$('input[name=method]').forEach(function(r){r.addEventListener('change',totals)});
 var pv=$('#prov');if(pv)pv.addEventListener('change',totals);
 form.addEventListener('submit',function(){$('#cartfield').value=JSON.stringify(cart);var b=$('button[type=submit]',form);b.disabled=true;b.textContent='Placing your order…'});
 draw();
}

if(page==='order'){
 if(/[?&]new=1/.test(location.search)){save([]);cart=[];history.replaceState(null,'',location.pathname)}
 $$('[data-copy]').forEach(function(b){b.addEventListener('click',function(){
  var t=b.dataset.copy==='url'?location.href.split('?')[0]:b.dataset.copy;
  (navigator.clipboard?navigator.clipboard.writeText(t):Promise.reject()).then(function(){var o=b.textContent;b.textContent='Copied';setTimeout(function(){b.textContent=o},1500)},function(){})})});
 var f=$('#payform');if(f)f.addEventListener('submit',function(){var b=$('button[type=submit]',f);b.disabled=true;b.textContent='Sending…'});
}
paint();
})();
"""

BASE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{% block title %}{{ shop.name }}{% endblock %}</title>
<meta name="theme-color" content="#17121E">{% block meta %}<meta name="description" content="{{ shop.tagline }}">{% endblock %}
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,600..800&family=Hanken+Grotesk:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<link rel="icon" href="/shop/assets/logo.svg" type="image/svg+xml">
<link rel="stylesheet" href="/shop/assets/shop.css?v={{ v }}"></head>
<body data-page="{{ page }}">
<header class="bar"><div class="wrap">
  <a class="brand" href="/shop"><img src="/shop/assets/logo.svg" alt=""><span>{{ shop.name }}</span></a>
  <nav class="nav" aria-label="Shop"><a href="/shop#find">Find my order</a><a class="cartbtn" href="/shop/checkout" aria-label="Open your cart">Cart <b data-n="0"></b></a></nav>
</div></header>
{% if seller %}<div class="seller"><div class="wrap"><i></i>You're shopping with {{ seller.name }}. Your order will be credited to them.</div></div>{% endif %}
{% block body %}{% endblock %}
<footer><div class="wrap"><span class="flinks">Contact us: {% for n, k in [('TikTok','tiktok'),('Instagram','instagram'),('Facebook','facebook')] if shop.contact[k] %}<a href="{{ shop.contact[k] }}" target="_blank" rel="noopener noreferrer">{{ n }}</a>{% endfor %}<a href="/shop/report">Report a problem</a></span><span>© The Door Stoppers. Payments are made in your own GCash or bank app. We never see your card or login details.</span><span>We only use your details to deliver your order.</span></div></footer>
<div class="flash" role="status"></div>
<script id="catalog" type="application/json">{{ catalog|tojson if catalog is defined else '[]' }}</script>
<script src="/shop/assets/shop.js?v={{ v }}" defer></script></body></html>"""

HOME = r"""{% extends "shop_base.html" %}{% set page = "home" %}
{% block body %}
<section class="hero"><div class="wrap"><h1>{{ shop.name }}</h1><p>{{ shop.tagline }}</p>
{% if not shop.open %}<div class="closed">The shop is closed for now. Check back soon.</div>{% endif %}</div></section>
<section class="wrap" id="merch">
{% if prods %}<div class="grid">
{% for p in prods %}<article class="door" data-pid="{{ p.id }}">
  <div class="ph">{% if p.image %}<img src="/shop/img/{{ p.id }}?v={{ v }}" alt="{{ p.name }}" loading="lazy">{% else %}<span>{{ p.name }}</span>{% endif %}</div>
  <div class="in"><h3>{{ p.name }}</h3><div class="price">{{ p.price|float|round|int|peso }}</div>{% if p.description %}<p>{{ p.description }}</p>{% endif %}
    {% if p.options %}<label class="sr" for="o-{{ p.id }}">Option</label><select id="o-{{ p.id }}"><option value="">Choose {{ p.option_label or 'an option' }}</option>{% for o in p.options %}<option>{{ o }}</option>{% endfor %}</select>{% endif %}
    {% if shop.open %}<div class="row"><span class="qty"><button type="button" data-d="-" aria-label="One less">−</button><output>1</output><button type="button" data-d="+" aria-label="One more">+</button></span>
    <button type="button" class="btn add"><i class="knob"></i>Add to cart</button></div>{% endif %}</div>
</article>{% endfor %}</div>
{% else %}<div class="empty" style="margin:20px 0 70px"><b>Nothing here yet</b>New merch is coming. Check back soon.</div>{% endif %}
</section>
<section class="find wrap" id="find"><h2>Already ordered?</h2><p>Enter your order number and the email you used. You can also open the link in your confirmation email.</p>
{% if request.args.get('nf') %}<div class="err" style="max-width:760px">We couldn't find that order. Check the order number (like TDS-1001) and your email.</div>{% endif %}
{% if request.args.get('e') %}<div class="err" style="max-width:760px">Please wait a moment and try again.</div>{% endif %}
<form method="post" action="/shop/find"><input type="hidden" name="ft" value="{{ ft }}">
<div class="field" style="margin:0"><label class="sr" for="fo">Order number</label><input id="fo" name="order" type="text" placeholder="Order number, e.g. TDS-1001" required maxlength="20" autocomplete="off"></div>
<div class="field" style="margin:0"><label class="sr" for="fe">Email</label><input id="fe" name="email" type="email" placeholder="Your email" required maxlength="120" autocomplete="email"></div>
<button class="btn ghost">Find my order</button></form></section>
<div class="dock" role="region" aria-label="Cart"><div class="wrap"><div><b>₱0</b><small>0 items in your cart</small></div><a class="btn" href="/shop/checkout"><i class="knob"></i>Checkout</a></div></div>
{% endblock %}"""

CHECKOUT = r"""{% extends "shop_base.html" %}{% set page = "checkout" %}{% block title %}Checkout · {{ shop.name }}{% endblock %}
{% block meta %}<meta name="robots" content="noindex">{% endblock %}
{% block body %}
<div class="wrap"><div class="ohead"><h1>Checkout</h1><p>Fill this in, then you'll see the QR code to pay.</p></div>
<div id="none" class="empty hidden" style="margin:20px 0 70px"><b>Your cart is empty</b><a class="btn" href="/shop" style="margin-top:14px">Choose merch</a></div>
<div id="has" class="two">
<form id="orderform" method="post" action="/shop/checkout" class="stack" autocomplete="on">
 {% if error %}<div class="err" role="alert">{{ error }}</div>{% endif %}
 <input type="hidden" name="ft" value="{{ ft }}"><input type="hidden" name="cart" id="cartfield">
 <div class="hp" aria-hidden="true"><label>Leave this empty<input type="text" name="website" tabindex="-1" autocomplete="off"></label></div>
 <div class="panel"><h2>Your details</h2><p class="hint">We email your order updates here.</p>
  <div class="field"><label for="n">Full name</label><input id="n" name="name" type="text" required maxlength="80" autocomplete="name" value="{{ f.get('name','') }}"></div>
  <div class="split"><div class="field"><label for="e">Email</label><input id="e" name="email" type="email" required maxlength="120" autocomplete="email" value="{{ f.get('email','') }}"></div>
  <div class="field"><label for="p">Mobile number</label><input id="p" name="phone" type="tel" required maxlength="20" autocomplete="tel" inputmode="tel" value="{{ f.get('phone','') }}"></div></div></div>
 <div class="panel"><h2>How do you want it?</h2><p class="hint">&nbsp;</p>
  <div class="choice">
   {% if shop.delivery.pickup %}<label><input type="radio" name="method" value="pickup" {% if f.get('method','pickup')=='pickup' or not shop.delivery.delivery %}checked{% endif %}><b>Pickup</b><small>{{ shop.delivery.pickup_note }}</small></label>{% endif %}
   {% if shop.delivery.delivery %}<label><input type="radio" name="method" value="delivery" {% if f.get('method')=='delivery' or not shop.delivery.pickup %}checked{% endif %}><b>Delivery</b><small>{{ shop.delivery.delivery_note }}{% if shop.shipping.free_over|int %} Free shipping on orders of {{ shop.shipping.free_over|int|peso }} or more.{% endif %}</small></label>{% endif %}
  </div>
  <div id="addr" class="hidden" style="margin-top:16px"><div class="field"><label for="prov">Province</label><select id="prov" name="province" autocomplete="address-level1"><option value="">Choose your province</option>{% for n, z in ship.provinces %}<option {{ 'selected' if f.get('province')==n }}>{{ n }}</option>{% endfor %}</select><small>Metro Manila is listed first. We use this to work out your shipping fee{% if shop.shipping.courier %} ({{ shop.shipping.courier }}){% endif %}.</small></div>
  <div class="field"><label for="a">Street address</label><textarea id="a" name="address" maxlength="300" autocomplete="street-address" placeholder="House no., street, barangay, city, ZIP">{{ f.get('address','') }}</textarea></div></div>
  <script id="ship" type="application/json">{{ ship|tojson }}</script>
  <div class="field" style="margin:16px 0 0"><label for="no">Note for us (optional)</label><textarea id="no" name="note" maxlength="300" style="min-height:64px">{{ f.get('note','') }}</textarea></div></div>
 <button class="btn block" type="submit"><i class="knob"></i>Place order and show payment QR</button>
 <p style="color:var(--dim);font-size:13.5px;margin:0">You'll pay in your own GCash or bank app. You won't be charged until you scan and send the payment yourself. By placing your order you agree to the shop rights &amp; terms below.</p>
 <details class="more"><summary>Shop rights &amp; terms</summary><ul class="terms" style="margin-top:12px">{% for l in shop.terms.split('\n') if l.strip() %}<li>{{ l }}</li>{% endfor %}</ul></details>
</form>
<aside class="aside panel"><h2>Your cart</h2><p class="hint">Prices are confirmed when you place the order.</p>
 <div id="cartlist" class="lines"></div>
 <div class="sum"><div><span>Items</span><span id="s-sub"></span></div><div id="row-fee" class="hidden"><span>Delivery</span><span id="s-fee"></span></div><div class="t"><span>Total</span><span id="s-total"></span></div></div>
 <a href="/shop" class="link" style="display:inline-block;margin-top:14px">← Add more items</a></aside>
</div></div>
{% endblock %}"""

ORDER = r"""{% extends "shop_base.html" %}{% set page = "order" %}{% block title %}Order {{ o.id }} · {{ shop.name }}{% endblock %}
{% block meta %}<meta name="robots" content="noindex,nofollow">{% endblock %}
{% block body %}
{% set st = o.status %}
{% set done = (st == 'payment_submitted') %}
<div class="wrap">
{% if done %}<div class="success" role="status"><div class="tick" aria-hidden="true">✓</div>
 <div class="lab">Your order number</div><div class="num">{{ o.id }}</div>
 <button type="button" class="btn ghost sm" data-copy="{{ o.id }}">Copy order number</button>
 <h1 style="margin-top:22px">Payment successful!</h1>
 <p>Thank you, {{ o.buyer.name.split()[0] }}! We got your reference number <b style="color:var(--tx)">{{ o.payment.ref }}</b>. The shop is now checking it against the payment we received, and we'll email you at {{ o.buyer.email }} once it's confirmed.</p></div>
 <div class="panel" style="max-width:760px;margin:18px auto 0"><h2>Shop rights &amp; terms</h2><p class="hint">Please read these. They're part of your order.</p><ul class="terms">{% for l in shop.terms.split('\n') if l.strip() %}<li>{{ l }}</li>{% endfor %}</ul></div>{% endif %}
<div class="ohead">
 <span class="badge {{ 'good' if st in ['paid','preparing','shipped','ready_pickup','completed'] else 'bad' if st=='cancelled' else '' }}">{{ status_label[st] }}</span>
 {% if not done %}<h1 style="margin-top:12px">Order {{ o.id }}</h1>{% endif %}<p style="{{ 'margin-top:12px' if done }}">Placed {{ fmt_dt(o.created) }} · {{ o.buyer.name }}{% if o.seller.name %} · Sold by {{ o.seller.name }}{% endif %}</p>
 <ol class="steps {{ 'cancel' if st=='cancelled' }}" aria-label="Order progress">{% for s in steps %}<li class="{{ 'done' if loop.index0 <= stage }}{{ ' now' if loop.index0 == stage }}">{{ s }}</li>{% endfor %}</ol></div>
<div class="two">
 <div class="stack">
 {% if error %}<div class="err" role="alert">{{ error }}</div>{% endif %}

 {% if st in ['awaiting_payment','payment_submitted'] %}
 {% if st=='awaiting_payment' %}<div class="panel"><h2>1. Pay with {{ shop.payment.method or 'GCash' }}</h2><p class="hint">Open your {{ shop.payment.method or 'GCash' }} or bank app, scan this QR, and send exactly the amount below.</p>
  <div class="qrbox">{% if has_qr %}<img src="/shop/img/qr?t={{ o.token }}&v={{ v }}" alt="Payment QR code">
   <a class="btn ghost sm" href="/shop/img/qr?t={{ o.token }}&v={{ v }}" download="TDS-payment-qr.png">Save QR to my phone</a>{% else %}<p style="color:var(--dim)">The QR code isn't ready yet. Please message us and we'll send it.</p>{% endif %}
   <div class="amount">{{ o.total|peso }}</div>
   <div class="kv">{% if shop.payment.account_name %}<div><span>Account name</span><b>{{ shop.payment.account_name }}</b></div>{% endif %}{% if shop.payment.number %}<div><span>{{ shop.payment.method or 'Account' }} number</span><b>{{ shop.payment.number }}</b></div>{% endif %}<div><span>Order</span><b>{{ o.id }}</b></div></div>
   {% if shop.payment.note %}<p style="color:var(--dim);margin:0">{{ shop.payment.note }}</p>{% endif %}
   {% if has_qr2 %}<details class="more"><summary>Can't scan? Use the backup QR</summary><div class="qrbox"><img src="/shop/img/qr2?t={{ o.token }}&v={{ v }}" alt="Backup payment QR code"><a class="btn ghost sm" href="/shop/img/qr2?t={{ o.token }}&v={{ v }}" download="TDS-backup-qr.png">Save backup QR</a><p style="color:var(--dim);margin:0;font-size:14px">Send exactly {{ o.total|peso }} and keep the reference number.</p></div></details>{% endif %}</div></div>

 {% endif %}
 <div class="panel"><h2>{{ '2. Send us your reference number' if st=='awaiting_payment' else 'Typed it wrong? Fix your reference number' }}</h2><p class="hint">{{ 'After paying, copy the reference number from your receipt and enter it below. We use it to find your payment.' if st=='awaiting_payment' else 'If you made a mistake, send the right number here and we will check that one instead.' }}</p>
  {% if st=='payment_submitted' %}<div class="okbox">You sent reference <b>{{ o.payment.ref }}</b>. You can fix it below if it's wrong.</div>{% endif %}
  <form id="payform" method="post" action="/shop/order/{{ o.token }}/pay"><input type="hidden" name="ft" value="{{ ft }}">
   <div class="hp" aria-hidden="true"><input type="text" name="website" tabindex="-1" autocomplete="off"></div>
   <div class="split"><div class="field"><label for="m">Paid with</label><select id="m" name="method" required>{% for m in methods %}<option {{ 'selected' if (o.payment.method or shop.payment.method)==m }}>{{ m }}</option>{% endfor %}</select></div>
   <div class="field"><label for="am">Amount you sent (₱)</label><input id="am" name="amount" type="number" min="1" step="1" inputmode="numeric" value="{{ o.payment.amount or o.total }}"></div></div>
   <div class="field"><label for="rf">Reference number</label><input id="rf" name="ref" type="text" required maxlength="40" autocomplete="off" autocapitalize="characters" placeholder="e.g. 1234 567 890123" value="{{ o.payment.ref or '' }}"><small>In GCash it's called "Ref No." on the receipt.</small></div>
   <button class="btn block" type="submit"><i class="knob"></i>{{ 'Update reference number' if st=='payment_submitted' else "I've paid. Send reference number" }}</button></form></div>
 {% elif st=='cancelled' %}<div class="panel"><h2>This order was cancelled</h2><p class="hint" style="margin:0 0 8px">If you already paid, a full refund will be sent to you.</p><p class="hint" style="margin:0">If this is a mistake, message us on {% for n, k in [('TikTok','tiktok'),('Instagram','instagram'),('Facebook','facebook')] if shop.contact[k] %}<a href="{{ shop.contact[k] }}" target="_blank" rel="noopener noreferrer" style="font-weight:700">{{ n }}</a>{{ ' · ' if not loop.last }}{% endfor %} and we'll sort it out.</p></div>
 {% else %}<div class="panel"><h2>{{ {'paid':'Payment received. Thank you!','preparing':"We're preparing your order",'shipped':'Your order is on its way','ready_pickup':'Ready for pickup','completed':'All done. Thank you!'}[st] }}</h2>
  <p class="hint">{% if st=='ready_pickup' %}{{ shop.delivery.pickup_note }}{% elif st=='shipped' %}Track it with the details below.{% else %}We'll email you at {{ o.buyer.email }} when it moves along.{% endif %}</p>
  {% if o.tracking.courier or o.tracking.number %}<div class="kv"><div><span>Courier</span><b>{{ o.tracking.courier or '-' }}</b></div><div><span>Tracking number</span><b>{{ o.tracking.number or '-' }}</b></div></div>
   {% if o.tracking.number %}<p style="margin:14px 0 0"><button type="button" class="btn ghost sm" data-copy="{{ o.tracking.number }}">Copy tracking number</button></p>{% endif %}{% endif %}</div>{% endif %}

 <div class="panel"><h2>What's happened</h2><p class="hint">Updates on this order.</p>
  <ul class="hist">{% for h in o.history|reverse if h.status != 'email' %}<li><i></i><div><b>{{ status_label.get(h.status, h.status) if h.by != 'buyer' or h.status != 'awaiting_payment' else 'Order placed' }}</b><small>{{ fmt_dt(h.ts) }}</small>{% if h.by!='buyer' and h.note and not h.note.startswith('Could not') %}<small style="color:var(--tx)">{{ h.note }}</small>{% endif %}</div></li>{% endfor %}</ul></div>
 </div>
 <aside class="aside stack"><div class="panel"><h2>Your order</h2><p class="hint">&nbsp;</p>
  <div class="lines">{% for i in o['items'] %}<div class="line"><div><b>{{ i.name }}</b><small>{% if i.option %}{{ i.option }} · {% endif %}{{ i.qty }} × {{ i.price|peso }}</small></div><div class="amt">{{ i.line|peso }}</div></div>{% endfor %}</div>
  <div class="sum"><div><span>Items</span><span>{{ o.subtotal|peso }}</span></div>{% if o.delivery.method=='delivery' %}<div><span>Delivery</span><span>{{ o.fee|peso if o.fee else 'Free' }}</span></div>{% endif %}<div class="t"><span>Total</span><span>{{ o.total|peso }}</span></div></div>
  <div class="kv" style="margin-top:16px"><div><span>{{ 'Delivery to' if o.delivery.method=='delivery' else 'Pickup' }}</span><b>{{ o.delivery.address if o.delivery.method=='delivery' else 'We\'ll message you' }}</b></div></div></div>
  <div class="panel"><h2>Keep this page</h2><p class="hint">This private link is how you check your order. Don't share it with anyone.</p><button type="button" class="btn ghost sm" data-copy="url">Copy link</button></div>
  <div class="panel"><h2>Need help?</h2><p class="hint" style="margin:0">Please message us on {% for n, k in [('TikTok','tiktok'),('Instagram','instagram'),('Facebook','facebook')] if shop.contact[k] %}<a href="{{ shop.contact[k] }}" target="_blank" rel="noopener noreferrer" style="font-weight:700">{{ n }}</a>{{ ' · ' if not loop.last }}{% endfor %}. Replies to order emails aren't read. Or <a href="/shop/report?order={{ o.id }}" style="font-weight:700">report a problem</a> and we'll look into it.</p></div>
 </aside></div></div>
{% endblock %}"""

REPORT = r"""{% extends "shop_base.html" %}{% set page = "report" %}{% block title %}Report a problem · {{ shop.name }}{% endblock %}
{% block meta %}<meta name="robots" content="noindex">{% endblock %}
{% block body %}
<div class="wrap" style="max-width:680px"><div class="ohead"><h1>Report a problem</h1><p>Tell us what went wrong and we'll look into it. You can also message us on {% for n, k in [('TikTok','tiktok'),('Instagram','instagram'),('Facebook','facebook')] if shop.contact[k] %}<a href="{{ shop.contact[k] }}" target="_blank" rel="noopener noreferrer" style="font-weight:700">{{ n }}</a>{{ ', ' if not loop.last }}{% endfor %}.</p></div>
{% if sent %}<div class="panel" style="margin-bottom:60px"><div class="okbox" role="status" style="margin:0 0 14px">Thank you! Your report was sent to the band.</div><p class="hint" style="margin:0">If you added your email we may write to you there. Otherwise, check your order page for updates.</p><a class="btn" href="/shop" style="margin-top:16px">Back to the shop</a></div>
{% else %}
<form method="post" action="/shop/report" class="panel stack" style="margin-bottom:60px">
 {% if error %}<div class="err" role="alert">{{ error }}</div>{% endif %}
 <input type="hidden" name="ft" value="{{ ft }}">
 <div class="hp" aria-hidden="true"><label>Leave this empty<input type="text" name="website" tabindex="-1" autocomplete="off"></label></div>
 <div class="field"><label for="is">What happened?</label><textarea id="is" name="issue" required minlength="5" maxlength="1000" placeholder="Tell us the problem in a few words." style="min-height:130px">{{ f.get('issue','') }}</textarea></div>
 <div class="split"><div class="field"><label for="em">Your email (optional)</label><input id="em" name="email" type="email" maxlength="120" autocomplete="email" value="{{ f.get('email','') }}"><small>Add it if you'd like us to write back.</small></div>
 <div class="field"><label for="on">Order number (optional)</label><input id="on" name="order" type="text" maxlength="14" autocomplete="off" placeholder="TDS-1001" value="{{ f.get('order','') }}"></div></div>
 <button class="btn block" type="submit">Send report</button>
 <p style="color:var(--dim);font-size:13.5px;margin:0">Never type passwords or card numbers here. We'll never ask for them.</p>
</form>{% endif %}</div>
{% endblock %}"""

TEMPLATES = {"shop_base.html": BASE, "shop_home.html": HOME, "shop_checkout.html": CHECKOUT, "shop_order.html": ORDER, "shop_report.html": REPORT}
V = hashlib.md5((CSS + JS + BASE + HOME + CHECKOUT + ORDER + REPORT).encode("utf-8")).hexdigest()[:8]


ADMIN = r"""{% extends "base.html" %}
{% from "macros.html" import csrf_field, icon, channel_select, image_field with context %}
{% set page_title = "Shop" %}
{% block sub %}Orders from your online merch shop, who sold them, and what to do next.{% endblock %}
{% block head %}<style>
.stab{display:flex;gap:4px;border-bottom:1px solid var(--lineStrong);margin-bottom:26px;overflow-x:auto}
.stab a{padding:11px 18px;border-radius:12px 12px 0 0;font-weight:700;color:var(--dim);text-decoration:none;white-space:nowrap;margin-bottom:-1px;border:1px solid transparent;border-bottom:0}
.stab a.on{background:var(--room);color:var(--ink);border-color:var(--lineStrong);border-bottom:1px solid var(--room)}
.stab a i{font-style:normal;background:var(--bad);color:#fff;border-radius:99px;padding:1px 8px;font-size:12px;margin-left:6px}
.scards{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:14px;margin-bottom:26px}
.scard{background:#fff;border:1px solid var(--line);border-radius:14px;padding:16px 18px}.scard b{display:block;font:700 26px var(--display)}.scard span{color:var(--dim);font-size:13.5px}
.scard.hot{border-color:var(--brass);background:#FFF9EA}
.scard small{display:block;color:var(--dim);margin-top:6px}
.filters{display:flex;gap:10px;flex-wrap:wrap;align-items:end;margin-bottom:16px}.filters .field{margin:0;min-width:150px}
.orow{display:grid;grid-template-columns:90px 1.3fr 1.6fr 100px 120px 150px;gap:14px;align-items:center;padding:14px 18px;background:#fff;border:1px solid var(--line);border-radius:14px;text-decoration:none;margin-bottom:10px}
.orow:hover{border-color:var(--brass)}.orow small{display:block;color:var(--dim)}.orow b{display:block}
.orow.head{background:none;border:0;color:var(--dim);font-weight:700;font-size:13px;padding-bottom:0}
.st{display:inline-block;padding:3px 11px;border-radius:99px;font-size:12.5px;font-weight:700;background:var(--soft);border:1px solid var(--line)}
.st.s-payment_submitted{background:#FFF4DD;border-color:#F2DCA8;color:#7A5200}.st.s-awaiting_payment{background:#F1EEF5}
.st.s-paid,.st.s-preparing,.st.s-shipped,.st.s-ready_pickup,.st.s-completed{background:#E7F5EE;border-color:#BFE3D0;color:#14543A}.st.s-cancelled{background:#FDECEE;border-color:#F4C2C8;color:#8A2330}
.linkrow{display:flex;gap:8px}.linkrow input{flex:1;min-width:0;font-size:13.5px}
details.prod{background:#fff;border:1px solid var(--line);border-radius:14px;margin-bottom:12px}details.prod summary{padding:14px 18px;cursor:pointer;display:flex;gap:14px;align-items:center;font-weight:700;list-style:none}
details.prod summary::-webkit-details-marker{display:none}details.prod .body{padding:4px 22px 22px;border-top:1px solid var(--line)}
details.prod summary img{width:44px;height:44px;border-radius:8px;object-fit:cover;background:var(--soft)}details.prod summary span.sp{flex:1}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:20px;align-items:start}
.rates{display:grid;grid-template-columns:1.2fr 1fr 1fr;gap:8px 12px;align-items:center}.rates b{font-size:14px}
@media(max-width:900px){.orow{grid-template-columns:1fr 1fr}.orow.head{display:none}.cols{grid-template-columns:1fr}}
</style>{% endblock %}
{% block content %}
<div class="stab"><a class="{{ 'on' if tab=='orders' }}" href="/admin/shop">Orders{% if todo %}<i>{{ todo }}</i>{% endif %}</a><a class="{{ 'on' if tab=='sellers' }}" href="/admin/shop?tab=sellers">Sellers &amp; links</a><a class="{{ 'on' if tab=='products' }}" href="/admin/shop?tab=products">Products</a><a class="{{ 'on' if tab=='settings' }}" href="/admin/shop?tab=settings">Settings</a></div>

{% if tab == 'orders' %}
<div class="scards">
 <a class="scard {{ 'hot' if todo }}" href="/admin/shop?status=todo" style="text-decoration:none"><b>{{ todo }}</b><span>payments to check</span><small>Buyers who sent a reference number</small></a>
 <div class="scard"><b>{{ peso(revenue) }}</b><span>confirmed sales</span></div>
 <div class="scard"><b>{{ total_orders }}</b><span>orders in total</span></div>
 {% for k, r in stats.items() %}<div class="scard"><b>{{ peso(r.revenue) }}</b><span>sold by {{ r.name }}</span><small>{{ r.paid_orders }} paid of {{ r.orders }} order{{ '' if r.orders==1 else 's' }}{% if r.pending %} · {{ r.pending }} waiting{% endif %}</small></div>{% endfor %}
</div>
<form class="filters" method="get" action="/admin/shop">
 <div class="field"><label>Show</label><select name="status"><option value="">All orders</option><option value="todo" {{ 'selected' if f_status=='todo' }}>Payments to check</option>{% for k, l in statuses %}<option value="{{ k }}" {{ 'selected' if f_status==k }}>{{ l }}</option>{% endfor %}</select></div>
 <div class="field"><label>Sold by</label><select name="seller"><option value="_">Everyone</option><option value="" {{ 'selected' if f_seller=='' }}>No seller link</option>{% for x in s.sellers %}<option value="{{ x.code }}" {{ 'selected' if f_seller==x.code }}>{{ x.name }}</option>{% endfor %}</select></div>
 <div class="field"><label>Search</label><input type="text" name="q" value="{{ q }}" placeholder="Name, email, order or reference"></div>
 <button class="btn plum">Filter</button><a class="btn ghost" href="/admin/shop/export.csv">Download all as CSV</a>
</form>
{% if not orders %}<div class="empty"><b>{{ 'No orders match' if total_orders else 'No orders yet' }}</b>{{ 'Try a different filter.' if total_orders else 'Share a seller link from the Sellers tab and orders will show up here.' }}</div>
{% else %}<div class="orow head"><span>Order</span><span>Buyer</span><span>Items</span><span>Total</span><span>Sold by</span><span>Status</span></div>
{% for o in orders %}<a class="orow" href="/admin/shop/order/{{ o.id }}"><span><b>{{ o.id }}</b><small>{{ fmt_dt(o.created) }}</small></span><span><b>{{ o.buyer.name }}</b><small>{{ o.buyer.email }}</small></span>
 <span><small style="color:var(--ink)">{% for i in o['items'] %}{{ i.qty }}× {{ i.name }}{% if i.option %} ({{ i.option }}){% endif %}{{ ', ' if not loop.last }}{% endfor %}</small>{% if o.payment.ref %}<small>Ref {{ o.payment.ref }}{% if o.payment.dup %} · used on another order{% endif %}</small>{% endif %}</span>
 <span><b>{{ peso(o.total) }}</b></span><span>{{ o.seller.name or 'Direct' }}</span><span><span class="st s-{{ o.status }}">{{ status_label[o.status] }}</span></span></a>{% endfor %}{% endif %}

{% elif tab == 'sellers' %}
<div class="cols"><section class="sheet"><h2>Seller links</h2><p class="hint">Send each person their own link. Anyone who opens it and orders is credited to that seller for 30 days, even if they come back later.</p>
{% if not s.sellers %}<div class="empty"><b>No sellers yet</b>Add the two sellers on the right.</div>{% endif %}
{% for x in s.sellers %}{% set r = stats.get(x.code) %}<div class="item" style="grid-template-columns:1fr;margin-bottom:12px"><div><h3>{{ x.name }}</h3>
 <p>{{ r.paid_orders if r else 0 }} paid · {{ peso(r.revenue if r else 0) }} sold{% if r and r.pending %} · {{ r.pending }} waiting{% endif %}</p></div>
 <div class="linkrow"><input type="text" readonly value="{{ base }}/shop/s/{{ x.code }}" onfocus="this.select()"><button type="button" class="btn brass sm" onclick="navigator.clipboard.writeText(this.previousElementSibling.value);this.textContent='Copied';setTimeout(()=>this.textContent='Copy link',1400)">Copy link</button></div>
 {% if not x.email %}<p class="hint" style="color:var(--bad);margin:10px 0 0">No email yet. Add one so {{ x.name }} gets order alerts.</p>{% endif %}
 <form method="post" action="/admin/shop/sellers/save" class="split" style="margin-top:12px">{{ csrf_field() }}<input type="hidden" name="old" value="{{ x.code }}"><div class="field" style="margin:0"><input type="text" name="name" value="{{ x.name }}" maxlength="40" aria-label="Name"></div><div class="field" style="margin:0"><input type="text" name="code" value="{{ x.code }}" maxlength="24" aria-label="Link name"></div>
 <div class="field" style="margin:0;grid-column:1/-1"><input type="email" name="email" value="{{ x.email or '' }}" maxlength="120" required placeholder="Seller's email for order alerts" aria-label="Seller email"></div>
 <div class="actions" style="margin:0"><button class="btn ghost sm">Save</button></div></form>
 <form method="post" action="/admin/shop/sellers/delete" data-confirm="Remove {{ x.name }}? Their old orders keep their name, but the link stops crediting them.">{{ csrf_field() }}<input type="hidden" name="code" value="{{ x.code }}"><button class="btn danger sm" style="margin-top:8px">Remove</button></form></div>{% endfor %}</section>
<form class="sheet" method="post" action="/admin/shop/sellers/save">{{ csrf_field() }}<h2>Add a seller</h2><p class="hint">Their link becomes {{ base }}/shop/s/<b>link-name</b></p>
 <div class="field"><label>Name</label><input type="text" name="name" maxlength="40" required placeholder="e.g. Mel"></div>
 <div class="field"><label>Email address</label><input type="email" name="email" maxlength="120" required placeholder="name@example.com"><p class="hint">Required. This seller gets an email when someone orders through their link, sends a payment reference, or the order moves along. They only see the order number, items, total and the buyer's first name.</p></div>
 <div class="field"><label>Link name</label><input type="text" name="code" maxlength="24" placeholder="Leave empty to use the name"><p class="hint">Letters, numbers and dashes only. Hard-to-guess is fine.</p></div>
 <div class="actions"><button class="btn brass">Add seller</button></div></form></div>

{% elif tab == 'products' %}
<div class="actions" style="margin:0 0 18px">{% if merch_count %}<form method="post" action="/admin/shop/products/import" style="margin:0">{{ csrf_field() }}<button class="btn ghost">Copy items from the Discord merch panel</button></form>{% endif %}</div>
{% macro pform(p) %}<form method="post" action="/admin/shop/products/save">{{ csrf_field() }}<input type="hidden" name="id" value="{{ p.id if p else 'new' }}">
 <div class="split"><div class="field"><label>Name</label><input type="text" name="name" value="{{ p.name if p else '' }}" maxlength="80" required></div><div class="field"><label>Price (₱)</label><input type="number" name="price" min="1" step="1" value="{{ p.price|float|round|int if p else '' }}" required></div></div>
 <div class="field"><label>Short description (optional)</label><input type="text" name="description" maxlength="300" value="{{ p.description if p else '' }}"></div>
 <div class="split"><div class="field"><label>Options, like sizes (optional)</label><input type="text" name="options" maxlength="300" value="{{ p.options|join(', ') if p else '' }}" placeholder="S, M, L, XL"><p class="hint">Separate with commas. Buyers must pick one.</p></div>
 <div class="field"><label>Most one buyer can order</label><input type="number" name="max_qty" min="1" max="50" value="{{ p.max_qty if p else 10 }}"></div></div>
 <div class="field"><label>Weight with packaging (grams, optional)</label><input type="number" name="weight" min="0" step="10" value="{{ p.weight if p and p.weight else '' }}" placeholder="Uses the default if empty"></div>
 {{ image_field('image', 'Photo', p.image if p else '', img_map, can_upload) }}
 <label class="check" style="margin-bottom:16px"><input type="checkbox" name="available" value="1" {% if not p or p.available %}checked{% endif %}><span>Available<small>Turn off to hide it without deleting.</small></span></label>
 <div class="actions"><button class="btn brass">{{ 'Save changes' if p else 'Add product' }}</button></div></form>{% endmacro %}
{% for p in s.products %}<details class="prod"><summary>{% if p.image %}<img src="{{ img_map.get(p.image, p.image) }}" alt="">{% endif %}<span class="sp">{{ p.name }} <span class="chip {{ 'live' if p.available else 'paused' }}">{{ 'Available' if p.available else 'Hidden' }}</span></span><span>{{ peso(p.price|float|round|int) }}</span></summary>
 <div class="body"><div style="display:flex;gap:8px;margin:14px 0 4px"><form method="post" action="/admin/shop/products/move">{{ csrf_field() }}<input type="hidden" name="id" value="{{ p.id }}"><input type="hidden" name="d" value="up"><button class="btn ghost sm" {{ 'disabled' if loop.first }}>Move up</button></form>
 <form method="post" action="/admin/shop/products/move">{{ csrf_field() }}<input type="hidden" name="id" value="{{ p.id }}"><input type="hidden" name="d" value="down"><button class="btn ghost sm" {{ 'disabled' if loop.last }}>Move down</button></form>
 <form method="post" action="/admin/shop/products/delete" data-confirm="Delete {{ p.name }}? Past orders keep their details.">{{ csrf_field() }}<input type="hidden" name="id" value="{{ p.id }}"><button class="btn danger sm">Delete</button></form></div>{{ pform(p) }}</div></details>{% endfor %}
<details class="prod" {{ 'open' if not s.products }}><summary><span class="sp">+ Add a product</span></summary><div class="body"><div style="height:14px"></div>{{ pform(none) }}</div></details>

{% else %}
<form method="post" action="/admin/shop/settings" class="cols">{{ csrf_field() }}
<div style="display:grid;gap:20px">
<section class="sheet"><h2>Your shop</h2><p class="hint">The text buyers see at the top.</p>
 <label class="check" style="margin-bottom:18px"><input type="checkbox" name="open" value="1" {{ 'checked' if s.open }}><span>Shop is open<small>Turn off to stop new orders. Existing orders keep working.</small></span></label>
 <div class="field"><label>Shop name</label><input type="text" name="name" value="{{ s.name }}" maxlength="60"></div>
 <div class="field"><label>Welcome line</label><textarea name="tagline" rows="3" maxlength="200">{{ s.tagline }}</textarea></div></section>
<section class="sheet"><h2>Pickup &amp; delivery</h2><p class="hint">&nbsp;</p>
 <label class="check" style="margin-bottom:12px"><input type="checkbox" name="pickup" value="1" {{ 'checked' if s.delivery.pickup }}><span>Allow pickup</span></label>
 <div class="field"><label>What buyers see for pickup</label><input type="text" name="pickup_note" maxlength="200" value="{{ s.delivery.pickup_note }}"></div>
 <label class="check" style="margin-bottom:12px"><input type="checkbox" name="delivery" value="1" {{ 'checked' if s.delivery.delivery }}><span>Allow delivery</span></label>
 <div class="field"><label>What buyers see for delivery</label><input type="text" name="delivery_note" maxlength="200" value="{{ s.delivery.delivery_note }}"></div></section>
<section class="sheet"><h2>Shipping fees</h2><p class="hint">Buyers pick their province and the fee is worked out for them, like on Shopee or Lazada. The shop can't read live courier prices, so copy yours from your courier's rate card or from what your Shopee/Lazada/TikTok Shop shows for your parcels, and update it when they change. Orders keep the fee they were quoted.</p>
 <div class="split"><div class="field"><label>Courier name (shown to buyers)</label><input type="text" name="courier" maxlength="40" value="{{ s.shipping.courier }}"></div><div class="field"><label>Free shipping from (₱, 0 = never)</label><input type="number" name="free_over" min="0" step="1" value="{{ s.shipping.free_over|int }}"></div></div>
 <div class="field"><label>Weight of one item when not set (grams)</label><input type="number" name="default_weight" min="50" step="10" value="{{ s.shipping.default_weight|int }}"><p class="hint">A tee is about 250–350 g, a CD about 100–150 g. You can set the weight on each product too.</p></div>
 <div class="rates"><span class="lbl">Area</span><span class="lbl">Up to 1 kg (₱)</span><span class="lbl">Each extra kg (₱)</span>
 {% for z, zn in zones %}<b>{{ zn }}</b><input type="number" name="base_{{ z }}" min="0" step="1" value="{{ s.shipping.rates[z].base|int }}" aria-label="{{ zn }} up to 1 kg"><input type="number" name="extra_{{ z }}" min="0" step="1" value="{{ s.shipping.rates[z].extra|int }}" aria-label="{{ zn }} each extra kg">{% endfor %}</div></section></div>
<div style="display:grid;gap:20px">
<section class="sheet"><h2>Payment</h2><p class="hint">Buyers scan this QR in their own GCash or bank app. No card details ever touch this website.</p>
 {{ image_field('qr', 'Payment QR code', s.payment.qr, img_map, can_upload) }}
 {{ image_field('qr2', 'Backup QR code (optional)', s.payment.qr2, img_map, can_upload) }}
 <div class="split"><div class="field"><label>Main app or bank</label><input type="text" name="pay_method" maxlength="30" value="{{ s.payment.method }}"></div><div class="field"><label>Account name</label><input type="text" name="account_name" maxlength="60" value="{{ s.payment.account_name }}"></div></div>
 <div class="field"><label>Number to show (optional)</label><input type="text" name="number" maxlength="40" value="{{ s.payment.number }}"></div>
 <div class="field"><label>Extra note (optional)</label><input type="text" name="pay_note" maxlength="200" value="{{ s.payment.note }}" placeholder="e.g. Please send the exact amount."></div></section>
<section class="sheet"><h2>Alerts &amp; email</h2><p class="hint">{% if mail_ready %}Gmail is connected.{% else %}Gmail isn't connected yet, so no emails are sent. Orders still work and you can copy the order link by hand.{% endif %}</p>
 <div class="field"><label>Discord channel for new orders</label>{{ channel_select('notify_channel', channels, s.notify_channel, 'Don\'t post in Discord') }}<p class="hint">The bot posts here when someone orders or sends a reference number. Pick a private staff channel.</p></div>
 <label class="check" style="margin-bottom:16px"><input type="checkbox" name="email_on" value="1" {{ 'checked' if s.email.on }}><span>Email buyers about their order</span></label>
 <div class="field"><label>Sender name</label><input type="text" name="from_name" maxlength="40" value="{{ s.email.from_name }}"></div>
 <div class="field"><label>Discord channel for reports</label>{{ channel_select('report_channel', channels, s.report_channel, 'Don\'t post reports in Discord') }}<p class="hint">Buyers can send a report from the shop's "Report a problem" page (what happened, plus an optional email and order number). It's posted here. Pick a private staff channel.</p></div></section>
<section class="sheet"><h2>Shop rights &amp; terms</h2><p class="hint">Shown to buyers before they order and on the "Payment successful" page. One point per line.</p>
 <div class="field"><textarea name="terms" rows="8" maxlength="1500">{{ s.terms }}</textarea></div></section>
<section class="sheet"><h2>Contact links</h2><p class="hint">Shown in every email, on the order page and in the shop footer, so buyers message you there instead of replying to the email.</p>
 <div class="field"><label>TikTok</label><input type="text" name="c_tiktok" maxlength="200" value="{{ s.contact.tiktok }}" placeholder="https://tiktok.com/@..."></div>
 <div class="field"><label>Instagram</label><input type="text" name="c_instagram" maxlength="200" value="{{ s.contact.instagram }}" placeholder="https://instagram.com/..."></div>
 <div class="field"><label>Facebook</label><input type="text" name="c_facebook" maxlength="200" value="{{ s.contact.facebook }}" placeholder="https://facebook.com/..."></div></section>
<div class="actions"><button class="btn brass">Save settings</button></div></div></form>
<form method="post" action="/admin/shop/email-test" class="sheet" style="margin-top:20px;max-width:560px">{{ csrf_field() }}<h2>Send a test email</h2><p class="hint">Check that Gmail works before real orders come in.</p>
 <div class="field"><label>Send it to</label><input type="email" name="to" maxlength="120" required placeholder="your own email"></div><div class="actions"><button class="btn ghost">Send test</button></div></form>
{% endif %}
{% endblock %}"""

ADMIN_ORDER = r"""{% extends "base.html" %}
{% from "macros.html" import csrf_field with context %}
{% set page_title = "Order " ~ o.id %}
{% block sub %}Placed {{ fmt_dt(o.created) }} · sold by {{ o.seller.name or 'no seller link' }}{% endblock %}
{% block head %}<style>.cols{display:grid;grid-template-columns:1.1fr .9fr;gap:20px;align-items:start}.kv div{display:flex;justify-content:space-between;gap:16px;padding:9px 0;border-bottom:1px solid var(--line)}.kv div:last-child{border:0}.kv span{color:var(--dim)}.kv b{text-align:right;word-break:break-word}
.st{display:inline-block;padding:3px 11px;border-radius:99px;font-size:12.5px;font-weight:700;background:var(--soft);border:1px solid var(--line)}.warn{background:#FFF4DD;border:1px solid #F2DCA8;color:#7A5200;padding:12px 16px;border-radius:12px;margin-bottom:14px;font-weight:600}
.hist{display:grid;gap:10px;margin:0;padding:0;list-style:none}.hist li small{display:block;color:var(--dim)}.stack{display:grid;gap:20px}@media(max-width:900px){.cols{grid-template-columns:1fr}}</style>{% endblock %}
{% block content %}
<p style="margin:0 0 18px"><a href="/admin/shop">← All orders</a></p>
<div class="cols"><div class="stack">
{% set p = o.payment or {} %}
<section class="sheet"><h2>Payment · {{ status_label[o.status] }}</h2><p class="hint">Compare the reference number with your GCash or bank history.</p>
 {% if p.ref %}{% if p.dup %}<div class="warn">This reference number was also used on {% for d in dups %}<a href="/admin/shop/order/{{ d.id }}">{{ d.id }}</a>{{ ', ' if not loop.last }}{% endfor %}. Check it carefully.</div>{% endif %}
 {% if p.amount and p.amount != o.total %}<div class="warn">The buyer says they sent {{ peso(p.amount) }}, but the total is {{ peso(o.total) }}.</div>{% endif %}
 <div class="kv"><div><span>Paid with</span><b>{{ p.method }}</b></div><div><span>Reference number</span><b style="font-size:20px">{{ p.ref }}</b></div><div><span>Amount they say they sent</span><b>{{ peso(p.amount) }}</b></div><div><span>Order total</span><b>{{ peso(o.total) }}</b></div><div><span>Sent</span><b>{{ fmt_dt(p.submitted_at) }}</b></div></div>
 {% else %}<p style="color:var(--dim)">No reference number yet. The buyer hasn't paid or hasn't entered it.</p>{% endif %}
 {% if o.status in ['payment_submitted','awaiting_payment'] %}<div class="cols" style="margin-top:18px;grid-template-columns:1fr 1fr">
 <form method="post" action="/admin/shop/order/{{ o.id }}/do" class="field" style="margin:0">{{ csrf_field() }}<input type="hidden" name="act" value="paid"><label class="check" style="margin-bottom:10px"><input type="checkbox" name="email" value="1" checked><span>Email the buyer</span></label><button class="btn brass block" style="width:100%">Payment received</button></form>
 <form method="post" action="/admin/shop/order/{{ o.id }}/do" class="field" style="margin:0">{{ csrf_field() }}<input type="hidden" name="act" value="notfound"><input type="text" name="note" maxlength="300" placeholder="Message to the buyer (optional)" style="margin-bottom:10px"><button class="btn ghost" style="width:100%">Can't find the payment</button></form></div>{% endif %}</section>

<section class="sheet"><h2>Update this order</h2><p class="hint">{% if mail_ready %}Buyers get an email with the tracking link when you change the status.{% else %}Gmail isn't connected, so emails won't send. Copy the buyer's link below instead.{% endif %}</p>
 <form method="post" action="/admin/shop/order/{{ o.id }}/do">{{ csrf_field() }}<input type="hidden" name="act" value="status">
 <div class="field"><label>Status</label><select name="status">{% for k, l in statuses %}<option value="{{ k }}" {{ 'selected' if o.status==k }}>{{ l }}</option>{% endfor %}</select></div>
 <div class="split" style="display:grid;grid-template-columns:1fr 1fr;gap:14px"><div class="field"><label>Courier (if shipping)</label><input type="text" name="courier" maxlength="40" value="{{ o.tracking.courier }}" placeholder="e.g. J&amp;T, LBC"></div><div class="field"><label>Tracking number</label><input type="text" name="number" maxlength="60" value="{{ o.tracking.number }}"></div></div>
 <div class="field"><label>Message for the buyer (optional)</label><input type="text" name="note" maxlength="300"></div>
 <label class="check" style="margin-bottom:16px"><input type="checkbox" name="email" value="1" checked><span>Email the buyer about this change</span></label>
 <div class="actions"><button class="btn plum">Save status</button></div></form></section>

<section class="sheet"><h2>History</h2><p class="hint">&nbsp;</p><ul class="hist">{% for h in o.history|reverse %}<li><b>{{ status_label.get(h.status, 'Note' if h.status=='note' else 'Email' if h.status=='email' else h.status) }}</b> · {{ h.by }}<small>{{ fmt_dt(h.ts) }}{% if h.note %} · {{ h.note }}{% endif %}</small></li>{% endfor %}</ul></section>
</div>
<div class="stack">
<section class="sheet"><h2>Items</h2><p class="hint">&nbsp;</p><div class="kv">{% for i in o['items'] %}<div><span>{{ i.qty }} × {{ i.name }}{% if i.option %} ({{ i.option }}){% endif %}</span><b>{{ peso(i.line) }}</b></div>{% endfor %}
 {% if o.delivery.method=='delivery' %}<div><span>Delivery fee</span><b>{{ peso(o.fee) }}</b></div>{% endif %}<div><span><b>Total</b></span><b>{{ peso(o.total) }}</b></div></div></section>
<section class="sheet"><h2>Buyer</h2><p class="hint">&nbsp;</p><div class="kv"><div><span>Name</span><b>{{ o.buyer.name }}</b></div><div><span>Email</span><b>{{ o.buyer.email }}</b></div><div><span>Mobile</span><b>{{ o.buyer.phone }}</b></div>
 <div><span>{{ 'Deliver to' if o.delivery.method=='delivery' else 'Pickup' }}</span><b>{{ o.delivery.address or 'In person' }}</b></div>{% if o.delivery.note %}<div><span>Their note</span><b>{{ o.delivery.note }}</b></div>{% endif %}</div></section>
{% if o.delivery.method=='delivery' and o.status in ['awaiting_payment','payment_submitted'] %}<section class="sheet"><h2>Shipping fee</h2><p class="hint">Quoted {{ peso(o.fee) }} for {{ o.delivery.province }} ({{ (o.delivery.weight or 0) }} g). If the courier charges differently, change it before confirming payment.</p>
 <form method="post" action="/admin/shop/order/{{ o.id }}/do">{{ csrf_field() }}<input type="hidden" name="act" value="fee"><div class="field"><input type="number" name="fee" min="0" step="1" value="{{ o.fee }}"></div><div class="actions"><button class="btn ghost sm">Change fee</button></div></form></section>{% endif %}
<section class="sheet"><h2>Seller &amp; link</h2><p class="hint">Sold by <b>{{ o.seller.name or 'no seller link' }}</b>. Change it if the buyer was credited wrongly.</p>
 <form method="post" action="/admin/shop/order/{{ o.id }}/do">{{ csrf_field() }}<input type="hidden" name="act" value="seller"><div class="field"><select name="seller"><option value="">No seller</option>{% for x in sellers %}<option value="{{ x.code }}" {{ 'selected' if o.seller.code==x.code }}>{{ x.name }}</option>{% endfor %}</select></div><div class="actions"><button class="btn ghost sm">Change seller</button></div></form>
 <div class="field" style="margin-top:18px"><label>Buyer's private order link</label><input type="text" readonly value="{{ link }}" onfocus="this.select()"></div>
 <div class="actions"><button type="button" class="btn ghost sm" onclick="navigator.clipboard.writeText('{{ link }}');this.textContent='Copied'">Copy link</button>
 <form method="post" action="/admin/shop/order/{{ o.id }}/do" style="margin:0">{{ csrf_field() }}<input type="hidden" name="act" value="resend"><button class="btn ghost sm">Resend email</button></form></div></section>
<section class="sheet"><h2>Private note</h2><p class="hint">Only you and your bandmate see this.</p><form method="post" action="/admin/shop/order/{{ o.id }}/do">{{ csrf_field() }}<input type="hidden" name="act" value="note"><div class="field"><textarea name="note" rows="3" maxlength="600">{{ o.admin_note }}</textarea></div><div class="actions"><button class="btn ghost sm">Save note</button></div></form></section>
</div></div>
{% endblock %}"""

TEMPLATES.update({"shop_admin.html": ADMIN, "shop_order_admin.html": ADMIN_ORDER})
V = hashlib.md5((CSS + JS + BASE + HOME + CHECKOUT + ORDER + REPORT).encode("utf-8")).hexdigest()[:8]
