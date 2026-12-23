#!/usr/bin/env python3
"""GNC – σελίδα ανά θέμα (gnc.gr/n/<id>/) για Google, Google News και social.

Διαβάζει το news.json και γράφει:
  n/<id>/index.html   στατική σελίδα με τίτλο, περίληψη, κοινά σημεία, οπτικές, πηγές
  n/<id>/og.png       εικόνα 1200x630 για προεπισκόπηση σε Facebook, Viber, X κ.λπ.
  sitemap.xml         όλες οι σελίδες
  news-sitemap.xml    σελίδες των τελευταίων 48 ωρών (Google News)
  tools/archive.json  αρχείο θεμάτων (οι σελίδες δεν σβήνονται όταν το θέμα φύγει από την αρχική)
"""
import datetime as dt, html, json, os, re, unicodedata
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://gnc.gr/"
TZ = ZoneInfo("Europe/Athens")
FONTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts") + "/"
E = lambda x: html.escape(str(x or ""), quote=True)
SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,80}$")


def strip_acc(t):
    return "".join(c for c in unicodedata.normalize("NFD", t) if not unicodedata.combining(c))


def when(t, updated):
    """'23/12, 06:27' -> datetime (έτος από το updated· αν βγει στο μέλλον, προηγούμενο έτος)."""
    m = re.match(r"(\d\d)/(\d\d),?\s*(\d\d):(\d\d)", t or "")
    if not m:
        return updated
    d = dt.datetime(updated.year, int(m[2]), int(m[1]), int(m[3]), int(m[4]), tzinfo=TZ)
    if d - updated > dt.timedelta(days=2):
        d = d.replace(year=d.year - 1)
    return d


def og_image(n, path):
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return False
    L = n["L"]["el"]
    W, H = 1200, 630
    im = Image.new("RGB", (W, H), "#ffffff")
    d = ImageDraw.Draw(im)
    f = lambda name, size: ImageFont.truetype(FONTS + name, size)
    d.rectangle([0, 0, W, 96], fill="#0b2a5b")
    d.text((48, 20), "GNC", font=f("NotoSans-Bold.ttf", 46), fill="#ffffff")
    d.text((180, 34), "Greek News Center", font=f("NotoSans-Regular.ttf", 26), fill="#c9d3e6")
    d.rectangle([0, 96, W, 104], fill="#c8102e")
    d.text((48, 140), strip_acc(n["c"]).upper(), font=f("NotoSans-Bold.ttf", 28), fill="#c8102e")
    title = L["title"]
    for size in (66, 60, 54, 48, 44):
        font = f("NotoSerif-Bold.ttf", size)
        words, lines, cur = title.split(), [], ""
        for w in words:
            t = (cur + " " + w).strip()
            if d.textlength(t, font=font) <= W - 96:
                cur = t
            else:
                lines.append(cur); cur = w
        lines.append(cur)
        if len(lines) * size * 1.22 <= 330:
            break
    lines = lines[:5]
    y = 190
    for ln in lines:
        d.text((48, y), ln, font=font, fill="#14171c"); y += int(size * 1.22)
    k = len({s["n"] for s in n.get("s", [])})
    foot = (f"Από {k} μέσα · " if k > 1 else "") + "Όλες οι οπτικές στο GNC 360°"
    d.line([48, 548, W - 48, 548], fill="#e2e5ea", width=2)
    d.text((48, 566), foot, font=f("NotoSans-Bold.ttf", 28), fill="#0b2a5b")
    gw = d.textlength("gnc.gr", font=f("NotoSans-Bold.ttf", 28))
    d.text((W - 48 - gw, 566), "gnc.gr", font=f("NotoSans-Bold.ttf", 28), fill="#c8102e")
    im.convert("P", palette=Image.ADAPTIVE, colors=48).save(path, "PNG")
    return True


