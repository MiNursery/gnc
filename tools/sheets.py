"""Φύλλα επισκόπησης φωτογραφιών για τον βοηθό φωτογραφιών.
Για τα κύρια θέματα με προτάσεις στο tools/photos.json φτιάχνει μία εικόνα <id>.jpg με τις
προτάσεις αριθμημένες 1..8 (ίδια σειρά με το "c" του photos.json) και γράφει index.json.
Χρήση: python tools/sheets.py <φάκελος>   (ο φάκελος είναι το περιεχόμενο του κλάδου "thumbs")."""
import hashlib, io, json, os, sys, time, urllib.request
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[1]
TOP = 110
TW, TH = 320, 210
UA = {"User-Agent": "GNC-gnc.gr/1.0 (https://gnc.gr; info@gnc.gr)"}
os.makedirs(OUT, exist_ok=True)
news = json.load(open(os.path.join(ROOT, "news.json"), encoding="utf-8"))["items"]
photos = json.load(open(os.path.join(ROOT, "tools", "photos.json"), encoding="utf-8"))
font = ImageFont.truetype(os.path.join(ROOT, "tools", "fonts", "NotoSans-Bold.ttf"), 30)

def get(u):
    for v in (u.replace("/960px-", "/500px-"), u):
        try:
            with urllib.request.urlopen(urllib.request.Request(v, headers=UA), timeout=12) as r:
                return Image.open(io.BytesIO(r.read())).convert("RGB")
        except Exception:
            time.sleep(1)
    return None

def cover(im):
    w, h = im.size; s = max(TW / w, TH / h)
    im = im.resize((max(TW, int(w * s)), max(TH, int(h * s))))
    l, t = (im.width - TW) // 2, (im.height - TH) // 2
    return im.crop((l, t, l + TW, t + TH))

ids = [i["id"] for i in sorted(news, key=lambda x: -(x.get("h") or 0))
       if not i.get("sens") and (photos.get(i["id"]) or {}).get("c")][:TOP]
idx, made, t0 = {}, 0, time.time()
for sid in ids:
    c = photos[sid]["c"][:8]
    key = hashlib.sha1("|".join(x["u"] for x in c).encode()).hexdigest()
    idx[sid] = {"key": key, "n": len(c)}
    kf, jf = os.path.join(OUT, sid + ".key"), os.path.join(OUT, sid + ".jpg")
    if os.path.exists(jf) and os.path.exists(kf) and open(kf).read() == key:
        continue
    if time.time() - t0 > 330:
        idx.pop(sid); continue
    cols = 4; rows = (len(c) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * TW + (cols + 1) * 6, rows * TH + (rows + 1) * 6), (20, 24, 32))
    d = ImageDraw.Draw(sheet)
    for k, x in enumerate(c):
        im = get(x["u"])
        X, Y = 6 + (k % cols) * (TW + 6), 6 + (k // cols) * (TH + 6)
        if im:
            sheet.paste(cover(im), (X, Y))
        else:
            d.text((X + 90, Y + 90), "δεν φόρτωσε", fill=(200, 200, 200), font=ImageFont.truetype(os.path.join(ROOT, "tools", "fonts", "NotoSans-Bold.ttf"), 20))
        d.rectangle((X, Y, X + 46, Y + 42), fill=(200, 16, 46))
        d.text((X + 14, Y + 2), str(k + 1), fill="white", font=font)
        time.sleep(0.2)
    sheet.save(jf, quality=82)
    open(kf, "w").write(key)
    made += 1
for f in os.listdir(OUT):
    b, e = os.path.splitext(f)
    if e in (".jpg", ".key") and b not in idx:
        os.remove(os.path.join(OUT, f))
json.dump(idx, open(os.path.join(OUT, "index.json"), "w"), ensure_ascii=False)
print("sheets:", len(idx), "θέματα,", made, "νέα φύλλα")
