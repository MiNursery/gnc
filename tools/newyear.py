#!/usr/bin/env python3
"""GNC – ευχές για το 2027 σε όλα τα μέσα (Instagram, Facebook, Threads, Viber) στις 23:59.

  python tools/newyear.py render   -> social/newyear-2027-feed.jpg, -story.jpg και /tmp/gnc-newyear.mp4
  python tools/newyear.py post     -> περιμένει ως τις 23:59 (ώρα Ελλάδας) και ανεβάζει παντού, μία φορά
"""
import datetime as dt, json, math, os, random, subprocess, sys, time
from zoneinfo import ZoneInfo
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import social_video as sv  # noqa: E402

ATH = ZoneInfo("Europe/Athens")
OUT = os.path.join(ROOT, "social")
FEED = "newyear-2027-feed.jpg"
STORY = "newyear-2027-story.jpg"
VIDEO = "/tmp/gnc-newyear.mp4"
GOLD = (244, 196, 48)
FLAG = "ny2027"
AT = dt.datetime(2026, 12, 31, 23, 59, tzinfo=ATH)

CAPTION = """🎆 Καλή Χρονιά 2027!

Απόψε η σκέψη μας είναι με όλους. Και πρώτα με όσους περνούν δύσκολα: με όσους είναι μόνοι, με όσους παλεύουν με την υγεία τους, με όσους έχασαν ανθρώπους ή τη δουλειά τους, με όσους δουλεύουν απόψε για να είμαστε όλοι ασφαλείς.

Δεν είστε μόνοι.

Ας μπούμε στο 2027 ενωμένοι, με ανθρωπιά, αλληλεγγύη και ελπίδα. Ένα τηλεφώνημα, μια καλή κουβέντα, ένα χέρι βοήθειας μπορούν να αλλάξουν τη χρονιά κάποιου.

Από καρδιάς, σας ευχαριστούμε που είστε μαζί μας.

🇬🇧 Happy New Year 2027! Tonight our thoughts are with everyone, and above all with those going through hard times. You are not alone. Let us enter 2027 together, with humanity and hope.

🇫🇷 Bonne année 2027 ! Ce soir, nos pensées vont à chacun, et d'abord à celles et ceux qui traversent des moments difficiles. Vous n'êtes pas seuls. Entrons ensemble en 2027, avec humanité et espoir.

🇪🇸 ¡Feliz Año Nuevo 2027! Esta noche pensamos en todos, y sobre todo en quienes atraviesan momentos difíciles. No están solos. Entremos juntos en 2027, con humanidad y esperanza.

📲 gnc.gr · Μία είδηση. Όλες οι οπτικές.
#ΚαλήΧρονιά #2027 #HappyNewYear #Ανθρωπιά #GNC #GreekNews

🎆 Καλή Χρονιά! ❤️"""

VIBER = """🎆 Καλή Χρονιά 2027!

Απόψε η σκέψη μας είναι με όλους, και πρώτα με όσους περνούν δύσκολα. Δεν είστε μόνοι.

Ας μπούμε στο 2027 ενωμένοι, με ανθρωπιά και ελπίδα. Μια καλή κουβέντα ή ένα χέρι βοήθειας μπορούν να αλλάξουν τη χρονιά κάποιου.

Από καρδιάς, σας ευχαριστούμε που είστε μαζί μας. ❤️

🇬🇧 Happy New Year · 🇫🇷 Bonne année · 🇪🇸 ¡Feliz Año Nuevo!

👉 https://gnc.gr/?utm_source=viber
📸 https://www.instagram.com/gnc_greece/

🎆 Καλή Χρονιά! ❤️"""

LINES = [("Happy New Year!", "🇬🇧"), ("Bonne année !", "🇫🇷"), ("¡Feliz Año Nuevo!", "🇪🇸")]
WISH = "Ενωμένοι, με ανθρωπιά και ελπίδα. Και πρώτα για όσους περνούν δύσκολα: δεν είστε μόνοι. ❤"
# δεύτερη σκηνή του βίντεο: το μήνυμα ενότητας (γράφεται σιγά σιγά)
MSG = ["Σε όσους περνούν δύσκολα,", "σε όσους είναι μόνοι απόψε,", "σε όσους δίνουν χωρίς να ζητούν:", "",
       "δεν είστε μόνοι.", "", "Ας μπούμε στο 2027 ενωμένοι,", "με ανθρωπιά και ελπίδα."]
MSG_INTL = ["Together, with humanity", "Ensemble, avec humanité", "Juntos, con humanidad"]
S2 = 8.0  # πότε ξεκινά η δεύτερη σκηνή