CSS = """:root{--navy:#0b2a5b;--red:#c8102e;--ink:#14171c;--mute:#5c6470;--line:#e2e5ea;--card:#f3f5f8}
*{box-sizing:border-box}body{margin:0;font:17px/1.6 Inter,system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:var(--ink);background:#fff}
header{background:var(--navy);padding:12px 18px;border-bottom:4px solid var(--red)}header a{color:#fff;text-decoration:none;font:800 26px/1 'Archivo Black',Inter,sans-serif;letter-spacing:.5px}header span{color:#c9d3e6;font-size:14px;margin-left:10px}
main{max-width:760px;margin:0 auto;padding:22px 18px 40px}.c{color:var(--red);font-weight:700;text-transform:uppercase;font-size:13px;letter-spacing:.06em}
h1{font:800 clamp(26px,5vw,38px)/1.2 'Noto Serif',Georgia,serif;margin:8px 0 10px}.m{color:var(--mute);font-size:14px;margin:0 0 18px}
h2{font:700 19px/1.3 'Noto Serif',Georgia,serif;margin:26px 0 8px}.v{background:var(--card);border-radius:10px;padding:12px 14px;margin:10px 0}.v b{display:block}.v small{color:var(--mute)}
.src a{display:inline-block;margin:4px 6px 4px 0;padding:6px 10px;border:1px solid var(--line);border-radius:999px;color:var(--navy);text-decoration:none;font-size:14px}
.cta{display:block;text-align:center;background:var(--navy);color:#fff;text-decoration:none;font-weight:700;padding:14px;border-radius:12px;margin:28px 0}
.vb{display:block;text-align:center;background:#7360f2;color:#fff;text-decoration:none;font-weight:600;padding:12px;border-radius:12px;margin:-14px 0 28px}.more a{color:var(--navy);text-decoration:none;font-weight:600}.more li{margin:8px 0}.ai{color:var(--mute);font-size:13px}footer{text-align:center;color:var(--mute);font-size:13px;padding:20px;border-top:1px solid var(--line)}"""

HIT = """<script>(()=>{if(navigator.webdriver||/bot|crawl|spider|headless|preview/i.test(navigator.userAgent)||!/(^|\\.)gnc\\.gr$/.test(location.hostname))return;
const K="sb_publishable_2aU4yCX82vlRNahGQPIs8Q_l7cabSTl",U="https://cplqjrkonrtxvqvcpkpn.supabase.co/rest/v1/rpc/hit";
const h=(k,key)=>fetch(U,{method:"POST",keepalive:true,headers:{apikey:K,"Content-Type":"application/json"},body:JSON.stringify({p_kind:k,p_key:String(key||"").slice(0,80)})}).catch(()=>{});
h("visit");h("story",%s);
try{const r=new URL(document.referrer).hostname.replace(/^www\\./,"");if(r&&r!=="gnc.gr")h("ref",r)}catch(e){}
document.addEventListener("click",e=>{const a=e.target.closest(".src a");if(a)try{h("source",new URL(a.href).hostname.replace(/^www\\./,""))}catch(x){}},true);
let c=null;try{c=JSON.parse(localStorage.getItem("gnc-consent")||"null")}catch(e){}
if(c&&c.stats){const s=document.createElement("script");s.async=true;s.src="https://www.googletagmanager.com/gtm.js?id=GTM-T8CW6XFG";document.head.appendChild(s);window.dataLayer=window.dataLayer||[];window.dataLayer.push({"gtm.start":Date.now(),event:"gtm.js"})}})()</script>"""


