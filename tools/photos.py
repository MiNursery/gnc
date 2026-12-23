"""Προτάσεις φωτογραφιών ελεύθερης άδειας (Wikimedia Commons, εμπορική χρήση) για κάθε θέμα.
Διαβάζει το news.json (πεδίο "q": αγγλική περιγραφή σκηνής/τόπου, ΧΩΡΙΣ ονόματα προσώπων)
και γράφει το tools/photos.json: {id: {"q":..., "c":[{u,th,by,lic,lu,src,ttl}]}}."""
import json, os, time, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NEWS = os.path.join(ROOT, "news.json")
OUT = os.path.join(ROOT, "tools", "photos.json")
API = "https://api.openverse.org/v1/images/"
MAX_NEW = 65  # νέες αναζητήσεις ανά εκτέλεση

COMMONS = "https://commons.wikimedia.org/w/api.php"
import re, html as _html

def _txt(v):
    return _html.unescape(re.sub(r"<[^>]+>", "", v or "")).strip()

def search_one(q):
    """Wikimedia Commons: μόνο CC0 / Public domain / CC BY / CC BY-SA (επιτρέπουν εμπορική χρήση)."""
    params = {"action": "query", "format": "json", "generator": "search", "gsrnamespace": "6",
              "gsrsearch": q + " filetype:bitmap", "gsrlimit": "12", "prop": "imageinfo",
              "iiprop": "url|extmetadata|size", "iiurlwidth": "960"}
    req = urllib.request.Request(COMMONS + "?" + urllib.parse.urlencode(params),
                                 headers={"User-Agent": "GNC-gnc.gr/1.0 (https://gnc.gr; info@gnc.gr)"})
    with urllib.request.urlopen(req, timeout=20) as r:
        data = json.load(r)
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
        if len(out) >= 4:
            break
    return out

def search(q, q2=""):
    """Πρώτα η ακριβής περιγραφή (συχνά ελληνικά για ελληνικούς τόπους), μετά η εναλλακτική q2,
    και μόνο τελευταία λύση μια συντομότερη εκδοχή (χωρίς να πέφτει κάτω από 2 λέξεις)."""
    tries = [q] + ([q2] if q2 and q2 != q else [])
    w = q.split()
    if len(w) >= 4:
        tries.append(" ".join(w[:-1]))
    seen, out = set(), []
    for t in tries:
        try:
            for c in search_one(t):
                if c["u"] not in seen:
                    seen.add(c["u"]); out.append(c)
        except Exception as e:
            print("Commons:", t, e)
        if len(out) >= 3:
            break
        time.sleep(0.3)
    return out[:4]

def main():
    news = json.load(open(NEWS, encoding="utf-8"))
    try:
        cache = json.load(open(OUT, encoding="utf-8"))
    except Exception:
        cache = {}
    items = sorted(news.get("items", []), key=lambda i: -(i.get("h") or 0))
    keep, done = {}, 0
    for it in items:
        q = (it.get("q") or "").strip()
        q2 = (it.get("q2") or "").strip()
        if not q or it.get("sens"):
            continue
        old = cache.get(it["id"])
        if old and old.get("q") == q and old.get("c"):
            keep[it["id"]] = old
            continue
        if done >= MAX_NEW:
            if old:
                keep[it["id"]] = old
            continue
        try:
            c = search(q, q2)
            done += 1
            keep[it["id"]] = {"q": q, "c": c}
            time.sleep(0.5)
        except Exception as e:
            print("Commons:", it["id"], e)
            if old:
                keep[it["id"]] = old
    json.dump(keep, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("photos:", len(keep), "θέματα,", done, "νέες αναζητήσεις")

if __name__ == "__main__":
    main()
