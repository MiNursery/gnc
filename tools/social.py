"""GNC – αυτόματες αναρτήσεις Instagram (feed + story).

python tools/social.py render [id ...]   → φτιάχνει τις εικόνες στο social/ (χωρίς ανάρτηση)
python tools/social.py post              → διαλέγει το επόμενο θέμα, φτιάχνει εικόνες και, αν
                                           υπάρχει IG_TOKEN, ανεβάζει ανάρτηση και story
Οι εικόνες σερβίρονται από το https://gnc.gr/social/ ώστε να τις κατεβάσει το Instagram.
Κείμενα προς τους αναγνώστες: πάντα ευγενικός πληθυντικός.
"""
import io, json, os, re, sys, textwrap, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "social")
STATE = os.path.join(ROOT, "tools", "social.json")
F = os.path.join(ROOT, "tools", "fonts")
NAVY, RED, WHITE, MUTED = (11, 42, 91), (232, 66, 90), (255, 255, 255), (201, 211, 230)
UA = {"User-Agent": "GNC-gnc.gr/1.0 (https://gnc.gr; info@gnc.gr)"}
ATH = timezone(timedelta(hours=2))
CAT_TAG = {"Ελλάδα": "ελλάδα", "Πολιτική": "πολιτική", "Οικονομία": "οικονομία", "Κόσμος": "κόσμος",
           "Αθλητικά": "αθλητικά", "Πολιτισμός": "πολιτισμός", "Υγεία": "υγεία",
           "Τεχνολογία & Επιστήμη": "τεχνολογία", "Καιρός": "καιρός", "Lifestyle": "lifestyle"}


# Που και που η ανάρτηση βγαίνει σε άλλη γλώσσα (μία την ημέρα, εναλλάξ EN → FR → ES)
FOREIGN_SLOT = "14:20"
LANGS = ("en", "fr", "es")
CATS = {
    "en": {"Ελλάδα": "Greece", "Πολιτική": "Politics", "Οικονομία": "Economy", "Κόσμος": "World", "Αθλητικά": "Sports", "Πολιτισμός": "Culture", "Υγεία": "Health", "Τεχνολογία & Επιστήμη": "Tech & Science", "Καιρός": "Weather", "Lifestyle": "Lifestyle"},
    "fr": {"Ελλάδα": "Grèce", "Πολιτική": "Politique", "Οικονομία": "Économie", "Κόσμος": "Monde", "Αθλητικά": "Sport", "Πολιτισμός": "Culture", "Υγεία": "Santé", "Τεχνολογία & Επιστήμη": "Tech & Sciences", "Καιρός": "Météo", "Lifestyle": "Lifestyle"},
    "es": {"Ελλάδα": "Grecia", "Πολιτική": "Política", "Οικονομία": "Economía", "Κόσμος": "Mundo", "Αθλητικά": "Deportes", "Πολιτισμός": "Cultura", "Υγεία": "Salud", "Τεχνολογία & Επιστήμη": "Tecnología y Ciencia", "Καιρός": "Tiempo", "Lifestyle": "Lifestyle"},
}
SUI = {
    "el": dict(ph="Φωτ.", outlets="μέσα", langs="4 γλώσσες", cta="Διαβάστε όλο το άρθρο στο gnc.gr", slogan="Μία είδηση. Όλες οι οπτικές.",
               intro="🌍 Το θέμα στο gnc.gr σε 4 γλώσσες:", more="📲 Όλο το άρθρο και όλες οι οπτικές (GNC 360°) στο gnc.gr — ο σύνδεσμος είναι στο προφίλ μας.",
               tags=["#ειδήσεις"]),
    "en": dict(ph="Photo", outlets="outlets", langs="4 languages", cta="Read the full story on gnc.gr", slogan="One story. Every angle.",
               intro="🌍 This story on gnc.gr in 4 languages:", more="📲 The full story and every angle (GNC 360°) on gnc.gr — link in our profile.",
               tags=["#news", "#Greece", "#GreeceNews"]),
    "fr": dict(ph="Photo", outlets="médias", langs="4 langues", cta="Lisez l'article complet sur gnc.gr", slogan="Une info. Tous les angles.",
               intro="🌍 Cette info sur gnc.gr en 4 langues :", more="📲 L'article complet et tous les angles (GNC 360°) sur gnc.gr — lien dans notre profil.",
               tags=["#actualité", "#Grèce", "#infos"]),
    "es": dict(ph="Foto", outlets="medios", langs="4 idiomas", cta="Lea la noticia completa en gnc.gr", slogan="Una noticia. Todos los ángulos.",
               intro="🌍 Esta noticia en gnc.gr en 4 idiomas:", more="📲 La noticia completa y todos los ángulos (GNC 360°) en gnc.gr — enlace en nuestro perfil.",
               tags=["#noticias", "#Grecia", "#actualidad"]),
}
GR_CH = re.compile(r"[\u0370-\u03ff\u1f00-\u1fff]")


def lg_of(it):
    return it.get("_lg", "el")


def ui(it):
    return SUI[lg_of(it)]


def link_of(it):
    lg = lg_of(it)
    return f"https://gnc.gr/{'' if lg == 'el' else lg + '/'}n/{it['id']}/"


def cat_of(it):
    return CATS.get(lg_of(it), {}).get(it["c"], it["c"])


