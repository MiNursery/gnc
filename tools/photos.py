"""Προτάσεις φωτογραφιών ελεύθερης άδειας (Openverse, εμπορική χρήση) για κάθε θέμα.
Διαβάζει το news.json (πεδίο "q": αγγλική περιγραφή σκηνής/τόπου, ΧΩΡΙΣ ονόματα προσώπων)
και γράφει το tools/photos.json: {id: {"q":..., "c":[{u,th,by,lic,lu,src,ttl}]}}."""
import json, os, time, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NEWS = os.path.join(ROOT, "news.json")
OUT = os.path.join(ROOT, "tools", "photos.json")
API = "https://api.openverse.org/v1/images/"
MAX_NEW = 25  # νέες αναζητήσεις ανά εκτέλεση (όριο του Openverse χωρίς κλειδί)

def search(q):
    params = {"q": q, "license_type": "commercial", "mature": "false", "page_size": "8",
              "extension": "jpg,png", "aspect_ratio": "wide"}
    req = urllib.request.Request(API + "?" + urllib.parse.urlencode(params),
                                 headers={"User-Agent": "GNC-gnc.gr/1.0 (info@gnc.gr)"})
    with urllib.request.urlopen(req, timeout=20) as r:
        data = json.load(r)
    out = []
    for x in data.get("results", []):
        u = x.get("url") or ""
        if not u.startswith("https://"):
            continue
        lic = (x.get("license") or "").upper()
        lic = "CC0" if lic == "CC0" else ("Public domain" if lic == "PDM" else f"CC {lic} {x.get('license_version') or ''}".strip())
        out.append({"u": u, "th": x.get("thumbnail") or u, "by": (x.get("creator") or "").strip()[:80],
                    "lic": lic, "lu": x.get("license_url") or "", "src": x.get("foreign_landing_url") or u,
                    "ttl": (x.get("title") or "").strip()[:120]})
        if len(out) >= 4:
            break
    return out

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
        if not q or it.get("sens"):
            continue
        old = cache.get(it["id"])
        if old and old.get("q") == q:
            keep[it["id"]] = old
            continue
        if done >= MAX_NEW:
            if old:
                keep[it["id"]] = old
            continue
        try:
            c = search(q)
            done += 1
            keep[it["id"]] = {"q": q, "c": c}
            time.sleep(1.2)
        except Exception as e:
            print("Openverse:", it["id"], e)
            if old:
                keep[it["id"]] = old
    json.dump(keep, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("photos:", len(keep), "θέματα,", done, "νέες αναζητήσεις")

if __name__ == "__main__":
    main()
