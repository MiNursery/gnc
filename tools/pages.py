#!/usr/bin/env python3
"""GNC – σελίδα ανά θέμα (gnc.gr/n/<id>/) για Google, Google News και social.

Διαβάζει το news.json και γράφει:
  n/<id>/index.html   στατική σελίδα με τίτλο, περίληψη, κοινά σημεία, οπτικές, πηγές
  n/<id>/og.png       εικόνα 1200x630 για προεπισκόπηση σε Facebook, Viber, X κ.λπ.
  n/<id>/og.jpg, photo.jpg   με εγκεκριμένη φωτογραφία: εικόνα social με φωτογραφία και καθαρή φωτογραφία 1200x675 (Google Discover)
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
    lg_t = "Ελληνικά · English · Français · Español"; lf = f("NotoSans-Bold.ttf", 24)
    d.text((W - 48 - d.textlength(lg_t, font=lf), 37), lg_t, font=lf, fill="#ffffff")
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



def get_edits():
    """Εγκεκριμένες φωτογραφίες (ίδιες με του site)."""
    import urllib.request
    try:
        h = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
        url = re.search(r"https://[a-z0-9]+\.supabase\.co", h).group(0)
        key = re.search(r"sb_publishable_[A-Za-z0-9_-]+", h).group(0)
        req = urllib.request.Request(url + "/rest/v1/edits?select=id,data", headers={"apikey": key, "Authorization": "Bearer " + key})
        with urllib.request.urlopen(req, timeout=20) as r:
            return {x["id"]: x["data"] or {} for x in json.load(r)}
    except Exception as e:
        print("edits:", e)
        return {}


def _photo(src):
    import io, urllib.request
    from PIL import Image
    try:
        if src.startswith("/") or not src.startswith("http"):
            p = os.path.join(ROOT, src.lstrip("/"))
            return Image.open(p).convert("RGB") if os.path.exists(p) else None
        req = urllib.request.Request(src, headers={"User-Agent": "GNC-pages/1.0 (https://gnc.gr; info@gnc.gr)"})
        with urllib.request.urlopen(req, timeout=25) as r:
            im = Image.open(io.BytesIO(r.read())).convert("RGB")
        return im if im.width >= 600 else None
    except Exception as e:
        print("photo:", src[:80], e)
        return None


def _cover(im, w, h):
    from PIL import Image
    s = max(w / im.width, h / im.height)
    im = im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.LANCZOS)
    l, t = (im.width - w) // 2, (im.height - h) // 2
    return im.crop((l, t, l + w, t + h))


def _credit(e):
    cr = e.get("cr") or {}
    if isinstance(cr, str):
        try:
            cr = json.loads(cr)
        except Exception:
            cr = {}
    return cr


def photo_images(n, e, d):
    """Με εγκεκριμένη φωτογραφία: photo.jpg 1200x675 (καθαρή, για Google Discover) και og.jpg 1200x630 (φωτογραφία με τίτλο, για social)."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return False
    src = (e or {}).get("img")
    if not src:
        return False
    ph = _photo(src)
    if ph is None:
        return False
    f = lambda name, size: ImageFont.truetype(FONTS + name, size)
    cr = _credit(e)
    credit = "Φωτ.: " + ", ".join(x for x in (cr.get("by"), cr.get("lic"), "Wikimedia Commons" if "wikimedia" in src else None) if x) if (cr.get("by") or cr.get("lic")) else ""
    def stamp(im):
        if not credit:
            return
        dd = ImageDraw.Draw(im); cf = f("NotoSans-Regular.ttf", 18); t = credit[:95]
        tw = dd.textlength(t, font=cf)
        dd.rectangle([im.width - tw - 20, im.height - 30, im.width, im.height], fill=(0, 0, 0))
        dd.text((im.width - tw - 10, im.height - 27), t, font=cf, fill=(225, 225, 225))
    p = _cover(ph, 1200, 675); stamp(p)
    p.save(os.path.join(d, "photo.jpg"), "JPEG", quality=84, optimize=True, progressive=True)
    W, H = 1200, 630
    im = _cover(ph, W, H)
    g = Image.new("L", (1, H))
    for y in range(H):
        g.putpixel((0, y), int(max(0, min(1, (y - H * 0.22) / (H * 0.5))) * 245))
    im.paste(Image.new("RGB", (W, H), (8, 28, 64)), (0, 0), g.resize((W, H)))
    dr = ImageDraw.Draw(im)
    dr.rectangle([0, 0, W, 8], fill="#c8102e")
    title = n["L"]["el"]["title"]
    for size in (60, 54, 48, 44, 40):
        font = f("NotoSerif-Bold.ttf", size)
        words, lines, cur = title.split(), [], ""
        for w in words:
            t = (cur + " " + w).strip()
            if dr.textlength(t, font=font) <= W - 96:
                cur = t
            else:
                lines.append(cur); cur = w
        lines.append(cur)
        if len(lines) <= 3:
            break
    lines = lines[:4]
    k = len({s["n"] for s in n.get("s", [])})
    foot = (f"Από {k} μέσα · " if k > 1 else "") + "GNC 360° · 4 γλώσσες"
    fb = f("NotoSans-Bold.ttf", 26)
    y = H - 70 - len(lines) * int(size * 1.2)
    cat_t = strip_acc(n["c"]).upper(); cf = f("NotoSans-Bold.ttf", 24); cw = dr.textlength(cat_t, font=cf)
    dr.rounded_rectangle([48, y - 56, 48 + cw + 32, y - 14], 21, fill="#c8102e")
    dr.text((64, y - 52), cat_t, font=cf, fill="#ffffff")
    for ln in lines:
        dr.text((48, y), ln, font=font, fill="#ffffff"); y += int(size * 1.2)
    dr.text((48, H - 52), foot, font=fb, fill="#dfe6f3")
    gw = dr.textlength("gnc.gr", font=fb)
    dr.text((W - 48 - gw, H - 52), "gnc.gr", font=fb, fill="#ffffff")
    if credit:
        cf2 = f("NotoSans-Regular.ttf", 16); t = credit[:95]; tw = dr.textlength(t, font=cf2)
        dr.rectangle([W - tw - 18, 8, W, 32], fill=(0, 0, 0)); dr.text((W - tw - 9, 10), t, font=cf2, fill=(225, 225, 225))
    im.save(os.path.join(d, "og.jpg"), "JPEG", quality=84, optimize=True, progressive=True)
    return True