def as_lang(it, lg):
    """Αντίγραφο του θέματος όπου τα «ελληνικά» πεδία είναι στη γλώσσα lg (μόνο ό,τι έχει μεταφραστεί πλήρως).
    Επιστρέφει None αν η μετάφραση δεν είναι πλήρης/καθαρή — τότε η ανάρτηση μένει ελληνική."""
    if lg == "el":
        return it
    el, T = it["L"].get("el") or {}, it["L"].get(lg) or {}
    if not T.get("title") or not T.get("sum"):
        return None
    if GR_CH.search(T["title"] + " " + T["sum"]):
        return None
    V = {"title": T["title"], "sum": T["sum"]}
    f = T.get("facts") or []
    if len(f) == len(el.get("facts") or []) and not any(GR_CH.search(x) for x in f):
        V["facts"] = f
    x = json.loads(json.dumps(it))
    x["L"] = {**it["L"], "el": V, "_el": el}
    x["_lg"] = lg
    return x


def foreign_lang(now):
    """Ποια ξένη γλώσσα σήμερα: εναλλάξ ανά ημέρα."""
    return LANGS[now.toordinal() % 3]


def upper(t):
    """Κεφαλαία χωρίς τόνους (σωστή ελληνική γραφή)."""
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", t.upper()) if unicodedata.category(c) != "Mn")


def font(name, size):
    return ImageFont.truetype(os.path.join(F, name), size)


def wrap(draw, text, fnt, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=fnt) <= width:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def fit(draw, text, name, sizes, width, max_lines):
    for s in sizes:
        f = font(name, s)
        ln = wrap(draw, text, f, width)
        if len(ln) <= max_lines:
            return f, ln
    f = font(name, sizes[-1])
    ln = wrap(draw, text, f, width)[:max_lines]
    ln[-1] = ln[-1].rstrip(" ,.;") + "…"
    return f, ln


def get_img(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
            return Image.open(io.BytesIO(r.read())).convert("RGB")
    except Exception as e:
        print("photo:", e)
        return None


def cover(im, w, h):
    s = max(w / im.width, h / im.height)
    im = im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.LANCZOS)
    l, t = (im.width - w) // 2, (im.height - h) // 2
    return im.crop((l, t, l + w, t + h))


def logo_gnc(h):
    """Το σήμα GNC από το share.png (κόκκινο πλαίσιο με GNC)."""
    sh = Image.open(os.path.join(ROOT, "share.png")).convert("RGB").crop((315, 95, 887, 297))
    return sh.resize((int(sh.width * h / sh.height), h), Image.LANCZOS)


def logo_ka(h):
    ka = Image.open(os.path.join(ROOT, "ka-group.png")).convert("RGBA")
    return ka.resize((int(ka.width * h / ka.height), h), Image.LANCZOS)


def edits():
    """Εγκεκριμένες φωτογραφίες (ίδιες με του site)."""
    try:
        html = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
        url = re.search(r"https://[a-z0-9]+\.supabase\.co", html).group(0)
        key = re.search(r"sb_publishable_[A-Za-z0-9_-]+", html).group(0)
        req = urllib.request.Request(url + "/rest/v1/edits?select=id,data", headers={"apikey": key, "Authorization": "Bearer " + key})
        with urllib.request.urlopen(req, timeout=20) as r:
            return {x["id"]: x["data"] or {} for x in json.load(r)}
    except Exception as e:
        print("edits:", e)
        return {}