class Spark:
    def __init__(s, rnd, W, H, t0):
        s.x, s.y = rnd.uniform(0.12, 0.88) * W, rnd.uniform(0.08, 0.5) * H
        s.t0 = t0
        s.col = rnd.choice([GOLD, (255, 255, 255), sv.RED, (255, 140, 160)])
        s.n = rnd.randint(26, 40)
        s.v = rnd.uniform(260, 420)
        s.ang = [rnd.uniform(0, 2 * math.pi) for _ in range(s.n)]
        s.sp = [rnd.uniform(0.55, 1.0) for _ in range(s.n)]


def fireworks(im, t, sparks, sc):
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    for s in sparks:
        a = t - s.t0
        if a < 0 or a > 1.8:
            continue
        fade = max(0.0, 1 - a / 1.8)
        for ang, sp in zip(s.ang, s.sp):
            d = s.v * sp * (1 - math.exp(-a * 2.6)) * sc
            x = s.x + math.cos(ang) * d
            y = s.y + math.sin(ang) * d + 60 * a * a * sc
            r = max(1.5, 5 * sc * fade)
            od.ellipse([x - r, y - r, x + r, y + r], fill=s.col + (int(255 * fade),))
    im.alpha_composite(ov)


def draw_scene(t, W, H, bg, sparks, ka, final=False):
    sc = W / 1080
    im = bg.copy()
    fireworks(im, t if not final else 99, sparks, sc)
    if final:  # στατική εικόνα: λίγα αστεράκια
        rnd = random.Random(7)
        d0 = ImageDraw.Draw(im)
        for _ in range(70):
            x, y, r = rnd.uniform(0, W), rnd.uniform(0, H * 0.55), rnd.uniform(1.5, 4.5) * sc
            d0.ellipse([x - r, y - r, x + r, y + r], fill=rnd.choice([GOLD, (255, 255, 255), (255, 140, 160)]))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, int(14 * sc)], fill=sv.RED)
    T = 99 if final else t
    story = H > 1500
    L = (dict(cy=int(H * 0.14), y27=int(H * 0.42), ky=int(H * 0.56), l0=170, ls=74, w0=40, url=H - int(230 * sc), ka=H - int(110 * sc))
         if story else dict(cy=150, y27=460, ky=640, l0=150, ls=66, w0=30, url=1120, ka=H - int(95 * sc)))
    cy = L["cy"]
    lsz = int(120 * sc)
    sv.rings(im, W // 2 + int(lsz * 0.95), cy, T, int(260 * sc), alpha=110)
    d = ImageDraw.Draw(im)
    sv.logo(d, W // 2, cy, lsz, T)
    gf = sv.F("NotoSans-Bold.ttf", int(26 * sc))
    gt = "G R E E K   N E W S   C E N T E R"
    d.text((W / 2 - d.textlength(gt, font=gf) / 2, cy + int(lsz * 0.62)), gt, font=gf, fill=sv.MUTED)
    lf = sv.F("NotoSans-Bold.ttf", int(30 * sc))
    lt = "Ελληνικά · English · Français · Español"
    d.text((W / 2 - d.textlength(lt, font=lf) / 2, cy + int(lsz * 0.62) + int(46 * sc)), lt, font=lf, fill=sv.WHITE)
    # 2027
    big = 300 if story else 250
    p = sv.ease((T - 0.6) / 0.9)
    if p > 0:
        sz = int(big * sc * (0.6 + 0.4 * p))
        yf = sv.F("ArchivoBlack-Latin.ttf", sz)
        txt = "2027"
        bb = d.textbbox((0, 0), txt, font=yf)
        y0 = L["y27"] - (bb[3] + bb[1]) // 2
        col = tuple(int(sv.NAVY[i] + (GOLD[i] - sv.NAVY[i]) * p) for i in range(3))
        d.text((W / 2 - (bb[2] - bb[0]) / 2 - bb[0], y0), txt, font=yf, fill=col)
    # Καλή Χρονιά! (γράφεται)
    kf = sv.F("NotoSerif-Bold.ttf", int(104 * sc))
    k = "Καλή Χρονιά!"
    n = len(k) if final else int(max(0, T - 1.6) * 14)
    ky = L["ky"]
    if n > 0:
        part = k[:n]
        d.text((W / 2 - d.textlength(k, font=kf) / 2, ky), part, font=kf, fill=sv.WHITE)
    # άλλες γλώσσες
    of = sv.F("NotoSans-Bold.ttf", int(50 * sc))
    for i, (ln, _) in enumerate(LINES):
        a = 1.0 if final else sv.ease((T - 2.8 - i * 0.45) / 0.5)
        if a > 0:
            col = tuple(int(sv.NAVY2[j] + (sv.WHITE[j] - sv.NAVY2[j]) * a) for j in range(3))
            y = ky + int((L["l0"] + i * L["ls"]) * sc) + int((1 - a) * 24 * sc)
            d.text((W / 2 - d.textlength(ln, font=of) / 2, y), ln, font=of, fill=col)
    # ευχή (γράφεται)
    wy = ky + int((L["l0"] + 3 * L["ls"] + L["w0"]) * sc)
    room = L["url"] - int(24 * sc) - wy
    for wsz in (40, 36, 33, 30, 27):
        wf = sv.F("NotoSans-Bold.ttf", int(wsz * sc))
        wl = sv.wrap(d, WISH.replace(" ❤", "\u00a0❤"), wf, W - int(140 * sc))
        if len(wl) * int(wf.size * 1.35) <= room:
            break
    n2 = 10 ** 6 if final else int(max(0, T - 4.6) * 34)
    for ln in wl:
        if n2 <= 0:
            break
        part = ln[:n2]; n2 -= len(ln) + 1
        d.text((W / 2 - d.textlength(ln.replace("❤", ""), font=wf) / 2, wy), part.replace("❤", ""), font=wf, fill=(255, 107, 128))
        if "❤" in part:
            hx = W / 2 + d.textlength(ln.replace("❤", ""), font=wf) / 2 + int(8 * sc)
            heart(d, hx, wy + wf.size * 0.62, wf.size * 0.42)
        wy += int(wf.size * 1.35)
    uf = sv.F("ArchivoBlack-Latin.ttf", int(70 * sc))
    d.text((W / 2 - d.textlength("gnc.gr", font=uf) / 2, L["url"]), "gnc.gr", font=uf, fill=sv.WHITE)
    if ka is not None:
        im.alpha_composite(ka, (W - int(80 * sc) - ka.width, L["ka"]))
    return im


def heart(d, x, y, r, col=(232, 66, 90)):
    """Καρδιά ζωγραφισμένη (οι γραμματοσειρές δεν έχουν emoji)."""
    d.ellipse([x, y - r, x + r, y], fill=col)
    d.ellipse([x + r, y - r, x + 2 * r, y], fill=col)
    d.polygon([(x + r * 0.02, y - r * 0.45), (x + 2 * r - r * 0.02, y - r * 0.45), (x + r, y + r * 1.05)], fill=col)


def scene2(im, t, W, H, bg):
    """Το μήνυμα ενότητας και ανθρωπιάς: σβήνει το «2027» και γράφεται το κείμενο."""
    a = sv.ease((t - S2) / 0.9)
    if a <= 0:
        return im
    sc = W / 1080
    y0, y1 = int(H * 0.24), H - int(260 * sc)
    band = bg.crop((0, y0, W, y1)).copy()
    band.putalpha(int(255 * a))
    im.alpha_composite(band, (0, y0))
    d = ImageDraw.Draw(im)
    f = sv.F("NotoSerif-Bold.ttf", int(58 * sc))
    fb = sv.F("NotoSerif-Bold.ttf", int(84 * sc))
    lh = int(58 * sc * 1.42)
    hs = [int(84 * sc * 1.3) if ln == "δεν είστε μόνοι." else (lh // 2 if not ln else lh) for ln in MSG]
    kf = sv.F("NotoSerif-Bold.ttf", int(110 * sc))
    total = sum(hs) + int(60 * sc) + 3 * int(44 * sc) + int(50 * sc) + int(110 * sc * 1.2)
    y = y0 + (y1 - y0 - total) // 2
    n = int(max(0, t - S2 - 0.8) * 22)
    for ln, h in zip(MSG, hs):
        big = ln == "δεν είστε μόνοι."
        ff = fb if big else f
        if ln and n > 0:
            part = ln[:n]
            col = (255, 107, 128) if big else sv.WHITE
            d.text((W / 2 - d.textlength(ln, font=ff) / 2, y), part, font=ff, fill=col)
            if big and len(part) == len(ln):
                heart(d, W / 2 + d.textlength(ln, font=ff) / 2 + int(18 * sc), y + ff.size * 0.7, ff.size * 0.36)
        n -= len(ln) + 1
        y += h
    y += int(60 * sc)
    of = sv.F("NotoSans-Bold.ttf", int(34 * sc))
    done = sum(len(x) + 1 for x in MSG)
    for i, ln in enumerate(MSG_INTL):
        b = sv.ease((t - S2 - 0.8 - done / 22 - i * 0.4) / 0.6)
        if b > 0:
            col = tuple(int(sv.NAVY2[j] + (sv.MUTED[j] - sv.NAVY2[j]) * b) for j in range(3))
            d.text((W / 2 - d.textlength(ln, font=of) / 2, y), ln, font=of, fill=col)
        y += int(44 * sc)
    # τέλος: «Καλή Χρονιά!» σε χρυσό
    k = "Καλή Χρονιά!"
    t_k = S2 + 0.8 + done / 22 + 1.6
    nk = int(max(0, t - t_k) * 12)
    if nk > 0:
        y += int(50 * sc)
        d.text((W / 2 - d.textlength(k, font=kf) / 2, y), k[:nk], font=kf, fill=GOLD)
    return im


def setup(W, H, seed=2027):
    sc = W / 1080
    bg = sv.gradient(W, H).convert("RGBA")
    rnd = random.Random(seed)
    sparks = [Spark(rnd, W, H, t0) for t0 in [0.2, 0.7, 1.3, 1.9, 2.6, 3.2, 3.9, 4.5, 5.2, 5.9, 6.5, 7.2, 7.9, 8.6, 9.3, 10.0, 10.7, 11.4]]
    ka = None
    try:
        ka = Image.open(os.path.join(ROOT, "ka-group.png")).convert("RGBA")
        kh = int(58 * sc)
        ka = ka.resize((int(ka.width * kh / ka.height), kh), Image.LANCZOS)
    except Exception:
        pass
    return bg, sparks, ka


def render():
    os.makedirs(OUT, exist_ok=True)
    for name, (W, H) in ((FEED, (1080, 1350)), (STORY, (1080, 1920))):
        bg, sparks, ka = setup(W, H)
        draw_scene(0, W, H, bg, sparks, ka, final=True).convert("RGB").save(os.path.join(OUT, name), "JPEG", quality=90)
    W, H, FPS, total = 1080, 1920, 30, 24.0
    bg, sparks, ka = setup(W, H)
    ainp, aflt, amap = sv.audio_args(total, sting_at=0.6)
    cmd = (["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
           + ainp + aflt + amap +
           ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.1",
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", VIDEO])
    try:
        pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for fi in range(int(total * FPS)):
            pr.stdin.write(scene2(draw_scene(fi / FPS, W, H, bg, sparks, ka), fi / FPS, W, H, bg).convert("RGB").tobytes())
        pr.stdin.close(); pr.wait()
        if pr.returncode:
            raise RuntimeError("ffmpeg")
    except Exception as e:  # χωρίς βίντεο ανεβαίνουν οι εικόνες
        print("βίντεο σφάλμα:", e)
        if os.path.exists(VIDEO):
            os.remove(VIDEO)
    print("έτοιμα:", FEED, STORY, VIDEO if os.path.exists(VIDEO) else "(χωρίς βίντεο)")


def post():
    import social
    state = json.load(open(social.STATE, encoding="utf-8")) if os.path.exists(social.STATE) else {}
    if state.get(FLAG):
        print("Οι ευχές έχουν ήδη ανέβει."); return
    now = dt.datetime.now(ATH)
    if now < AT:
        wait = (AT - now).total_seconds()
        print(f"Αναμονή {int(wait // 60)} λεπτά, ως τις 23:59…"); sys.stdout.flush()
        time.sleep(wait)
    # ξαναδιαβάζουμε (μήπως ανέβηκαν από άλλη εκτέλεση)
    os.system("git pull -q --rebase origin main >/dev/null 2>&1")
    state = json.load(open(social.STATE, encoding="utf-8")) if os.path.exists(social.STATE) else {}
    if state.get(FLAG):
        print("Οι ευχές έχουν ήδη ανέβει."); return
    state[FLAG] = dt.datetime.now(ATH).isoformat(timespec="minutes")
    json.dump(state, open(social.STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.system('git add tools/social.json && git -c user.name="GNC" -c user.email="alamanosalex1@gmail.com" commit -q -m "Ευχές 2027: σε εξέλιξη" '
              '&& (git push -q origin HEAD:main || (git pull -q --rebase origin main && git push -q origin HEAD:main))')
    base = os.environ.get("SOCIAL_BASE") or "https://gnc.gr/social/"
    vid = VIDEO if os.path.exists(VIDEO) else None

    def both(name, vfn, ifn):
        if vid:
            try:
                print(name + " (βίντεο):", vfn()); return
            except Exception as e:
                print(name + " βίντεο σφάλμα:", e, "— ανεβαίνει η εικόνα")
        try:
            print(name + ":", ifn())
        except Exception as e:
            print(name + " σφάλμα:", e)

    src = None
    if vid:
        try:
            src = social.upload_media(vid); print("βίντεο διεύθυνση:", src)
        except Exception as e:
            print("media σφάλμα:", e)
    vsrc = vid if src else None
    if os.environ.get("IG_TOKEN"):
        def both2(name, vfn, ifn):
            if vsrc:
                try:
                    print(name + " (βίντεο):", vfn()); return
                except Exception as e:
                    print(name + " βίντεο σφάλμα:", e, "— ανεβαίνει η εικόνα")
            try:
                print(name + ":", ifn())
            except Exception as e:
                print(name + " σφάλμα:", e)
        both2("instagram", lambda: social.ig_video_url(src, CAPTION), lambda: social.publish(base + FEED, CAPTION))
        both2("story", lambda: social.ig_video_url(src, story=True), lambda: social.publish(base + STORY, story=True))
        both("facebook", lambda: fb_video(vid), lambda: fb_photo(base + FEED))
    if os.environ.get("THREADS_TOKEN"):
        try:
            if src:
                try:
                    print("threads (βίντεο):", threads_v(src)); src_ok = True
                except Exception as e:
                    print("threads βίντεο σφάλμα:", e); src_ok = False
            else:
                src_ok = False
            if not src_ok:
                print("threads:", threads(base + FEED))
        except Exception as e:
            print("threads σφάλμα:", e)
    if os.environ.get("VIBER_TOKEN"):
        try:
            print("viber:", viber())
        except Exception as e:
            print("viber σφάλμα:", e)


def fb_video(path):
    import social
    return social.fb_video(path, CAPTION.replace("📲 gnc.gr", "📲 https://gnc.gr"), "")


def fb_photo(url):
    import social, urllib.parse, urllib.request
    tok = social.page_token()
    pid = os.environ.get("FB_PAGE_ID", "1564674086724045")
    data = urllib.parse.urlencode({"url": url, "caption": CAPTION.replace("📲 gnc.gr", "📲 https://gnc.gr"), "access_token": tok}).encode()
    with urllib.request.urlopen(urllib.request.Request(f"https://graph.facebook.com/v21.0/{pid}/photos", data=data), timeout=60) as r:
        return json.load(r)


def threads(url):
    import urllib.parse, urllib.request
    tok = os.environ["THREADS_TOKEN"].strip()
    text = CAPTION.replace("📲 gnc.gr", "📲 https://gnc.gr")[:500]

    def call(u, data=None):
        req = urllib.request.Request(u, data=urllib.parse.urlencode(data).encode() if data else None)
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    c = call("https://graph.threads.net/v1.0/me/threads", {"media_type": "IMAGE", "image_url": url, "text": text, "access_token": tok})
    for _ in range(12):
        time.sleep(5)
        st = call(f"https://graph.threads.net/v1.0/{c['id']}?fields=status&access_token=" + urllib.parse.quote(tok))
        if st.get("status") == "FINISHED":
            break
    return call("https://graph.threads.net/v1.0/me/threads_publish", {"creation_id": c["id"], "access_token": tok})


def threads_v(url):
    import urllib.parse, urllib.request
    tok = os.environ["THREADS_TOKEN"].strip()
    text = CAPTION.replace("📲 gnc.gr", "📲 https://gnc.gr")[:500]

    def call(u, data=None):
        req = urllib.request.Request(u, data=urllib.parse.urlencode(data).encode() if data else None)
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    c = call("https://graph.threads.net/v1.0/me/threads", {"media_type": "VIDEO", "video_url": url, "text": text, "access_token": tok})
    for _ in range(40):
        time.sleep(6)
        st = call(f"https://graph.threads.net/v1.0/{c['id']}?fields=status,error_message&access_token=" + urllib.parse.quote(tok))
        if st.get("status") == "FINISHED":
            return call("https://graph.threads.net/v1.0/me/threads_publish", {"creation_id": c["id"], "access_token": tok})
        if st.get("status") == "ERROR":
            raise RuntimeError(st.get("error_message") or "ERROR")
    raise RuntimeError("δεν ετοιμάστηκε")


def viber():
    import viber as vb
    vb.TOKEN = os.environ["VIBER_TOKEN"].strip()
    info = vb.call("get_account_info", {})
    admins = [m for m in info.get("members", []) if m.get("role") == "superadmin"] or info.get("members", [])
    if not admins:
        raise RuntimeError("δεν βρέθηκε διαχειριστής καναλιού")
    return vb.call("post", {"from": admins[0]["id"], "type": "text", "text": VIBER})


if __name__ == "__main__":
    {"render": render, "post": post}[sys.argv[1]]()