def page(n, upd, more):
    L = n["L"]["el"]
    url = f"{SITE}n/{n['id']}/"
    pub = when(n.get("fs_full") or n["t"], upd)
    mod = when(n["t"], upd)
    srcs, seen = [], set()
    for s in n.get("s", []):
        if s["n"] not in seen and s.get("u", "").startswith("http"):
            seen.add(s["n"]); srcs.append(s)
    srcs.sort(key=lambda s: strip_acc(s["n"]).lower())
    ld = {"@context": "https://schema.org", "@type": "NewsArticle", "headline": L["title"][:110],
          "description": L.get("sum", ""), "datePublished": pub.isoformat(), "dateModified": mod.isoformat(),
          "inLanguage": "el", "articleSection": n["c"], "keywords": ", ".join(n.get("tags", [])),
          "image": [url + "og.png"], "mainEntityOfPage": url,
          "author": {"@type": "Organization", "name": "GNC – Greek News Center", "url": SITE},
          "publisher": {"@type": "Organization", "name": "GNC – Greek News Center",
                        "logo": {"@type": "ImageObject", "url": SITE + "icon-512.png"}},
          "isBasedOn": [s["u"] for s in srcs][:20]}
    facts = L.get("facts") or []
    views = L.get("views") or []
    desc = L.get("sum", "")
    body = [f'<p class="c">{E(n["c"])}</p><h1>{E(L["title"])}</h1>',
            f'<p class="m">Ενημέρωση {E(n["t"])}' + (f' · από {len(srcs)} μέσα' if len(srcs) > 1 else '') + '</p>',
            f'<p>{E(desc)}</p>']
    if facts:
        body.append('<h2>Τι συμφωνούν όλες οι πηγές</h2><ul>' + "".join(f"<li>{E(x)}</li>" for x in facts) + '</ul>')
    if views:
        body.append('<h2>Οι διαφορετικές οπτικές</h2>' + "".join(
            f'<div class="v"><b>{E(w.get("who"))}</b>{E(w.get("sum"))}<br><small>{E(" · ".join(sorted(w.get("src") or [])))}</small></div>' for w in views))
    if srcs:
        body.append('<h2>Διαβάστε το στα μέσα</h2><div class="src">' + "".join(
            f'<a href="{E(s["u"])}" target="_blank" rel="noopener">{E(s["n"])}</a>' for s in srcs) + '</div>')
    body.append(f'<a class="cta" href="/#s-{E(n["id"])}">Δείτε το στο GNC με όλες τις οπτικές →</a>')
    body.append('<a class="vb" href="https://invite.viber.com/?g2=AQA3CkNU5Gm2kVeoeTsXH0pQ%2FaS5R74oIdm9UOtW9%2BGQksO%2BhjMj7vKkKrIIRchj" target="_blank" rel="noopener">💬 Ακολουθήστε το GNC στο Viber — τα κύρια θέματα στο κινητό σας</a>')
    if more:
        body.append('<h2>Περισσότερες ειδήσεις</h2><ul class="more">' + "".join(
            f'<li><a href="/n/{E(m["id"])}/">{E(m["L"]["el"]["title"])}</a></li>' for m in more) + '</ul>')
    body.append('<p class="ai">Η περίληψη είναι του GNC και βασίζεται στα δημοσιεύματα των μέσων που αναφέρονται. Για το πλήρες κείμενο, ανοίξτε το άρθρο στο μέσο της επιλογής σας.</p>')
    title = E(L["title"]) + " – GNC"
    return f"""<!DOCTYPE html>
<html lang="el"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><meta name="description" content="{E(desc)}">
<link rel="canonical" href="{url}"><meta name="robots" content="max-image-preview:large">
<meta property="og:type" content="article"><meta property="og:site_name" content="GNC – Greek News Center"><meta property="og:locale" content="el_GR">
<meta property="og:title" content="{E(L['title'])}"><meta property="og:description" content="{E(desc)}"><meta property="og:url" content="{url}">
<meta property="og:image" content="{url}og.png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta property="article:published_time" content="{pub.isoformat()}"><meta property="article:modified_time" content="{mod.isoformat()}"><meta property="article:section" content="{E(n['c'])}">
<meta name="twitter:card" content="summary_large_image"><meta name="theme-color" content="#0b2a5b">
<link rel="icon" href="/favicon.ico"><link rel="apple-touch-icon" href="/apple-touch-icon.png"><link rel="manifest" href="/manifest.webmanifest">
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Archivo+Black&family=Noto+Serif:wght@700;800&family=Inter:wght@400;600;700&display=swap" rel="stylesheet">
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False).replace("</", "<\\/")}</script>
<style>{CSS}</style></head><body>
<header><a href="/">GNC</a><span>Μία είδηση. Όλες οι οπτικές.</span></header>
<main>{''.join(body)}</main>
<footer>© GNC – Greek News Center · <a href="/">gnc.gr</a></footer>
{HIT % json.dumps(n['id'])}
</body></html>
"""


