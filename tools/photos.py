"""Προτάσεις φωτογραφιών ελεύθερης άδειας (Wikimedia Commons, εμπορική χρήση) για κάθε θέμα.
Διαβάζει το news.json (πεδίο "q": αγγλική περιγραφή σκηνής/τόπου, ΧΩΡΙΣ ονόματα προσώπων)
και γράφει το tools/photos.json: {id: {"q":..., "c":[{u,th,by,lic,lu,src,ttl}]}}."""
import json, os, time, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NEWS = os.path.join(ROOT, "news.json")
OUT = os.path.join(ROOT, "tools", "photos.json")
API = "https://api.openverse.org/v1/images/"
MAX_NEW = 90  # νέες αναζητήσεις ανά εκτέλεση (και για τα σύντομα θέματα)

COMMONS = "https://commons.wikimedia.org/w/api.php"
import re, html as _html

def _txt(v):
    return _html.unescape(re.sub(r"<[^>]+>", "", v or "")).strip()

def search_one(q):
    """Wikimedia Commons: μόνο CC0 / Public domain / CC BY / CC BY-SA (επιτρέπουν εμπορική χρήση)."""
    params = {"action": "query", "format": "json", "generator": "search", "gsrnamespace": "6",
              "gsrsearch": q + " filetype:bitmap", "gsrlimit": "20", "prop": "imageinfo",
              "iiprop": "url|extmetadata|size", "iiurlwidth": "960"}
    req = urllib.request.Request(COMMONS + "?" + urllib.parse.urlencode(params),
                                 headers={"User-Agent": "GNC-gnc.gr/1.0 (https://gnc.gr; info@gnc.gr)"})
    for attempt in range(3):
        with urllib.request.urlopen(req, timeout=8) as r:
            data = json.load(r)
        if "error" not in data:
            break
        print("Commons error:", q, data["error"].get("code"))
        time.sleep(5 * (attempt + 1))
    pages = sorted((data.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))
    out = []
    for p in pages:
        ii = (p.get("imageinfo") or [{}])[0]
        m = ii.get("extmetadata") or {}
        lic = _txt((m.get("LicenseShortName") or {}).get("value"))
        L = lic.lower()
        if not (L.startswith("cc0") or "public domain" in L or L.startswith("pd") or re.match(r"cc[ -]by(-sa)?[ -]?\d", L)):
            continue
        if "nc" in L.split("-") or "nd" in L.split("-"):
            continue
        w, h = ii.get("width") or 0, ii.get("height") or 0
        if not w or not h or w < 640 or w / h < 1.1:
            continue
        u, th = ii.get("url") or "", ii.get("thumburl") or ""
        if not u.startswith("https://") or not th.startswith("https://"):
            continue
        out.append({"u": th, "th": th, "by": _txt((m.get("Artist") or {}).get("value"))[:80],
                    "lic": lic, "lu": (m.get("LicenseUrl") or {}).get("value") or "",
                    "src": ii.get("descriptionurl") or u, "ttl": _txt((m.get("ObjectName") or {}).get("value"))[:120]})
        if len(out) >= 6:
            break
    return out

def search(q, q2="", q3=""):
    """q = συγκεκριμένος τόπος (συχνά στα ελληνικά), q2 = ίδιος τόπος στα αγγλικά,
    q3 = γενική σκηνή που ταιριάζει (π.χ. "rain umbrella street", "radiator heating").
    Έως 3 από το q, έως 3 από το q2 και τα υπόλοιπα από το q3, σύνολο 8."""
    seen, out = set(), []
    for t, cap in ((q, 3), (q2, 3), (q3, 5)):
        if not t or len(out) >= 8:
            continue
        try:
            n = 0
            for c in search_one(t):
                if c["u"] in seen:
                    continue
                seen.add(c["u"]); out.append(c); n += 1
                if n >= cap or len(out) >= 8:
                    break
        except Exception as e:
            print("Commons:", t, e)
        time.sleep(1.0)
    return out[:8]

def main():
    news = json.load(open(NEWS, encoding="utf-8"))
    try:
        cache = json.load(open(OUT, encoding="utf-8"))
    except Exception:
        cache = {}
    try:  # καλύτερες λέξεις αναζήτησης από τον βοηθό φωτογραφιών: {id: {q, q2, q3}}
        ovr = json.load(open(os.path.join(ROOT, "tools", "phq.json"), encoding="utf-8"))
    except Exception:
        ovr = {}
    items = sorted(news.get("items", []), key=lambda i: -(i.get("h") or 0))
    keep, done = {}, 0
    t0 = time.time()
    for it in items:
        o = ovr.get(it["id"]) or {}
        q = (o.get("q") or it.get("q") or "").strip()
        q2 = (o.get("q2") or it.get("q2") or "").strip()
        q3 = (o.get("q3") or it.get("q3") or "").strip()
        key = "|".join([q, q2, q3])
        if not q or it.get("sens"):
            continue
        old = cache.get(it["id"])
        if old and old.get("q") == key and old.get("c"):
            keep[it["id"]] = old
            continue
        if done >= MAX_NEW or time.time() - t0 > 280:
            if old:
                keep[it["id"]] = old
            continue
        try:
            c = search(q, q2, q3)
            done += 1
            if not c and old and old.get("c"):
                c = old["c"]
            keep[it["id"]] = {"q": key if c else "", "c": c}
            time.sleep(0.5)
        except Exception as e:
            print("Commons:", it["id"], e)
            if old:
                keep[it["id"]] = old
    json.dump(keep, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("photos:", len(keep), "θέματα,", done, "νέες αναζητήσεις")

if __name__ == "__main__":
    main()