CSS = """.vid img{max-width:100%;height:auto;border-radius:8px}.vid a{font-weight:700}
:root{--navy:#0b2a5b;--red:#c8102e;--ink:#14171c;--mute:#5c6470;--line:#e2e5ea;--card:#f3f5f8}
*{box-sizing:border-box}body{margin:0;font:17px/1.6 Inter,system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:var(--ink);background:#fff}
header{background:var(--navy);padding:12px 18px;border-bottom:4px solid var(--red)}header a{color:#fff;text-decoration:none;font:800 26px/1 'Archivo Black',Inter,sans-serif;letter-spacing:.5px}header span{color:#c9d3e6;font-size:14px;margin-left:10px}
main{max-width:760px;margin:0 auto;padding:22px 18px 40px}.c{color:var(--red);font-weight:700;text-transform:uppercase;font-size:13px;letter-spacing:.06em}
h1{font:800 clamp(26px,5vw,38px)/1.2 'Noto Serif',Georgia,serif;margin:8px 0 10px}.m{color:var(--mute);font-size:14px;margin:0 0 18px}
h2{font:700 19px/1.3 'Noto Serif',Georgia,serif;margin:26px 0 8px}.v{background:var(--card);border-radius:10px;padding:12px 14px;margin:10px 0}.v b{display:block}.v small{color:var(--mute)}
.src a{display:inline-block;margin:4px 6px 4px 0;padding:6px 10px;border:1px solid var(--line);border-radius:999px;color:var(--navy);text-decoration:none;font-size:14px}
.cta{display:block;text-align:center;background:var(--navy);color:#fff;text-decoration:none;font-weight:700;padding:14px;border-radius:12px;margin:28px 0}
.vb{display:block;text-align:center;background:#7360f2;color:#fff;text-decoration:none;font-weight:600;padding:12px;border-radius:12px;margin:-14px 0 28px}.lb{font-size:14px;margin:0 0 14px;color:var(--mute)}.lb a{color:var(--navy)}.more a{color:var(--navy);text-decoration:none;font-weight:600}.more li{margin:8px 0}.ai{color:var(--mute);font-size:13px}footer{text-align:center;color:var(--mute);font-size:13px;padding:20px;border-top:1px solid var(--line)}"""