def main():
    news = json.load(open(os.path.join(ROOT, "news.json"), encoding="utf-8"))
    upd = dt.datetime.fromisoformat(news["updated"]).astimezone(TZ)
    arch_p = os.path.join(ROOT, "tools", "archive.json")
    arch = json.load(open(arch_p, encoding="utf-8")) if os.path.exists(arch_p) else {}
    items = [n for n in news["items"] if SLUG.match(n.get("id", "")) and not n.get("sens")
             and n.get("L", {}).get("el", {}).get("title")]
    top = sorted(items, key=lambda n: -n.get("h", 0))
    made = 0
    changed = []
    for n in items:
        more = [m for m in top if m["id"] != n["id"] and m["c"] != "Καιρός"][:10]
        d = os.path.join(ROOT, "n", n["id"]); os.makedirs(d, exist_ok=True)
        html_s = page(n, upd, more)
        p = os.path.join(d, "index.html")
        old = open(p, encoding="utf-8").read() if os.path.exists(p) else None
        if old != html_s:
            open(p, "w", encoding="utf-8").write(html_s); made += 1
            changed.append(f"{SITE}n/{n['id']}/")
        a = arch.get(n["id"], {})
        key = n["L"]["el"]["title"] + "|" + str(len(n.get("s", [])))
        if a.get("k") != key or not os.path.exists(os.path.join(d, "og.png")):
            og_image(n, os.path.join(d, "og.png"))
        mod = when(n["t"], upd)
        arch[n["id"]] = {"k": key, "title": n["L"]["el"]["title"], "c": n["c"],
                         "pub": a.get("pub") or mod.isoformat(), "mod": mod.isoformat()}
    # οι εικόνες προεπισκόπησης κρατιούνται 14 ημέρες (οι σελίδες μένουν)
    old = upd - dt.timedelta(days=14)
    for i, a in arch.items():
        og = os.path.join(ROOT, "n", i, "og.png")
        if dt.datetime.fromisoformat(a["mod"]) < old and os.path.exists(og):
            os.remove(og)
            hp = os.path.join(ROOT, "n", i, "index.html")
            if os.path.exists(hp):
                t = open(hp, encoding="utf-8").read().replace(f"{SITE}n/{i}/og.png", SITE + "share.png")
                open(hp, "w", encoding="utf-8").write(t)
    json.dump(arch, open(arch_p, "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)
    # sitemaps
    rows = sorted(arch.items(), key=lambda kv: kv[1]["mod"], reverse=True)
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
          f' <url><loc>{SITE}</loc><lastmod>{upd.isoformat()}</lastmod><changefreq>hourly</changefreq></url>']
    sm += [f' <url><loc>{SITE}n/{i}/</loc><lastmod>{a["mod"]}</lastmod></url>'
           for i, a in rows if os.path.exists(os.path.join(ROOT, "n", i, "index.html"))]
    sm.append('</urlset>')
    open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8").write("\n".join(sm) + "\n")
    cut = upd - dt.timedelta(hours=48)
    ns = ['<?xml version="1.0" encoding="UTF-8"?>',
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">']
    for i, a in rows:
        if dt.datetime.fromisoformat(a["pub"]) >= cut and os.path.exists(os.path.join(ROOT, "n", i, "index.html")):
            ns.append(f' <url><loc>{SITE}n/{i}/</loc><news:news><news:publication><news:name>GNC – Greek News Center</news:name>'
                      f'<news:language>el</news:language></news:publication><news:publication_date>{a["pub"]}</news:publication_date>'
                      f'<news:title>{E(a["title"])}</news:title></news:news></url>')
    ns.append('</urlset>')
    open(os.path.join(ROOT, "news-sitemap.xml"), "w", encoding="utf-8").write("\n".join(ns) + "\n")
    open(os.path.join(ROOT, "tools", "changed.txt"), "w").write("\n".join(changed))
    print(f"σελίδες: {len(items)} ενεργές ({made} άλλαξαν), αρχείο: {len(arch)}")


if __name__ == "__main__":
    main()
