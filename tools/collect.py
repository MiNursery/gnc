#!/usr/bin/env python3
"""GNC συλλέκτης: διαβάζει τις ροές RSS/Atom όλων των πηγών και γράφει headlines.json
(μόνο τίτλος, σύνδεσμος, ώρα, πηγή — κανένα κείμενο ή φωτογραφία άρθρου).
Τρέχει στο GitHub Actions κάθε 30 λεπτά. Μόνο βιβλιοθήκες της Python."""
import json, re, time, html, gzip, concurrent.futures as cf
import urllib.request, urllib.parse, email.utils, datetime as dt
import xml.etree.ElementTree as ET

SOURCES = [
 ("The Athletic","Αθλητικά – διεθνή","https://www.nytimes.com/athletic/",["https://www.nytimes.com/athletic/rss/news/"]),
 ("Business Daily","Οικονομία","https://www.businessdaily.gr",["https://www.businessdaily.gr/rss.xml"]),
 ("Dnews","Ειδησεογραφικά","https://www.dnews.gr",["https://www.dnews.gr/rss"]),
 ("Enikos","Ειδησεογραφικά","https://www.enikos.gr",["https://www.enikos.gr/feed/"]),
 ("Healthreport","Υγεία","https://www.healthreport.gr",["https://www.healthreport.gr/feed/"]),
 ("Iatropedia","Υγεία","https://www.iatropedia.gr",["https://www.iatropedia.gr/feed/"]),
 ("ieidiseis","Ειδησεογραφικά","https://www.ieidiseis.gr",["https://www.ieidiseis.gr/feed"]),
 ("Insider","Οικονομία","https://www.insider.gr",["https://www.insider.gr/rss.xml"]),
 ("Jenny.gr","Lifestyle","https://www.jenny.gr",["https://www.jenny.gr/feed/"]),
 ("Mononews","Οικονομία","https://www.mononews.gr",["https://www.mononews.gr/feed"]),
 ("Parapolitika","Ειδησεογραφικά","https://www.parapolitika.gr",["https://www.parapolitika.gr/rss/"]),
 ("Protagon","Ειδησεογραφικά","https://www.protagon.gr",["https://www.protagon.gr/feed"]),
 ("Real.gr","Ειδησεογραφικά","https://www.real.gr",["https://www.real.gr/rss/"]),
 ("Sportal","Αθλητικά","https://www.sportal.gr",["https://www.sportal.gr/feed/"]),
 ("Vradini","Ειδησεογραφικά","https://www.vradini.gr",["https://www.vradini.gr/feed/"]),
 # (όνομα όπως στο news.json, ομάδα, αρχική σελίδα, [γνωστές ροές προς δοκιμή])
 ("ΑΠΕ-ΜΠΕ","Ειδησεογραφικά","https://www.amna.gr",["https://www.amna.gr/feed"]),
 ("Αυγή","Ειδησεογραφικά","https://www.avgi.gr",["https://www.avgi.gr/rss.xml"]),
 ("CNN Greece","Ειδησεογραφικά","https://www.cnn.gr",["https://www.cnn.gr/eidhseis?format=feed&type=rss","https://www.cnn.gr/?format=feed&type=rss"]),
 ("Δημοκρατία","Ειδησεογραφικά","https://www.dimokratia.gr",["https://www.dimokratia.gr/feed/"]),
 ("Documento","Ειδησεογραφικά","https://www.documentonews.gr",["https://www.documentonews.gr/feed/"]),
 ("Ελεύθερος Τύπος","Ειδησεογραφικά","https://eleftherostypos.gr",["https://eleftherostypos.gr/feed/"]),
 ("Εφημερίδα των Συντακτών","Ειδησεογραφικά","https://www.efsyn.gr",["https://www.efsyn.gr/rss.xml"]),
 ("Η Καθημερινή","Ειδησεογραφικά","https://www.kathimerini.gr",["https://www.kathimerini.gr/feed/","https://www.kathimerini.gr/infeeds/rss/nx-rss-feed.xml"]),
 ("iefimerida","Ειδησεογραφικά","https://www.iefimerida.gr",["https://www.iefimerida.gr/rss.xml"]),
 ("in.gr","Ειδησεογραφικά","https://www.in.gr",["https://www.in.gr/feed/"]),
 ("LiFO","Ειδησεογραφικά","https://www.lifo.gr",["https://www.lifo.gr/rss.xml"]),
 ("Newsbomb","Ειδησεογραφικά","https://www.newsbomb.gr",["https://www.newsbomb.gr/feed/"]),
 ("Newsit","Ειδησεογραφικά","https://www.newsit.gr",["https://www.newsit.gr/feed/"]),
 ("Πρώτο Θέμα","Ειδησεογραφικά","https://www.protothema.gr",["https://www.protothema.gr/rss/"]),
 ("Τα Νέα","Ειδησεογραφικά","https://www.tanea.gr",["https://www.tanea.gr/feed/"]),
 ("Το Βήμα","Ειδησεογραφικά","https://www.tovima.gr",["https://www.tovima.gr/feed/"]),
 ("Φωνή της Ροδόπης","Ειδησεογραφικά","https://fonirodopis.gr",["https://fonirodopis.gr/feed/"]),  # Κομοτηνή – Ροδόπη – Θράκη
 ("Alpha","Τηλεοπτικά","https://www.alphatv.gr",["https://www.alphatv.gr/feed/"]),
 ("ANT1","Τηλεοπτικά","https://www.antenna.gr/news",["https://www.ant1news.gr/rss","https://www.ant1news.gr/feed"]),
 ("ΕΡΤnews","Τηλεοπτικά","https://www.ertnews.gr",["https://www.ertnews.gr/feed/"]),
 ("MEGA","Τηλεοπτικά","https://www.megatv.com",["https://www.megatv.com/feed/"]),
 ("OPEN","Τηλεοπτικά","https://www.tvopen.gr",["https://www.tvopen.gr/feed"]),
 ("ΣΚΑΪ","Τηλεοπτικά","https://www.skai.gr",["https://www.skai.gr/feed.xml","https://www.skai.gr/rss.xml"]),
 ("STAR","Τηλεοπτικά","https://www.star.gr",["https://www.star.gr/feed"]),
 ("Capital","Οικονομία","https://www.capital.gr",["https://www.capital.gr/rss/latest"]),
 ("Euro2day","Οικονομία","https://www.euro2day.gr",["https://www.euro2day.gr/rss.ashx"]),
 ("Money Review","Οικονομία","https://www.moneyreview.gr",["https://www.moneyreview.gr/feed/"]),
 ("Ναυτεμπορική","Οικονομία","https://www.naftemporiki.gr",["https://www.naftemporiki.gr/feed/"]),
 ("Newmoney","Οικονομία","https://www.newmoney.gr",["https://www.newmoney.gr/feed/"]),
 ("Οικονομικός Ταχυδρόμος","Οικονομία","https://www.ot.gr",["https://www.ot.gr/feed/"]),
 ("Eurohoops","Αθλητικά","https://www.eurohoops.net/el/",["https://www.eurohoops.net/el/feed/"]),
 ("Gazzetta","Αθλητικά","https://www.gazzetta.gr",["https://www.gazzetta.gr/rss.xml"]),
 ("Novasports","Αθλητικά","https://www.novasports.gr",["https://www.novasports.gr/rss/"]),
 ("Onsports","Αθλητικά","https://www.onsports.gr",["https://www.onsports.gr/feed/"]),
 ("Πανιώνια Νέα","Αθλητικά","https://www.panionianea.gr",["https://www.panionianea.gr/feed/"]),
 ("SDNA","Αθλητικά","https://www.sdna.gr",["https://www.sdna.gr/rss.xml"]),
 ("Sportday","Αθλητικά","https://www.sportday.gr",["https://www.sportday.gr/feed/"]),
 ("Sport-FM","Αθλητικά","https://www.sport-fm.gr",["https://www.sport-fm.gr/rss"]),
 ("Sportime","Αθλητικά","https://www.sportime.gr",["https://www.sportime.gr/feed/"]),
 ("BBC Sport","Αθλητικά – διεθνή","https://www.bbc.com/sport",["https://feeds.bbci.co.uk/sport/rss.xml"]),
 ("Gazzetta dello Sport","Αθλητικά – διεθνή","https://www.gazzetta.it",["https://www.gazzetta.it/rss/home.xml"]),
 ("L'Équipe","Αθλητικά – διεθνή","https://www.lequipe.fr",["https://dwh.lequipe.fr/api/edito/rss?path=/"]),
 ("Marca","Αθλητικά – διεθνή","https://www.marca.com",["https://e00-marca.uecdn.es/rss/portada.xml"]),
 ("Sky Sports","Αθλητικά – διεθνή","https://www.skysports.com",["https://www.skysports.com/rss/12040"]),
 ("Al Jazeera","Διεθνή μέσα","https://www.aljazeera.com",["https://www.aljazeera.com/xml/rss/all.xml"]),
 ("BBC","Διεθνή μέσα","https://www.bbc.com/news",["https://feeds.bbci.co.uk/news/world/rss.xml"]),
 ("Bloomberg","Διεθνή μέσα","https://www.bloomberg.com",["https://feeds.bloomberg.com/markets/news.rss"]),
 ("CNN","Διεθνή μέσα","https://edition.cnn.com",["http://rss.cnn.com/rss/edition_world.rss"]),
 ("Deutsche Welle","Διεθνή μέσα","https://www.dw.com",["https://rss.dw.com/rdf/rss-en-world"]),
 ("El País","Διεθνή μέσα","https://elpais.com",["https://feeds.elpais.com/mrss-s/pages/ep/site/elpais.com/section/internacional/portada"]),
 ("Euronews","Διεθνή μέσα","https://www.euronews.com",["https://www.euronews.com/rss?level=theme&name=news"]),
 ("Financial Times","Διεθνή μέσα","https://www.ft.com",["https://www.ft.com/world?format=rss"]),
 ("Fox News","Διεθνή μέσα","https://www.foxnews.com",["https://moxie.foxnews.com/google-publisher/world.xml"]),
 ("France 24","Διεθνή μέσα","https://www.france24.com",["https://www.france24.com/en/rss"]),
 ("Le Monde","Διεθνή μέσα","https://www.lemonde.fr",["https://www.lemonde.fr/international/rss_full.xml"]),
 ("Politico Europe","Διεθνή μέσα","https://www.politico.eu",["https://www.politico.eu/feed/"]),
 ("The Guardian","Διεθνή μέσα","https://www.theguardian.com",["https://www.theguardian.com/world/rss"]),
 ("The New York Times","Διεθνή μέσα","https://www.nytimes.com",["https://rss.nytimes.com/services/xml/rss/nyt/World.xml"]),
 ("The Telegraph","Διεθνή μέσα","https://www.telegraph.co.uk",["https://www.telegraph.co.uk/rss.xml"]),
 ("Athens Voice","Lifestyle","https://www.athensvoice.gr",["https://www.athensvoice.gr/rss.xml"]),
 ("Gossip-tv","Lifestyle","https://www.gossip-tv.gr",["https://www.gossip-tv.gr/feed"]),
 ("Ladylike","Lifestyle","https://www.ladylike.gr",["https://www.ladylike.gr/feed/"]),
 ("Madame Figaro","Lifestyle","https://www.madamefigaro.gr",["https://www.madamefigaro.gr/feed/"]),
 ("Queen","Lifestyle","https://www.queen.gr",["https://www.queen.gr/feed/"]),
 ("TLife","Lifestyle","https://www.tlife.gr",["https://www.tlife.gr/feed/"]),
 ("Meteo","Καιρός","https://www.meteo.gr",["https://www.meteo.gr/rss/news.cfm"]),
]
UA = "Mozilla/5.0 (compatible; GNC-headlines/1.0; +https://gnc.gr)"
HOURS = 30          # κρατά τίτλους των τελευταίων 30 ωρών
PER_SOURCE = 40     # το πολύ τόσοι τίτλοι ανά πηγή