HIT = """<script>(()=>{if(navigator.webdriver||/bot|crawl|spider|headless|preview/i.test(navigator.userAgent)||!/(^|\\.)gnc\\.gr$/.test(location.hostname))return;
const K="sb_publishable_2aU4yCX82vlRNahGQPIs8Q_l7cabSTl",U="https://cplqjrkonrtxvqvcpkpn.supabase.co/rest/v1/rpc/hit";
const h=(k,key)=>fetch(U,{method:"POST",keepalive:true,headers:{apikey:K,"Content-Type":"application/json"},body:JSON.stringify({p_kind:k,p_key:String(key||"").slice(0,80)})}).catch(()=>{});
h("visit");h("story",%s);
try{const r=new URL(document.referrer).hostname.replace(/^www\\./,"");if(r&&r!=="gnc.gr")h("ref",r)}catch(e){}
document.addEventListener("click",e=>{const a=e.target.closest(".src a");if(a)try{h("source",new URL(a.href).hostname.replace(/^www\\./,""))}catch(x){}},true);
let c=null;try{c=JSON.parse(localStorage.getItem("gnc-consent")||"null")}catch(e){}
if(c&&c.stats){const s=document.createElement("script");s.async=true;s.src="https://www.googletagmanager.com/gtm.js?id=GTM-T8CW6XFG";document.head.appendChild(s);window.dataLayer=window.dataLayer||[];window.dataLayer.push({"gtm.start":Date.now(),event:"gtm.js"})}})()</script>"""


VIBER = "https://invite.viber.com/?g2=AQA3CkNU5Gm2kVeoeTsXH0pQ%2FaS5R74oIdm9UOtW9%2BGQksO%2BhjMj7vKkKrIIRchj"
LANGS = ["el", "en", "fr", "es"]
LOC = {"el": "el_GR", "en": "en_US", "fr": "fr_FR", "es": "es_ES"}
CATS = {
 "en": {"Ελλάδα": "Greece", "Πολιτική": "Politics", "Οικονομία": "Economy", "Κόσμος": "World", "Αθλητικά": "Sports", "Πολιτισμός": "Culture", "Υγεία": "Health", "Τεχνολογία & Επιστήμη": "Tech & Science", "Καιρός": "Weather", "Lifestyle": "Lifestyle"},
 "fr": {"Ελλάδα": "Grèce", "Πολιτική": "Politique", "Οικονομία": "Économie", "Κόσμος": "Monde", "Αθλητικά": "Sport", "Πολιτισμός": "Culture", "Υγεία": "Santé", "Τεχνολογία & Επιστήμη": "Tech & Sciences", "Καιρός": "Météo", "Lifestyle": "Lifestyle"},
 "es": {"Ελλάδα": "Grecia", "Πολιτική": "Política", "Οικονομία": "Economía", "Κόσμος": "Mundo", "Αθλητικά": "Deportes", "Πολιτισμός": "Cultura", "Υγεία": "Salud", "Τεχνολογία & Επιστήμη": "Tecnología y Ciencia", "Καιρός": "Tiempo", "Lifestyle": "Lifestyle"},
}
UI = {
 "el": dict(slogan="Μία είδηση. Όλες οι οπτικές.", upd="Ενημέρωση", srcs="από {k} μέσα", facts="Τι συμφωνούν όλες οι πηγές", views="Οι διαφορετικές οπτικές", read="Διαβάστε το στα μέσα",
            cta="Δείτε το στο GNC με όλες τις οπτικές →", vb="💬 Ακολουθήστε το GNC στο Viber — τα κύρια θέματα στο κινητό σας", more="Περισσότερες ειδήσεις",
            note="Η περίληψη είναι του GNC και βασίζεται στα δημοσιεύματα των μέσων που αναφέρονται. Για το πλήρες κείμενο, ανοίξτε το άρθρο στο μέσο της επιλογής σας.",
            home_t="GNC – Ελληνικές ειδήσεις από όλα τα μέσα", home_h="Οι ειδήσεις της Ελλάδας από όλα τα μέσα", home_d="Οι σημαντικότερες ειδήσεις της Ελλάδας από όλα τα ελληνικά μέσα, με όσα συμφωνούν όλες οι πηγές και τις διαφορετικές οπτικές. Ενημέρωση κάθε 2 ώρες."),
 "en": dict(slogan="One story. Every angle.", upd="Updated", srcs="from {k} outlets", facts="What all sources agree on", views="The different perspectives", read="Read it in the original outlets",
            cta="See it on GNC with every angle →", vb="💬 Follow GNC on Viber — the top stories on your phone", more="More news from Greece",
            note="This summary is written by GNC, based on the reports of the outlets listed. For the full text, open the article in the outlet of your choice (most are in Greek).",
            home_t="Greece news in English – all Greek media in one place | GNC", home_h="News from Greece, in English", home_d="The top news stories from Greece, gathered from every Greek news outlet and summarised in English: what all sources agree on and how each side sees it. Updated every 2 hours."),
 "fr": dict(slogan="Une info. Tous les angles.", upd="Mis à jour", srcs="selon {k} médias", facts="Ce sur quoi toutes les sources s'accordent", views="Les différents points de vue", read="Lire dans les médias d'origine",
            cta="Voir sur GNC avec tous les points de vue →", vb="💬 Suivez GNC sur Viber — l'essentiel de l'actualité sur votre téléphone", more="Plus d'actualités de Grèce",
            note="Ce résumé est rédigé par GNC à partir des articles des médias cités. Pour le texte complet, ouvrez l'article dans le média de votre choix (la plupart en grec).",
            home_t="Actualités de Grèce en français – tous les médias grecs | GNC", home_h="L'actualité de la Grèce, en français", home_d="Les principales informations de Grèce, rassemblées à partir de tous les médias grecs et résumées en français : ce sur quoi toutes les sources s'accordent et les différents points de vue. Mise à jour toutes les 2 heures."),
 "es": dict(slogan="Una noticia. Todos los ángulos.", upd="Actualizado", srcs="según {k} medios", facts="En qué coinciden todas las fuentes", views="Los distintos puntos de vista", read="Léalo en los medios originales",
            cta="Véalo en GNC con todos los puntos de vista →", vb="💬 Siga a GNC en Viber — las principales noticias en su móvil", more="Más noticias de Grecia",
            note="Este resumen lo redacta GNC a partir de las informaciones de los medios citados. Para el texto completo, abra el artículo en el medio que prefiera (la mayoría en griego).",
            home_t="Noticias de Grecia en español – todos los medios griegos | GNC", home_h="Las noticias de Grecia, en español", home_d="Las principales noticias de Grecia, reunidas de todos los medios griegos y resumidas en español: en qué coinciden todas las fuentes y los distintos puntos de vista. Actualización cada 2 horas."),
}