def card(it, ed, W, H, story=False):
    """Εικόνα: πάνω φωτογραφία (αν υπάρχει εγκεκριμένη), κάτω τίτλος/περίληψη σε μπλε."""
    el = it["L"]["el"]
    im = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(im)
    e = ed.get(it["id"]) or {}
    ph = get_img(e["img"]) if e.get("img") else None
    ph_h = int(H * (0.40 if story else 0.5)) if ph else 0
    if ph:
        im.paste(cover(ph, W, ph_h), (0, 0))
        g = Image.new("L", (1, 160))
        for y in range(160):
            g.putpixel((0, y), int(255 * y / 159))
        im.paste(Image.new("RGB", (W, 160), NAVY), (0, ph_h - 160), g.resize((W, 160)))
        cr = e.get("cr") or {}
        credit = ui(it)["ph"] + ": " + ", ".join(x for x in (cr.get("by"), cr.get("lic"), "Wikimedia Commons") if x)
        cf = font("NotoSans-Regular.ttf", 20)
        tw = d.textlength(credit[:90], font=cf)
        d.rectangle((W - tw - 24, ph_h - 200, W, ph_h - 168), fill=(0, 0, 0))
        d.text((W - tw - 12, ph_h - 198), credit[:90], font=cf, fill=(220, 220, 220))
    pad = 70
    tf, tl = fit(d, el["title"], "NotoSerif-Bold.ttf", [72, 66, 60, 54, 48] if story else [64, 58, 52, 46, 42], W - 2 * pad, 5 if story else 4)
    s = el.get("sum") or ""
    s = re.split(r"(?<=[.!;])\s", s)[0] if len(s) > 220 else s
    sf, sl = fit(d, s, "NotoSans-Regular.ttf", [36, 33, 30] if story else [32, 30, 28], W - 2 * pad, 5 if story else 4)
    block = 84 + len(tl) * int(tf.size * 1.22) + 20 + len(sl) * int(sf.size * 1.35)
    bottom = H - (380 if story else 150)
    if ph:
        y = max(ph_h - 40, 90)
    else:  # χωρίς φωτογραφία: σήμα πάνω και το κείμενο στο κέντρο του χώρου που μένει
        lg = logo_gnc(150 if story else 120)
        top = 200 if story else 110
        im.paste(lg, ((W - lg.width) // 2, top))
        free0 = top + lg.height + 60
        y = free0 + max(0, (bottom - 60 - free0 - block) // 2)
    cf = font("NotoSans-Bold.ttf", 30)
    cat = upper(cat_of(it)) if lg_of(it) == "el" else cat_of(it).upper()
    cw = d.textlength(cat, font=cf)
    d.rounded_rectangle((pad, y, pad + cw + 40, y + 54), 27, fill=RED)
    d.text((pad + 20, y + 7), cat, font=cf, fill=WHITE)
    # το ατού μας: κάθε θέμα σε 4 γλώσσες
    lg_t = "EL · EN · FR · ES"
    lx = pad + cw + 40 + 16
    lw = d.textlength(lg_t, font=cf)
    d.rounded_rectangle((lx, y, lx + lw + 40, y + 54), 27, outline=WHITE, width=3)
    d.text((lx + 20, y + 7), lg_t, font=cf, fill=WHITE)
    y += 84
    for ln in tl:
        d.text((pad, y), ln, font=tf, fill=WHITE)
        y += int(tf.size * 1.22)
    y += 20
    for ln in sl:
        d.text((pad, y), ln, font=sf, fill=MUTED)
        y += int(sf.size * 1.35)
    # κάτω μέρος
    by = H - (380 if story else 150)
    d.line((pad, by, W - pad, by), fill=(60, 86, 130), width=2)
    nf = font("NotoSans-Bold.ttf", 30 if story else 30)
    n = len({x["n"] for x in it.get("s", [])})
    U = ui(it)
    msg = f"GNC 360° · {n} {U['outlets']} · {U['langs']} · gnc.gr" if n > 1 else f"GNC 360° · {U['langs']} · gnc.gr"
    d.text((pad, by + 26), msg, font=nf, fill=WHITE if not story else MUTED)
    if story:  # μεγάλο κουμπί-πρόσκληση
        cta = U["cta"]
        for sz in (50, 46, 42, 38):
            bf = font("NotoSans-Bold.ttf", sz)
            if d.textlength(cta, font=bf) <= W - 2 * pad - 70: break
        y0, y1 = by + 92, by + 212
        d.rounded_rectangle((pad, y0, W - pad, y1), 60, fill=RED)
        tw = d.textlength(cta, font=bf)
        bb = d.textbbox((0, 0), cta, font=bf)
        d.text(((W - tw) / 2, y0 + (y1 - y0 - (bb[3] - bb[1])) / 2 - bb[1]), cta, font=bf, fill=WHITE)
    ka = logo_ka(46 if story else 40)
    im.paste(ka, (W - pad - ka.width, H - ka.height - (50 if story else 34)), ka)
    if ph:
        gl = logo_gnc(44 if story else 38)
        im.paste(gl, (pad, H - gl.height - (50 if story else 34)))
    return im


def caption(it):
    if lg_of(it) != "el":
        return caption_foreign(it)
    el = it["L"]["el"]
    tags = ["#GNC", "#ειδήσεις", "#" + CAT_TAG.get(it["c"], "ειδήσεις")]
    for t in [x for x in (it.get("tags") or []) if " " not in x.strip()][:2]:  # όχι ονόματα προσώπων
        t = re.sub(r"[^\wά-ώΆ-Ώ]", "", t.replace(" ", ""))
        if 2 < len(t) < 25:
            tags.append("#" + t)
    facts = "\n".join("• " + f for f in (el.get("facts") or [])[:3])
    L = it["L"]
    langs = "🌍 Το θέμα στο gnc.gr σε 4 γλώσσες:\n🇬🇷 Ελληνικά\n" + "\n".join(
        f"{fl} {L[k]['title']}" for k, fl in (("en", "🇬🇧"), ("fr", "🇫🇷"), ("es", "🇪🇸")) if L.get(k, {}).get("title"))
    tags += ["#GreekNews"]
    return (f"{el['title']}\n\n{el.get('sum','')}\n\n{facts}\n\n{langs}\n\n"
            "📲 Όλο το άρθρο και όλες οι οπτικές (GNC 360°) στο gnc.gr — ο σύνδεσμος είναι στο προφίλ μας.\n\n"
            + " ".join(dict.fromkeys(tags)))[:2150]


def caption_foreign(it):
    lg, U, V, L = lg_of(it), ui(it), it["L"]["el"], it["L"]
    facts = "\n".join("• " + f for f in (V.get("facts") or [])[:3])
    names = {"el": "🇬🇷 Ελληνικά", "en": "🇬🇧 English", "fr": "🇫🇷 Français", "es": "🇪🇸 Español"}
    gr = (L.get("_el") or {}).get("title", "")
    others = [f"🇬🇷 {gr}"] if gr else []
    others += [f"{names[k].split()[0]} {L[k]['title']}" for k in LANGS if k != lg and L.get(k, {}).get("title")]
    langs = U["intro"] + "\n" + names[lg] + "\n" + "\n".join(others)
    cat = re.sub(r"[^\w]", "", cat_of(it))
    tags = ["#GNC", "#GreekNews"] + U["tags"] + (["#" + cat] if cat else [])
    return (f"{V['title']}\n\n{V.get('sum','')}\n\n" + (facts + "\n\n" if facts else "") + f"{langs}\n\n{U['more']}\n\n"
            + " ".join(dict.fromkeys(tags)))[:2150]


def render(it, ed):
    os.makedirs(OUT, exist_ok=True)
    ts = datetime.now(ATH).strftime("%m%d%H%M")
    paths = {}
    for kind, (w, h, st) in {"feed": (1080, 1350, False), "story": (1080, 1920, True)}.items():
        p = f"{it['id']}-{lg_of(it)}-{kind}-{ts}.jpg" if lg_of(it) != "el" else f"{it['id']}-{kind}-{ts}.jpg"
        card(it, ed, w, h, st).save(os.path.join(OUT, p), quality=90)
        paths[kind] = p
    return paths


_TOK = None


def page_token():
    """Το IG_TOKEN μπορεί να είναι token χρήστη (μεγάλης διάρκειας) ή token της Σελίδας.
    Με token χρήστη παίρνουμε από αυτό το token της Σελίδας GNC."""
    global _TOK
    if _TOK:
        return _TOK
    t = os.environ["IG_TOKEN"].strip()
    try:
        u = "https://graph.facebook.com/v21.0/me/accounts?fields=id,access_token&access_token=" + urllib.parse.quote(t)
        with urllib.request.urlopen(u, timeout=30) as r:
            for p in json.load(r).get("data", []):
                if p.get("id") == os.environ.get("FB_PAGE_ID", "1564674086724045") and p.get("access_token"):
                    _TOK = p["access_token"]
                    return _TOK
    except Exception:
        pass  # ήδη token Σελίδας
    _TOK = t
    return _TOK


def ig(path, params):
    tok = page_token()
    data = urllib.parse.urlencode({**params, "access_token": tok}).encode()
    # Μέσω της Σελίδας Facebook: graph.facebook.com/{IG_USER_ID}/... με το token της Σελίδας
    path = path.replace("me/", os.environ.get("IG_USER_ID", "me") + "/")
    req = urllib.request.Request("https://graph.facebook.com/v21.0/" + path, data=data)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(e.read().decode()[:300])


def publish(image_url, cap=None, story=False):
    p = {"image_url": image_url}
    if story:
        p["media_type"] = "STORIES"
    else:
        p["caption"] = cap
    c = ig("me/media", p)["id"]
    for _ in range(12):  # περιμένει να ετοιμαστεί το αρχείο
        time.sleep(5)
        try:
            return ig("me/media_publish", {"creation_id": c})
        except RuntimeError as e:
            if "not ready" not in str(e).lower() and "9007" not in str(e):
                raise
    raise RuntimeError("media not ready")


def make_video(it):
    """Κινούμενο βίντεο 1080x1920 (tools/social_video.py). Επιστρέφει διαδρομή ή None."""
    try:
        import social_video
        ed = edits()
        e = ed.get(it["id"]) or {}
        src = e.get("img") or ""
        ph = (Image.open(os.path.join(ROOT, src.lstrip("/"))).convert("RGB") if src.startswith("/") and os.path.exists(os.path.join(ROOT, src.lstrip("/")))
              else get_img(src) if src.startswith("http") else None)
        out = "/tmp/gnc-social.mp4"
        social_video.render(it, ph, out)
        return out if os.path.getsize(out) > 50000 else None
    except Exception as e:
        print("βίντεο σφάλμα:", e)
        return None


def ig_video(path, cap=None, story=False):
    """Reel (και στο feed) ή story-βίντεο στο Instagram, με απευθείας ανέβασμα του αρχείου."""
    tok = page_token()
    p = {"media_type": "STORIES" if story else "REELS", "upload_type": "resumable"}
    if not story:
        p.update({"caption": cap, "share_to_feed": "true"})
    c = ig("me/media", p)
    cid, uri = c["id"], c.get("uri") or f"https://rupload.facebook.com/ig-api-upload/v21.0/{c['id']}"
    data = open(path, "rb").read()
    req = urllib.request.Request(uri, data=data, method="POST", headers={
        "Authorization": "OAuth " + tok, "offset": "0", "file_size": str(len(data)), "Content-Type": "application/octet-stream"})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError("upload: " + e.read().decode()[:300])
    for _ in range(36):  # έως 3 λεπτά επεξεργασίας
        time.sleep(5)
        with urllib.request.urlopen(f"https://graph.facebook.com/v21.0/{cid}?fields=status_code,status&access_token=" + urllib.parse.quote(tok), timeout=30) as r:
            st = json.load(r)
        if st.get("status_code") == "FINISHED":
            return ig("me/media_publish", {"creation_id": cid})
        if st.get("status_code") in ("ERROR", "EXPIRED"):
            raise RuntimeError("επεξεργασία: " + str(st.get("status"))[:200])
    raise RuntimeError("το βίντεο δεν ετοιμάστηκε")


def fb_video(path, cap, story_id, published=True, lg="el"):
    """Βίντεο στη Σελίδα Facebook (απευθείας ανέβασμα)."""
    import uuid
    tok = page_token()
    pid = os.environ.get("FB_PAGE_ID", "1564674086724045")
    link = f"https://gnc.gr/{'' if lg == 'el' else lg + '/'}n/{story_id}/"
    msg = cap.replace("📲 Όλο το άρθρο και όλες οι οπτικές (GNC 360°) στο gnc.gr — ο σύνδεσμος είναι στο προφίλ μας.",
                      "📲 Όλο το άρθρο και όλες οι οπτικές (GNC 360°): " + link)
    bnd = "----gnc" + uuid.uuid4().hex
    parts = []
    for k, v in (("access_token", tok), ("description", msg)) + ((("published", "false"),) if not published else ()):
        parts.append(f"--{bnd}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode())
    parts.append(f"--{bnd}\r\nContent-Disposition: form-data; name=\"source\"; filename=\"gnc.mp4\"\r\nContent-Type: video/mp4\r\n\r\n".encode())
    parts.append(open(path, "rb").read())
    parts.append(f"\r\n--{bnd}--\r\n".encode())
    req = urllib.request.Request(f"https://graph-video.facebook.com/v21.0/{pid}/videos", data=b"".join(parts),
                                 headers={"Content-Type": "multipart/form-data; boundary=" + bnd})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(e.read().decode()[:300])


def upload_media(path):
    """Ανεβάζει το βίντεο στον κλάδο «media» (μόνο το τρέχον αρχείο, χωρίς ιστορικό: δεν βαραίνει το site)
    και επιστρέφει δημόσια διεύθυνση για Instagram/Threads."""
    import shutil, subprocess, tempfile
    name = "gnc-" + datetime.now(ATH).strftime("%Y%m%d-%H%M%S") + ".mp4"
    d = tempfile.mkdtemp(prefix="gnc-media-")
    shutil.copy(path, os.path.join(d, name))
    hdr = subprocess.run(["git", "-C", ROOT, "config", "--get", "http.https://github.com/.extraheader"], capture_output=True, text=True).stdout.strip()
    url = subprocess.run(["git", "-C", ROOT, "remote", "get-url", "origin"], capture_output=True, text=True).stdout.strip()
    g = lambda *a: subprocess.run(["git", "-C", d] + list(a), check=True, capture_output=True, text=True)
    g("init", "-q"); g("checkout", "-q", "--orphan", "media")
    if hdr:
        g("config", "http.https://github.com/.extraheader", hdr)
    g("add", name)
    g("-c", "user.name=GNC", "-c", "user.email=alamanosalex1@gmail.com", "commit", "-q", "-m", "media")
    g("push", "-q", "-f", url, "media")
    raw = f"https://raw.githubusercontent.com/MiNursery/gnc/media/{name}"
    for _ in range(20):  # περιμένουμε να είναι διαθέσιμο
        try:
            with urllib.request.urlopen(urllib.request.Request(raw, method="HEAD"), timeout=20) as r:
                if r.status == 200:
                    return raw
        except Exception:
            pass
        time.sleep(3)
    return raw


def fb_video_source(vid, tries=40):
    """Η δημόσια διεύθυνση του βίντεο που ανέβηκε στο Facebook (για Instagram και Threads)."""
    tok = page_token()
    for _ in range(tries):
        try:
            with urllib.request.urlopen(f"https://graph.facebook.com/v21.0/{vid}?fields=source,status&access_token=" + urllib.parse.quote(tok), timeout=30) as r:
                d = json.load(r)
            if d.get("source"):
                return d["source"]
        except urllib.error.HTTPError as e:
            print("fb source:", e.read().decode()[:150])
        time.sleep(6)
    return None


def ig_video_url(url, cap=None, story=False, publish_it=True):
    """Reel/story στο Instagram από δημόσια διεύθυνση βίντεο."""
    tok = page_token()
    p = {"media_type": "STORIES" if story else "REELS", "video_url": url}
    if not story:
        p.update({"caption": cap, "share_to_feed": "true"})
    cid = ig("me/media", p)["id"]
    for _ in range(40):
        time.sleep(6)
        with urllib.request.urlopen(f"https://graph.facebook.com/v21.0/{cid}?fields=status_code,status&access_token=" + urllib.parse.quote(tok), timeout=30) as r:
            st = json.load(r)
        if st.get("status_code") == "FINISHED":
            return ig("me/media_publish", {"creation_id": cid}) if publish_it else {"έτοιμο": cid}
        if st.get("status_code") in ("ERROR", "EXPIRED"):
            raise RuntimeError("επεξεργασία: " + str(st.get("status"))[:200])
    raise RuntimeError("το βίντεο δεν ετοιμάστηκε")


def threads_video(url, it, publish_it=True):
    tok = os.environ.get("THREADS_TOKEN", "").strip()
    if not tok:
        return "παράλειψη (χωρίς THREADS_TOKEN)"
    def call(u, data=None):
        req = urllib.request.Request(u, data=urllib.parse.urlencode(data).encode() if data else None)
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            raise RuntimeError(e.read().decode()[:300])
    cid = call("https://graph.threads.net/v1.0/me/threads", {"media_type": "VIDEO", "video_url": url, "text": threads_text(it), "access_token": tok})["id"]
    for _ in range(40):
        time.sleep(6)
        st = call(f"https://graph.threads.net/v1.0/{cid}?fields=status,error_message&access_token=" + urllib.parse.quote(tok))
        if st.get("status") == "FINISHED":
            return call("https://graph.threads.net/v1.0/me/threads_publish", {"creation_id": cid, "access_token": tok}) if publish_it else {"έτοιμο": cid}
        if st.get("status") == "ERROR":
            raise RuntimeError(st.get("error_message") or "ERROR")
    raise RuntimeError("το βίντεο δεν ετοιμάστηκε")


def vtest():
    """Δοκιμή βίντεο ΧΩΡΙΣ δημοσίευση: αδημοσίευτο βίντεο στο Facebook, έλεγχος Instagram/Threads, διαγραφή."""
    news = json.load(open(os.path.join(ROOT, "news.json"), encoding="utf-8"))["items"]
    it = next(x for x in news if not x.get("sens") and not x.get("brief"))
    vid = make_video(it)
    print("βίντεο:", vid)
    fb = fb_video(vid, caption(it), it["id"], published=False)
    print("fb αδημοσίευτο:", fb)
    src = fb_video_source(fb["id"])
    print("fb source:", "ναι" if src else "όχι")
    if src:
        for name, fn in (("ig reel", lambda: ig_video_url(src, caption(it), publish_it=False)),
                         ("ig story", lambda: ig_video_url(src, story=True, publish_it=False)),
                         ("threads", lambda: threads_video(src, it, publish_it=False))):
            try:
                print(name + ":", fn())
            except Exception as e:
                print(name + " σφάλμα:", e)
    try:
        req = urllib.request.Request(f"https://graph.facebook.com/v21.0/{fb['id']}?access_token=" + urllib.parse.quote(page_token()), method="DELETE")
        with urllib.request.urlopen(req, timeout=30) as r:
            print("fb διαγραφή:", json.load(r))
    except Exception as e:
        print("fb διαγραφή σφάλμα:", e)


def fb_post(image_url, cap, story_id, lg="el"):
    """Ανάρτηση στη Σελίδα Facebook (φωτογραφία με λεζάντα και σύνδεσμο στο άρθρο)."""
    tok = page_token()
    pid = os.environ.get("FB_PAGE_ID", "1564674086724045")
    link = f"https://gnc.gr/{'' if lg == 'el' else lg + '/'}n/{story_id}/"
    msg = cap.replace("📲 Όλο το άρθρο και όλες οι οπτικές (GNC 360°) στο gnc.gr — ο σύνδεσμος είναι στο προφίλ μας.",
                      "📲 Όλο το άρθρο και όλες οι οπτικές (GNC 360°): " + link)
    data = urllib.parse.urlencode({"url": image_url, "caption": msg, "access_token": tok}).encode()
    req = urllib.request.Request(f"https://graph.facebook.com/v21.0/{pid}/photos", data=data)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(e.read().decode()[:300])


def it_by_id(i):
    for x in json.load(open(os.path.join(ROOT, "news.json"), encoding="utf-8"))["items"]:
        if x["id"] == i:
            return x
    raise RuntimeError("δεν βρέθηκε το θέμα " + i)


def threads_text(it):
    """Κείμενο για Threads (όριο 500 χαρακτήρες), με σύνδεσμο στο άρθρο."""
    el = it["L"]["el"]
    link = link_of(it)
    tail = f"\n\n🌍 Ελληνικά · English · Français · Español\n📲 {link}"
    s = el.get("sum") or ""
    room = 500 - len(el["title"]) - len(tail) - 2
    if len(s) > room:
        s = s[:max(0, room - 1)].rsplit(" ", 1)[0] + "…" if room > 40 else ""
    return (el["title"] + ("\n\n" + s if s else "") + tail)[:500]


def threads_post(image_url, it):
    """Ανάρτηση στο Threads (εικόνα + κείμενο). Χρειάζεται THREADS_TOKEN."""
    tok = os.environ.get("THREADS_TOKEN", "").strip()
    if not tok:
        return "παράλειψη (χωρίς THREADS_TOKEN)"
    base = "https://graph.threads.net/v1.0/me"
    def call(url, data=None):
        req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode() if data else None)
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            raise RuntimeError(e.read().decode()[:300])
    c = call(base + "/threads", {"media_type": "IMAGE", "image_url": image_url, "text": threads_text(it), "access_token": tok})
    cid = c["id"]
    for _ in range(12):  # περιμένουμε να ετοιμαστεί η εικόνα
        time.sleep(5)
        st = call(f"https://graph.threads.net/v1.0/{cid}?fields=status,error_message&access_token=" + urllib.parse.quote(tok))
        if st.get("status") == "FINISHED":
            break
        if st.get("status") == "ERROR":
            raise RuntimeError(st.get("error_message") or "ERROR")
    return call(base + "/threads_publish", {"creation_id": cid, "access_token": tok})


# Πολιτική ισορροπία στα social: ποτέ δύο συνεχόμενες αναρτήσεις για το ίδιο κόμμα/πρόσωπο
# και το πολύ μία ανάρτηση ανά κόμμα την ημέρα — για να μη φαίνεται ότι το GNC παίρνει θέση.
POL = {
    "ΝΔ": ["ΝΔ", "Νέα Δημοκρατία", "Μητσοτάκ", "Κυβέρνηση", "κυβέρνηση", "κυβερνητικ", "πρωθυπουργ", "Πρωθυπουργ",
           "Γεωργιάδ", "Δένδια", "Σκέρτσ", "Μαρινάκ", "Χατζηδάκ", "Πιερρακάκ", "Κεραμέ", "Φλωρίδ", "Παπακώστα", "Κικίλια"],
    "ΠΑΣΟΚ": ["ΠΑΣΟΚ", "Ανδρουλάκ", "Κατρίνη", "Δούκα", "Γερουλάν"],
    "ΣΥΡΙΖΑ": ["ΣΥΡΙΖΑ", "Φάμελλ"],
    "Τσίπρας": ["Τσίπρ"],
    "Ελληνική Λύση": ["Ελληνική Λύση", "Βελόπουλ"],
    "ΚΚΕ": ["ΚΚΕ", "Κουτσούμπ"],
    "Πλεύση Ελευθερίας": ["Πλεύση", "Κωνσταντοπούλου"],
    "Φωνή της Λογικής": ["Φωνή της Λογικής", "Λατινοπούλου"],
    "Νέα Αριστερά": ["Νέα Αριστερά", "Χαρίτση", "Σακοράφα"],
    "ΜέΡΑ25": ["ΜέΡΑ25", "Βαρουφάκ"],
    "Κόμμα Σαμαρά": ["Κόμμα Σαμαρά", "Σαμαρ"],
    "Νίκη": ["Νίκη", "Νατσιό"],
    "Ελπίδα για τη Δημοκρατία": ["Ελπίδα για τη Δημοκρατία", "Καρυστιανού"],
    "Συμμαχία Ελλήνων": ["Συμμαχία Ελλήνων"],
}


def sides(it):
    """Ποια κόμματα/πρόσωπα αφορά ένα θέμα (από ετικέτες και ελληνικό τίτλο/περίληψη)."""
    el = it["L"].get("_el") or it["L"]["el"]
    tags = it.get("tags") or []
    text = " ".join(tags) + " " + el.get("title", "") + " " + el.get("sum", "")
    out = set()
    for k, keys in POL.items():
        for w in keys:
            if (w in tags) if w in ("ΝΔ", "Νίκη") else (w in text):
                out.add(k); break
    return out


def pick(items, state, slot=""):
    today = datetime.now(ATH).strftime("%d/%m")
    done = set(state.get("posted", []))
    ok = [i for i in items if not i.get("brief") and not i.get("sens") and i["c"] != "Καιρός"
          and i["id"] not in done and i.get("fs") == today]
    if not ok:  # αλλιώς ό,τι ανανεώθηκε σήμερα
        ok = [i for i in items if not i.get("brief") and not i.get("sens") and i["id"] not in done
              and (i.get("t") or "").startswith(today)]
    # πολιτική ισορροπία
    byid = {i["id"]: i for i in items}
    last = byid.get((state.get("posted") or [None])[-1]) if state.get("posted") else None
    last_s = sides(last) if last else set()
    day = datetime.now(ATH).strftime("%Y-%m-%d")
    used = set((state.get("pol") or {}).get(day, []))
    fair = [i for i in ok if not (sides(i) & last_s) and not (sides(i) & used)]
    if fair or ok:
        ok = fair  # αν όλα τα διαθέσιμα σπάνε την ισορροπία, καλύτερα να μην ανέβει τίποτα αυτή την ώρα
    # εναλλαγή κομμάτων: προτεραιότητα στο κόμμα που έχει περισσότερο καιρό να εμφανιστεί στα social
    seen = state.get("pol_seen") or {}
    def stale(i):
        sd = sides(i)
        return min((seen.get(k, "0000") for k in sd), default=None)
    if slot == POL_SLOT:
        pol = [i for i in ok if sides(i)]
        if pol:
            return min(pol, key=lambda i: (stale(i), -(i.get("h") or 0)))
    old = (datetime.now(ATH) - timedelta(days=4)).strftime("%Y-%m-%d")
    # ελληνικά θέματα πρώτα: «Κόσμος» μόνο αν είναι πολύ σοβαρό (ΕΚΤΑΚΤΟ ή h ≥ 90)
    gr = [i for i in ok if i.get("c") != "Κόσμος" or i.get("brk") or (i.get("h") or 0) >= 90]
    if gr:
        ok = gr
    return max(ok, key=lambda i: ((i.get("h") or 0) + (15 if sides(i) and stale(i) < old else 0), len(i.get("s", []))), default=None)


SLOTS = [(8, 20), (11, 20), (14, 20), (18, 20), (21, 20)]
POL_SLOT = "18:20"  # μία ανάρτηση την ημέρα για πολιτική, κάθε φορά από άλλο κόμμα (όποιο έχει περισσότερο καιρό)


def main():
    news = json.load(open(os.path.join(ROOT, "news.json"), encoding="utf-8"))["items"]
    byid = {i["id"]: i for i in news}
    ed = edits()
    if sys.argv[1:2] == ["render"]:
        ids = sys.argv[2:] or [pick(news, {})["id"]]
        for i in ids:
            print(render(byid[i], ed))
        return
    state = json.load(open(STATE, encoding="utf-8")) if os.path.exists(STATE) else {"posted": []}
    # ώρες αναρτήσεων (ώρα Ελλάδας). Το πρόγραμμα ξεκινά συχνά (κάθε ενημέρωση του site)
    # και ανεβάζει μόνο αν έχει έρθει η ώρα της επόμενης ανάρτησης που δεν έχει γίνει ακόμα.
    now = datetime.now(ATH)
    due = [f"{h:02d}:{m:02d}" for h, m in SLOTS if (now.hour, now.minute) >= (h, m)]
    if not os.environ.get("SOCIAL_FORCE"):
        if not due:
            print("social: δεν ήρθε ακόμα η ώρα της πρώτης ανάρτησης")
            return
        key = now.strftime("%Y-%m-%d ") + due[-1]
        if state.get("slot") == key:
            print("social: η ανάρτηση των", due[-1], "έχει ήδη γίνει")
            return
        state["slot"] = key
    elif due:
        state["slot"] = now.strftime("%Y-%m-%d ") + due[-1]
    it = pick(news, state, due[-1] if due else "")
    if not it:
        print("social: τίποτα νέο")
        return
    lg = os.environ.get("SOCIAL_LANG", "").strip()
    if not lg and due and due[-1] == FOREIGN_SLOT and state.get("lang_day") != now.strftime("%Y-%m-%d"):
        lg = foreign_lang(now)
    if lg in LANGS:
        x = as_lang(it, lg)
        if x:
            it = x
            state["lang_day"] = now.strftime("%Y-%m-%d")
            print("social: σήμερα η ανάρτηση είναι στα", lg)
        else:
            print("social: η μετάφραση", lg, "δεν είναι πλήρης — μένει στα ελληνικά")
    paths = render(it, ed)
    json.dump({**state, "pending": {"id": it["id"], "lg": lg_of(it), **paths, "caption": caption(it)}}, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("social: έτοιμο", it["id"], paths)


def post_pending():
    """Μετά την ανάρτηση των εικόνων στο gnc.gr: ανεβάζει στο Instagram."""
    state = json.load(open(STATE, encoding="utf-8"))
    p = state.pop("pending", None)
    if not p:
        return
    if not os.environ.get("IG_TOKEN"):
        print("social: δεν υπάρχει IG_TOKEN — μόνο εικόνες")
    else:
        base = os.environ.get("SOCIAL_BASE") or "https://gnc.gr/social/"
        IT = it_by_id(p["id"])
        IT = as_lang(IT, p.get("lg", "el")) or IT
        vid = make_video(IT) if os.environ.get("SOCIAL_VIDEO", "1") == "1" else None
        print("βίντεο:", "έτοιμο" if vid else "όχι — εικόνες")
        def both(name, video_fn, image_fn):
            if vid:
                try:
                    print(name + " (βίντεο):", video_fn()); return
                except Exception as e:
                    print(name + " βίντεο σφάλμα:", e, "— ανεβαίνει η εικόνα")
            try:
                print(name + ":", image_fn())
            except Exception as e:
                print(name + " σφάλμα:", e)
        src = None
        if vid:
            try:
                src = upload_media(vid)
                print("βίντεο διεύθυνση:", src)
            except Exception as e:
                print("media σφάλμα:", e)
            try:
                fbv = fb_video(vid, p["caption"], p["id"], lg=p.get("lg", "el"))
                print("facebook (βίντεο):", fbv)
            except Exception as e:
                print("facebook βίντεο σφάλμα:", e, "— ανεβαίνει η εικόνα")
                try:
                    print("facebook:", fb_post(base + p["feed"], p["caption"], p["id"], lg=p.get("lg", "el")))
                except Exception as e2:
                    print("facebook σφάλμα:", e2)
        else:
            try:
                print("facebook:", fb_post(base + p["feed"], p["caption"], p["id"], lg=p.get("lg", "el")))
            except Exception as e:
                print("facebook σφάλμα:", e)
        def ig_v(story=False):
            if src:
                return ig_video_url(src, None if story else p["caption"], story=story)
            return ig_video(vid, None if story else p["caption"], story=story)
        both("instagram reel", lambda: ig_v(), lambda: publish(base + p["feed"], p["caption"]))
        both("story", lambda: ig_v(True), lambda: publish(base + p["story"], story=True))
        thr_done = False
        if src:
            try:
                print("threads (βίντεο):", threads_video(src, IT)); thr_done = True
            except Exception as e:
                print("threads βίντεο σφάλμα:", e, "— ανεβαίνει η εικόνα")
        if not thr_done:
            try:
                print("threads:", threads_post(base + p["feed"], IT))
            except Exception as e:
                print("threads σφάλμα:", e)
        state["posted"] = (state.get("posted", []) + [p["id"]])[-300:]
        day = datetime.now(ATH).strftime("%Y-%m-%d")
        pol = {k: v for k, v in (state.get("pol") or {}).items() if k >= (datetime.now(ATH) - timedelta(days=3)).strftime("%Y-%m-%d")}
        pol[day] = sorted(set(pol.get(day, [])) | sides(it_by_id(p["id"])))
        state["pol"] = pol
        state["pol_seen"] = {**(state.get("pol_seen") or {}), **{k: day for k in sides(it_by_id(p["id"]))}}
        state["last"] = datetime.now(ATH).isoformat(timespec="minutes")
    json.dump(state, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    # κρατά μόνο τις εικόνες των τελευταίων 3 ημερών
    lim = time.time() - 3 * 86400
    for f in os.listdir(OUT):
        if os.path.getmtime(os.path.join(OUT, f)) < lim:
            os.remove(os.path.join(OUT, f))


def check():
    """Έλεγχος σύνδεσης χωρίς ανάρτηση: τυπώνει μόνο ονόματα, ποτέ το token."""
    tok = page_token()
    pid = os.environ.get("FB_PAGE_ID", "1564674086724045")
    for path in (f"{pid}?fields=name", os.environ.get("IG_USER_ID", "17841414855786246") + "?fields=username"):
        with urllib.request.urlopen("https://graph.facebook.com/v21.0/" + path + "&access_token=" + urllib.parse.quote(tok), timeout=30) as r:
            print("ok:", {k: v for k, v in json.load(r).items() if k != "id"})
    th = os.environ.get("THREADS_TOKEN", "").strip()
    if th:
        try:
            with urllib.request.urlopen("https://graph.threads.net/v1.0/me?fields=username&access_token=" + urllib.parse.quote(th), timeout=30) as r:
                print("ok threads:", json.load(r).get("username"))
        except urllib.error.HTTPError as e:
            print("threads σφάλμα:", e.read().decode()[:200])
    else:
        print("threads: χωρίς THREADS_TOKEN")


def live():
    try:
        return bool(json.load(open(STATE, encoding="utf-8")).get("live"))
    except Exception:
        return False


if __name__ == "__main__":
    if sys.argv[1:2] == ["vtest"] and os.environ.get("VURL"):
        u = os.environ["VURL"]; it = json.load(open(os.path.join(ROOT, "news.json"), encoding="utf-8"))["items"][0]
        for name, fn in (("ig reel (url)", lambda: ig_video_url(u, "δοκιμή", publish_it=False)),
                         ("threads (url)", lambda: threads_video(u, it, publish_it=False))):
            try:
                print(name + ":", fn())
            except Exception as e:
                print(name + " σφάλμα:", e)
    elif sys.argv[1:2] == ["vtest"]:
        vtest()
    elif sys.argv[1:2] == ["check"]:
        check()
        print("live=1" if live() else "live=0 — οι αυτόματες αναρτήσεις περιμένουν έγκριση")
    elif sys.argv[1:2] == ["publish"]:
        post_pending()
    else:
        main()