def get(url, limit=3_000_000):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, text/html;q=0.8, */*;q=0.5", "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=20) as r:
        b = r.read(limit)
        if r.headers.get("Content-Encoding") == "gzip": b = gzip.decompress(b)
        return b, r.geturl()

def discover(home):
    try: b, base = get(home, 800_000)
    except Exception: return []
    s = b.decode("utf-8", "ignore"); out = []
    for m in re.finditer(r'<link[^>]+>', s, re.I):
        t = m.group(0)
        if re.search(r'type=["\']application/(rss|atom)\+xml', t, re.I):
            h = re.search(r'href=["\']([^"\']+)', t)
            if h: out.append(urllib.parse.urljoin(base, html.unescape(h.group(1))))
    u = urllib.parse.urlsplit(home); root = u.scheme + "://" + u.netloc; base = home.rstrip("/")
    pats = ("/feed/", "/rss", "/rss.xml", "/feed", "/rss/", "/feeds/", "/rss/news", "/rss/all", "/rss/latest", "/index.php?format=feed&type=rss",
            "/?format=feed&type=rss", "/feed/rss/", "/rss.ashx", "/feeds/all.rss", "/atom.xml")
    out += [base + p for p in pats] + ([root + p for p in pats] if root != base else [])
    try:
        rb, _ = get(root + "/robots.txt", 200_000)
        sm = re.findall(r"(?im)^\s*sitemap:\s*(\S+)", rb.decode("utf-8", "ignore"))
        out += [x for x in sm if "news" in x.lower()] + [x for x in sm if "news" not in x.lower()][:2]
    except Exception: pass
    out += [root + p for p in ("/news-sitemap.xml", "/sitemap_news.xml", "/sitemap-news.xml", "/news_sitemap.xml")]
    return out

def txt(e):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", "".join(e.itertext()) if e is not None else ""))).strip()

def when(s):
    s = (s or "").strip()
    if not s: return None
    try: return email.utils.parsedate_to_datetime(s).astimezone(dt.timezone.utc)
    except Exception: pass
    try:
        d = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
        return (d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)).astimezone(dt.timezone.utc)
    except Exception: return None

def parse_loose(b):
    s = b.decode("utf-8", "ignore"); items = []
    cd = lambda v: re.sub(r"<!\[CDATA\[|\]\]>", "", v or "")
    for m in re.finditer(r"<(item|entry)[\s>].*?</\1>", s, re.S | re.I):
        x = m.group(0)
        def g(tag):
            r = re.search(r"<%s[^>]*>(.*?)</%s>" % (tag, tag), x, re.S | re.I)
            return cd(r.group(1)) if r else ""
        t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", g("title")))).strip()
        l = g("link").strip()
        if not l:
            h = re.search(r"<link[^>]+href=[\"']([^\"']+)", x); l = h.group(1) if h else g("guid").strip()
        d = None
        for k in ("pubDate", "published", "updated", "dc:date"):
            v = g(k)
            if v: d = when(v); break
        if t and l.startswith("http"): items.append((t, html.unescape(l), d))
    return items

def parse_sitemap(root, b):
    strip = lambda t: t.split("}")[-1]; items = []; subs = []
    for el in root:
        tag = strip(el.tag); f = {}
        for c in el.iter(): f.setdefault(strip(c.tag), c)
        if tag == "sitemap" and "loc" in f: subs.append((f["loc"].text or "").strip())
        if tag == "url" and "loc" in f:
            t = txt(f.get("title")); d = when((f.get("publication_date").text if f.get("publication_date") is not None else "") or (f.get("lastmod").text if f.get("lastmod") is not None else ""))
            loc = (f["loc"].text or "").strip()
            if t: items.append((t, loc, d))
            elif d and urllib.parse.urlsplit(loc).path.strip("/"): items.append((None, loc, d))   # απλό sitemap: ο τίτλος θα διαβαστεί από τη σελίδα
    if not items and subs:   # ευρετήριο sitemap: διάβασε το πρώτο με «news» ή το πιο πρόσφατο
        pick = [x for x in subs if "news" in x.lower()] or subs[-1:]
        for u in pick[:2]:
            try:
                b2, _ = get(u); r2 = ET.fromstring(b2)
                if strip(r2.tag) == "urlset": items += parse_sitemap(r2, b2)
            except Exception: pass
    return items

def parse(b):
    try: root = ET.fromstring(b)
    except ET.ParseError: return parse_loose(b)
    if root.tag.split("}")[-1] in ("urlset", "sitemapindex"): return parse_sitemap(root, b)
    items = []
    strip = lambda t: t.split("}")[-1]
    for it in root.iter():
        if strip(it.tag) not in ("item", "entry"): continue
        f = {strip(c.tag): c for c in it}
        title = txt(f.get("title")); link = ""
        if "link" in f:
            l = f["link"]; link = (l.text or "").strip() or l.get("href", "")
        if not link and "guid" in f: link = (f["guid"].text or "").strip()
        d = None
        for k in ("pubDate", "published", "updated", "date", "issued"):
            if k in f: d = when(f[k].text); break
        if title and link.startswith("http"): items.append((title, link, d))
    return items

def page_title(url):
    b, _ = get(url, 600_000); h = b.decode("utf-8", "ignore")
    m = re.search(r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)', h, re.I) or re.search(r"<title[^>]*>(.*?)</title>", h, re.S | re.I)
    return re.sub(r"\s+", " ", html.unescape(m.group(1))).strip() if m else None

def fill_titles(items, limit=15):
    now = dt.datetime.now(dt.timezone.utc)
    recent = sorted([x for x in items if x[0] is None and x[2] and (now - x[2]).total_seconds() <= HOURS * 3600], key=lambda x: x[2], reverse=True)[:limit]
    out = [x for x in items if x[0]]
    for _, u, d in recent:
        try:
            t = page_title(u)
            if t: out.append((t, u, d))
        except Exception: pass
    return out

PAGE_ONLY = {"ΑΠΕ-ΜΠΕ", "ANT1", "Euro2day"}   # χωρίς ροή ή χάρτη: τίτλοι από την αρχική σελίδα (το επιτρέπει το robots.txt τους)

def from_page(home):
    b, base = get(home, 3_000_000); h = b.decode("utf-8", "ignore")
    host = urllib.parse.urlsplit(base).netloc.replace("www.", ""); seen = set(); out = []
    for m in re.finditer(r'<a\b[^>]*href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', h, re.S | re.I):
        u = urllib.parse.urljoin(base, html.unescape(m.group(1)))
        t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", m.group(2)))).strip()
        sp = urllib.parse.urlsplit(u)
        t = re.sub(r"^(Σήμερα\s+)?\d{1,2}:\d{2}\s+", "", t)
        if re.match(r"(Δείτε|Για επιλεγμένες|Περισσότερ|Διαβάστε)", t) or "videoplay" in u or "/members/" in u: continue
        if host not in sp.netloc or len(t) < 25 or len(t) > 220 or u in seen: continue
        if sp.path.count("/") < 2 and not re.search(r"\d{4,}", sp.path): continue   # μόνο σελίδες άρθρων
        seen.add(u); out.append((t, u, None))
    return out[:30]

def one(src, known):
    name, grp, home, feeds = src
    tried = [known.get(name)] if known.get(name) else []
    tried += feeds
    seen = set(); now = dt.datetime.now(dt.timezone.utc); last_err = "καμία ροή"
    for phase in (0, 1):
        cand = tried if phase == 0 else discover(home)
        for u in cand:
            if not u or u in seen: continue
            seen.add(u)
            try:
                b, _ = get(u, 12_000_000)
                items = parse(b)
                if any(x[0] is None for x in items): items = fill_titles(items)
                if not items: last_err = "κενή ροή"; continue
                out = []
                for t, l, d in items:
                    if d and (now - d).total_seconds() > HOURS * 3600: continue
                    out.append({"src": name, "grp": grp, "title": t[:220], "url": l,
                                "time": d.astimezone(dt.timezone(dt.timedelta(hours=2))).strftime("%d/%m %H:%M") if d else ""})
                if out: return name, u, out[:PER_SOURCE], "ok"
                last_err = "η ροή δεν έχει τίτλους των τελευταίων %d ωρών" % HOURS
            except Exception as e:
                last_err = type(e).__name__ + ": " + str(e)[:120]
    if name in PAGE_ONLY:
        try:
            out = [{"src": name, "grp": grp, "title": t, "url": l, "time": "", "via": "page"} for t, l, d in from_page(home)]
            if out: return name, "page", out, "ok"
        except Exception as e: last_err += " · σελίδα: " + type(e).__name__ + ": " + str(e)[:80]
    return name, None, [], last_err

def main():
    try: known = json.load(open("tools/feeds-found.json", encoding="utf-8"))
    except Exception: known = {}
    res = []
    with cf.ThreadPoolExecutor(12) as ex:
        for r in ex.map(lambda s: one(s, known), SOURCES): res.append(r)
    heads, status = [], {}
    for name, u, items, st in res:
        if u and u != "page": known[name] = u
        status[name] = {"ok": st == "ok", "n": len(items), "feed": u, "err": None if st == "ok" else st}
        heads += items
    heads.sort(key=lambda h: h["time"][3:5] + h["time"][:2] + h["time"][6:], reverse=True)
    json.dump(known, open("tools/feeds-found.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, sort_keys=True)
    json.dump({"collected": dt.datetime.now(dt.timezone(dt.timedelta(hours=2))).isoformat(timespec="minutes"),
               "sources_ok": sum(v["ok"] for v in status.values()), "sources": len(SOURCES),
               "count": len(heads), "status": status, "items": heads},
              open("headlines.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print("sources ok", sum(v["ok"] for v in status.values()), "/", len(SOURCES), "headlines", len(heads))

if __name__ == "__main__":
    main()