def pre(lang):
    return "" if lang == "el" else lang + "/"


def cat(c, lang):
    return CATS.get(lang, {}).get(c, c)


def has(n, lang):
    return bool(n.get("L", {}).get(lang, {}).get("title"))


def head(lang, title, desc, url, alts, extra=""):
    alt = "".join(f'<link rel="alternate" hreflang="{l}" href="{u}">' for l, u in alts)
    if alts:
        alt += f'<link rel="alternate" hreflang="x-default" href="{dict(alts).get("el", url)}">'
    return f"""<!DOCTYPE html>
<html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><meta name="description" content="{E(desc)}">
<link rel="canonical" href="{url}">{alt}<meta name="robots" content="max-image-preview:large">
<meta property="og:site_name" content="GNC – Greek News Center"><meta property="og:locale" content="{LOC[lang]}">
<meta property="og:description" content="{E(desc)}"><meta property="og:url" content="{url}">{extra}
<meta name="twitter:card" content="summary_large_image"><meta name="theme-color" content="#0b2a5b">
<link rel="icon" href="/favicon.ico"><link rel="apple-touch-icon" href="/apple-touch-icon.png"><link rel="manifest" href="/manifest.webmanifest">
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Archivo+Black&family=Noto+Serif:wght@700;800&family=Inter:wght@400;600;700&display=swap" rel="stylesheet">"""


def langbar(lang, alts):
    names = {"el": "Ελληνικά", "en": "English", "fr": "Français", "es": "Español"}
    return '<nav class="lb">' + " · ".join(
        (f"<b>{names[l]}</b>" if l == lang else f'<a href="{u}" hreflang="{l}">{names[l]}</a>') for l, u in alts) + "</nav>"


def page(n, upd, more, lang="el"):
    U = UI[lang]
    L = n["L"][lang]
    url = f"{SITE}{pre(lang)}n/{n['id']}/"
    dd = os.path.join(ROOT, "n", n["id"])
    has_ph = os.path.exists(os.path.join(dd, "og.jpg")) and os.path.exists(os.path.join(dd, "photo.jpg"))
    img = f"{SITE}n/{n['id']}/og.jpg" if has_ph else f"{SITE}n/{n['id']}/og.png"
    ld_img = [f"{SITE}n/{n['id']}/photo.jpg", img] if has_ph else [img]
    pub = when(n["t"], upd)
    mod = when(n["t"], upd)
    srcs, seen = [], set()
    for s in n.get("s", []):
        if s["n"] not in seen and s.get("u", "").startswith("http"):
            seen.add(s["n"]); srcs.append(s)
    srcs.sort(key=lambda s: strip_acc(s["n"]).lower())
    tags = L.get("tg") if len(L.get("tg") or []) == len(n.get("tags", [])) else n.get("tags", [])
    ld = {"@context": "https://schema.org", "@type": "NewsArticle", "headline": L["title"][:110],
          "description": L.get("sum", ""), "datePublished": pub.isoformat(), "dateModified": mod.isoformat(),
          "inLanguage": lang, "articleSection": cat(n["c"], lang), "keywords": ", ".join(tags or []),
          "image": ld_img, "mainEntityOfPage": url,
          "author": {"@type": "Organization", "name": "GNC – Greek News Center", "url": SITE},
          "publisher": {"@type": "Organization", "name": "GNC – Greek News Center",
                        "logo": {"@type": "ImageObject", "url": SITE + "icon-512.png"}},
          "isBasedOn": [s["u"] for s in srcs][:20]}
    facts = L.get("facts") or []
    views = L.get("views") or []
    desc = L.get("sum", "")
    alts = [(l, f"{SITE}{pre(l)}n/{n['id']}/") for l in LANGS if has(n, l)]
    body = [langbar(lang, alts) if len(alts) > 1 else "",
            f'<p class="c">{E(cat(n["c"], lang))}</p><h1>{E(L["title"])}</h1>',
            f'<p class="m">{U["upd"]} {E(n["t"])}' + (f' · {U["srcs"].format(k=len(srcs))}' if len(srcs) > 1 else '') + '</p>',
            f'<p>{E(desc)}</p>']
    v = n.get("vid") or {}
    if not n.get("sens") and re.fullmatch(r"[\w-]{11}", v.get("yt") or ""):
        vl = {"el": "Βίντεο", "en": "Video", "fr": "Vidéo", "es": "Vídeo"}[lang]
        body.append(f'<p class="vid"><a href="https://www.youtube.com/watch?v={v["yt"]}" target="_blank" rel="noopener">'
                    f'<img src="https://i.ytimg.com/vi/{v["yt"]}/hqdefault.jpg" alt="" loading="lazy" width="480" height="360"><br>▶ {vl}: {E(v.get("by") or "YouTube")}</a></p>')
    if facts:
        body.append(f'<h2>{U["facts"]}</h2><ul>' + "".join(f"<li>{E(x)}</li>" for x in facts) + '</ul>')
    if views:
        body.append(f'<h2>{U["views"]}</h2>' + "".join(
            f'<div class="v"><b>{E(w.get("who"))}</b>{E(w.get("sum"))}<br><small>{E(" · ".join(sorted(w.get("src") or [])))}</small></div>' for w in views))
    if srcs:
        body.append(f'<h2>{U["read"]}</h2><div class="src">' + "".join(
            f'<a href="{E(s["u"])}" target="_blank" rel="noopener">{E(s["n"])}</a>' for s in srcs) + '</div>')
    q = "" if lang == "el" else f"?l={lang}"
    body.append(f'<a class="cta" href="/{q}#s-{E(n["id"])}">{U["cta"]}</a>')
    body.append(f'<a class="vb" href="{VIBER}" target="_blank" rel="noopener">{U["vb"]}</a>')
    more = [m for m in more if has(m, lang)]
    if more:
        body.append(f'<h2>{U["more"]}</h2><ul class="more">' + "".join(
            f'<li><a href="/{pre(lang)}n/{E(m["id"])}/">{E(m["L"][lang]["title"])}</a></li>' for m in more) + '</ul>')
    body.append(f'<p class="ai">{U["note"]}</p>')
    extra = (f'<meta property="og:type" content="article"><meta property="og:title" content="{E(L["title"])}">'
             f'<meta property="og:image" content="{img}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">'
             f'<meta property="article:published_time" content="{pub.isoformat()}"><meta property="article:modified_time" content="{mod.isoformat()}">'
             f'<meta property="article:section" content="{E(cat(n["c"], lang))}">')
    home = "/" if lang == "el" else f"/{lang}/"
    return (head(lang, E(L["title"]) + " – GNC", desc, url, alts, extra)
            + f'\n<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False).replace("</", "<\\/")}</script>'
            + f'\n<style>{CSS}</style></head><body>\n<header><a href="{home}">GNC</a><span>{U["slogan"]}</span></header>\n'
            + f'<main>{"".join(body)}</main>\n<footer>© GNC – Greek News Center · <a href="{home}">gnc.gr</a></footer>\n'
            + (HIT % json.dumps(n["id"])) + "\n</body></html>\n")


def home_page(lang, items, upd):
    U = UI[lang]
    url = f"{SITE}{lang}/"
    alts = [(l, f"{SITE}{pre(l)}") for l in LANGS]
    rows = []
    for n in items:
        L = n["L"][lang]
        rows.append(f'<article class="hi"><p class="c">{E(cat(n["c"], lang))} · {E(n["t"])}</p>'
                    f'<h2><a href="/{lang}/n/{E(n["id"])}/">{E(L["title"])}</a></h2><p>{E(L.get("sum", ""))}</p></article>')
    ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": U["home_h"], "inLanguage": lang, "url": url,
          "publisher": {"@type": "Organization", "name": "GNC – Greek News Center", "url": SITE}}
    extra = (f'<meta property="og:type" content="website"><meta property="og:title" content="{E(U["home_h"])} – GNC">'
             f'<meta property="og:image" content="{SITE}share.png">')
    return (head(lang, E(U["home_t"]), U["home_d"], url, alts, extra)
            + f'\n<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>'
            + f'\n<style>{CSS}.hi{{border-bottom:1px solid var(--line);padding:14px 0}}.hi h2{{margin:4px 0 6px;font-size:20px}}.hi h2 a{{color:var(--ink);text-decoration:none}}.hi p{{margin:0}}</style></head><body>\n'
            + f'<header><a href="/{lang}/">GNC</a><span>{U["slogan"]}</span></header>\n<main>{langbar(lang, alts)}<h1>{U["home_h"]}</h1><p>{U["home_d"]}</p>'
            + f'<a class="vb" style="margin:14px 0" href="{VIBER}" target="_blank" rel="noopener">{U["vb"]}</a>{"".join(rows)}'
            + f'<a class="cta" href="/?l={lang}">{U["cta"]}</a></main>\n<footer>© GNC – Greek News Center · <a href="/?l={lang}">gnc.gr</a></footer>\n'
            + (HIT % json.dumps("home-" + lang)) + "\n</body></html>\n")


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
    EDITS = get_edits()
    for n in items:
        more = [m for m in top if m["id"] != n["id"] and m["c"] != "Καιρός"][:10]
        d = os.path.join(ROOT, "n", n["id"]); os.makedirs(d, exist_ok=True)
        a = arch.get(n["id"], {})
        e = EDITS.get(n["id"]) or {}
        key = n["L"]["el"]["title"] + "|" + str(len(n.get("s", []))) + "|" + str(e.get("img") or "")
        if a.get("k") != key or not os.path.exists(os.path.join(d, "og.png")):
            og_image(n, os.path.join(d, "og.png"))
            for fn in ("og.jpg", "photo.jpg"):
                if os.path.exists(os.path.join(d, fn)):
                    os.remove(os.path.join(d, fn))
            if e.get("img"):
                photo_images(n, e, d)
        html_s = page(n, upd, more)
        p = os.path.join(d, "index.html")
        old = open(p, encoding="utf-8").read() if os.path.exists(p) else None
        if old != html_s:
            open(p, "w", encoding="utf-8").write(html_s); made += 1
            changed.append(f"{SITE}n/{n['id']}/")
        langs = ["el"]
        for lg in ("en", "fr", "es"):
            if not has(n, lg):
                continue
            langs.append(lg)
            dl = os.path.join(ROOT, lg, "n", n["id"]); os.makedirs(dl, exist_ok=True)
            hs = page(n, upd, more, lg)
            pl = os.path.join(dl, "index.html")
            if (open(pl, encoding="utf-8").read() if os.path.exists(pl) else None) != hs:
                open(pl, "w", encoding="utf-8").write(hs)
                changed.append(f"{SITE}{lg}/n/{n['id']}/")
        mod = when(n["t"], upd)
        arch[n["id"]] = {"k": key, "title": n["L"]["el"]["title"], "c": n["c"], "langs": langs, "tags": n.get("tags", []),
                         "titles": {lg: n["L"][lg]["title"] for lg in langs},
                         "pub": a.get("pub") or mod.isoformat(), "mod": mod.isoformat()}
    # οι εικόνες προεπισκόπησης κρατιούνται 14 ημέρες (οι σελίδες μένουν)
    old = upd - dt.timedelta(days=14)
    for i, a in arch.items():
        og = os.path.join(ROOT, "n", i, "og.png")
        if dt.datetime.fromisoformat(a["mod"]) < old:
            for fn in ("og.jpg", "photo.jpg"):
                fp = os.path.join(ROOT, "n", i, fn)
                if os.path.exists(fp):
                    os.remove(fp)
        if dt.datetime.fromisoformat(a["mod"]) < old and os.path.exists(og):
            os.remove(og)
            for lg in LANGS:
                hp = os.path.join(ROOT, pre(lg), "n", i, "index.html")
                if os.path.exists(hp):
                    t = open(hp, encoding="utf-8").read().replace(f"{SITE}n/{i}/og.png", SITE + "share.png").replace(f"{SITE}n/{i}/og.jpg", SITE + "share.png").replace(f'"{SITE}n/{i}/photo.jpg", ', "")
                    open(hp, "w", encoding="utf-8").write(t)
    for lg in ("en", "fr", "es"):
        hl = [n for n in sorted(items, key=lambda n: (n["c"] == "Καιρός", -n.get("h", 0))) if has(n, lg)]
        os.makedirs(os.path.join(ROOT, lg), exist_ok=True)
        hs = home_page(lg, hl, upd)
        hp = os.path.join(ROOT, lg, "index.html")
        if (open(hp, encoding="utf-8").read() if os.path.exists(hp) else None) != hs:
            open(hp, "w", encoding="utf-8").write(hs); changed.append(f"{SITE}{lg}/")
    json.dump(arch, open(arch_p, "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)
    # sitemaps
    rows = sorted(arch.items(), key=lambda kv: kv[1]["mod"], reverse=True)
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
          f' <url><loc>{SITE}</loc><lastmod>{upd.isoformat()}</lastmod><changefreq>hourly</changefreq></url>']
    sm += [f' <url><loc>{SITE}{lg}/</loc><lastmod>{upd.isoformat()}</lastmod><changefreq>hourly</changefreq></url>' for lg in ("en", "fr", "es")]
    sm += [f' <url><loc>{SITE}{pre(lg)}n/{i}/</loc><lastmod>{a["mod"]}</lastmod></url>'
           for i, a in rows for lg in LANGS if os.path.exists(os.path.join(ROOT, pre(lg), "n", i, "index.html"))]
    sm.append('</urlset>')
    open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8").write("\n".join(sm) + "\n")
    cut = upd - dt.timedelta(hours=48)
    ns = ['<?xml version="1.0" encoding="UTF-8"?>',
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">']
    for i, a in rows:
        if dt.datetime.fromisoformat(a["pub"]) < cut:
            continue
        for lg in LANGS:
            if not os.path.exists(os.path.join(ROOT, pre(lg), "n", i, "index.html")):
                continue
            t = (a.get("titles") or {}).get(lg) or (a["title"] if lg == "el" else None)
            if not t:
                continue
            ns.append(f' <url><loc>{SITE}{pre(lg)}n/{i}/</loc><news:news><news:publication><news:name>GNC – Greek News Center</news:name>'
                      f'<news:language>{lg}</news:language></news:publication><news:publication_date>{a["pub"]}</news:publication_date>'
                      f'<news:title>{E(t)}</news:title></news:news></url>')
    ns.append('</urlset>')
    open(os.path.join(ROOT, "news-sitemap.xml"), "w", encoding="utf-8").write("\n".join(ns) + "\n")
    open(os.path.join(ROOT, "tools", "changed.txt"), "w").write("\n".join(changed))
    print(f"σελίδες: {len(items)} ενεργές ({made} άλλαξαν), αρχείο: {len(arch)}")


if __name__ == "__main__":
    main()
