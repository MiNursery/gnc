#!/usr/bin/env python3
"""GNC – κινούμενο βίντεο για τα social (Reels, Stories, Facebook).

Σκηνή 1: λογότυπο με παλμούς γύρω του, κατηγορία, ο τίτλος εμφανίζεται λέξη-λέξη
και η περίληψη γράφεται εκείνη τη στιγμή. Μένει 5 δευτερόλεπτα όταν γραφτεί όλη.
Σκηνή 2: σελίδα με το λογότυπο, τις 4 γλώσσες του site, gnc.gr και KA Group.

render(it, photo, out_path, W=1080, H=1920) -> διάρκεια σε δευτερόλεπτα
"""
import math, os, subprocess, sys, unicodedata
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "fonts") + "/"
ROOT = os.path.dirname(HERE)
NAVY = (11, 42, 91)
NAVY2 = (6, 23, 58)
RED = (200, 16, 46)
WHITE = (255, 255, 255)
MUTED = (201, 214, 238)
FPS = 30
_fc = {}


def F(name, size):
    k = (name, size)
    if k not in _fc:
        _fc[k] = ImageFont.truetype(FONTS + name, size)
    return _fc[k]


def strip_acc(t):
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")


def ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def _split_long(d, w, font, maxw):
    """Λέξη φαρδύτερη από τη γραμμή: σπάει σε κομμάτια."""
    out, cur = [], ""
    for ch in w:
        if d.textlength(cur + ch, font=font) <= maxw:
            cur += ch
        else:
            out.append(cur); cur = ch
    return out + ([cur] if cur else [])


def wrap(d, text, font, maxw):
    lines, cur = [], ""
    words = []
    for w in text.split():
        words += _split_long(d, w, font, maxw) if d.textlength(w, font=font) > maxw else [w]
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=font) <= maxw:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def fit_lines(d, text, font, maxw, n):
    """Έως n γραμμές· αν κόβεται, η τελευταία τελειώνει με «…» μέσα στο πλάτος."""
    ls = wrap(d, text, font, maxw)
    if len(ls) <= n:
        return ls
    ls = ls[:n]
    last = ls[-1]
    while last and d.textlength(last + "…", font=font) > maxw:
        last = last.rsplit(" ", 1)[0] if " " in last else last[:-1]
    ls[-1] = last.rstrip(" ,.;·:") + "…"
    return ls


def short_sum(s, n=230):
    s = (s or "").strip()
    if len(s) <= n:
        return s
    cut = s[:n]
    p = max(cut.rfind(". "), cut.rfind("; "))
    if p > n * 0.55:
        return cut[:p + 1]
    return cut.rsplit(" ", 1)[0] + "…"


def gradient(W, H):
    g = Image.new("RGB", (1, H))
    for y in range(H):
        t = y / (H - 1)
        g.putpixel((0, y), tuple(int(NAVY[i] + (NAVY2[i] - NAVY[i]) * t) for i in range(3)))
    return g.resize((W, H))


def logo(d, cx, cy, size, t, waves=True):
    """GNC + κόκκινη τελεία με κύματα που «εκπέμπουν» (όπως στο site)."""
    f = F("ArchivoBlack-Latin.ttf", size)
    tw = d.textlength("GNC", font=f)
    sig = size * 0.62
    x0 = cx - (tw + sig) / 2
    bb = d.textbbox((0, 0), "GNC", font=f)
    d.text((x0, cy - (bb[3] + bb[1]) / 2), "GNC", font=f, fill=WHITE)
    dx, dy = x0 + tw + size * 0.24, cy - size * 0.04
    r = size * 0.13
    d.ellipse([dx - r, dy - r, dx + r, dy + r], fill=RED)
    for k, rr in enumerate((size * 0.32, size * 0.52)):
        ph = 0.5 + 0.5 * math.sin(t * 5 - k * 0.9) if waves else 1
        col = tuple(int(c * (0.45 + 0.55 * ph) + NAVY[i] * (1 - (0.45 + 0.55 * ph))) for i, c in enumerate(RED))
        d.arc([dx - rr, dy - rr, dx + rr, dy + rr], -46, 46, fill=col, width=max(3, int(size * 0.075)))
    return dx, dy


def rings(base, cx, cy, t, maxr, alpha=120):
    """Παλμοί που απλώνονται γύρω από το λογότυπο."""
    ov = Image.new("RGBA", base.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    for k in range(3):
        p = ((t * 0.55) + k / 3) % 1.0
        r = 20 + p * maxr
        a = int(alpha * (1 - p) ** 1.6)
        od.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(200, 16, 46, a), width=4)
    base.alpha_composite(ov)


def cover(im, w, h, zoom=1.0, pan=0.0):
    s = max(w / im.width, h / im.height) * zoom
    nw, nh = int(im.width * s) + 1, int(im.height * s) + 1
    r = im.resize((nw, nh), Image.BILINEAR)
    l = int((nw - w) / 2 + pan * (nw - w) / 2)
    tp = (nh - h) // 2
    return r.crop((l, tp, l + w, tp + h))


SOUND = os.path.join(HERE, "sound")


def audio_args(total, sting_at=None, ding_at=None):
    """Ο ήχος μας: μουσική χαλί (με σβήσιμο στο τέλος) και το ηχητικό λογότυπο στη σελίδα τέλους.
    Επιστρέφει (inputs, filter, map) για το ffmpeg· χωρίς αρχεία, σιωπή."""
    th, st = os.path.join(SOUND, "gnc-theme.wav"), os.path.join(SOUND, "gnc-sting.wav")
    dg = os.path.join(SOUND, "gnc-ding.wav")
    if not os.path.exists(th) or not os.path.exists(st) or not os.path.exists(dg):
        try:  # ο ήχος φτιάχνεται από κώδικα (σε μισό δευτερόλεπτο), δεν αποθηκεύεται στο αποθετήριο
            subprocess.run([sys.executable, os.path.join(HERE, "gnc_sound.py")], check=True, capture_output=True, timeout=120)
        except Exception as e:
            print("ήχος σφάλμα:", e)
    if not os.path.exists(th):
        return ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"], [], ["-map", "0:v", "-map", "1:a", "-shortest"]
    fo = max(0.0, total - 1.6)
    inp = ["-stream_loop", "-1", "-i", th]
    flt = f"[1:a]atrim=0:{total:.2f},asetpts=N/SR/TB,volume=0.9,afade=t=in:d=0.3,afade=t=out:st={fo:.2f}:d=1.6[m]"
    mix, k = ["[m]"], 2
    if sting_at is not None and os.path.exists(st):
        inp += ["-i", st]
        ms = int(sting_at * 1000)
        flt += f";[{k}:a]adelay={ms}|{ms},volume=0.9[s]"; mix.append("[s]"); k += 1
    if ding_at is not None and os.path.exists(dg):
        inp += ["-i", dg]
        ms = int(ding_at * 1000)
        flt += f";[{k}:a]adelay={ms}|{ms},volume=1.0[d]"; mix.append("[d]"); k += 1
    if len(mix) > 1:
        flt += f";{''.join(mix)}amix=inputs={len(mix)}:duration=first:normalize=0,alimiter=limit=0.95[a]"
    else:
        flt += ";[m]alimiter=limit=0.95[a]"
    return inp, ["-filter_complex", flt], ["-map", "0:v", "-map", "[a]", "-t", f"{total:.2f}"]


NOTIF = {
    "el": ("τώρα", "Ακολουθήστε το GNC", "Μαθαίνετε πρώτοι κάθε είδηση, σε 4 γλώσσες · @gnc_greece"),
    "en": ("now", "Follow GNC", "Be the first to know, in 4 languages · @gnc_greece"),
    "fr": ("maintenant", "Suivez GNC", "Soyez les premiers informés, en 4 langues · @gnc_greece"),
    "es": ("ahora", "Siga a GNC", "Entérese primero de cada noticia, en 4 idiomas · @gnc_greece"),
}
NOTIF_AT, NOTIF_HOLD = 1.8, 3.4


def notif_card(lg, W, sc):
    """Ειδοποίηση σαν του κινητού (μόνο κάρτα RGBA, σχεδιάζεται μία φορά)."""
    now_t, title, body = NOTIF.get(lg, NOTIF["el"])
    mw = W - int(56 * sc)
    pad, ic = int(26 * sc), int(92 * sc)
    tf, bf, sf = F("NotoSans-Bold.ttf", int(34 * sc)), F("NotoSans-Regular.ttf", int(31 * sc)), F("NotoSans-Bold.ttf", int(25 * sc))
    tmp = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    tx = pad + ic + int(22 * sc)
    lines = fit_lines(tmp, body, bf, mw - tx - pad, 2)
    h = max(pad * 2 + ic, pad + int(30 * sc) + int(44 * sc) + len(lines) * int(40 * sc) + pad)
    sh = int(30 * sc)
    card = Image.new("RGBA", (mw + 2 * sh, h + 2 * sh), (0, 0, 0, 0))
    shadow = Image.new("RGBA", card.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle([sh, sh + int(8 * sc), sh + mw, sh + h + int(8 * sc)], radius=int(40 * sc), fill=(0, 0, 0, 110))
    card.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(int(16 * sc))))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle([sh, sh, sh + mw, sh + h], radius=int(40 * sc), fill=(246, 246, 248, 246))
    # εικονίδιο εφαρμογής
    ix, iy = sh + pad, sh + (h - ic) // 2
    d.rounded_rectangle([ix, iy, ix + ic, iy + ic], radius=int(22 * sc), fill=NAVY)
    lf = F("ArchivoBlack-Latin.ttf", int(30 * sc))
    gw = d.textlength("GNC", font=lf)
    d.text((ix + (ic - gw) / 2 - int(8 * sc), iy + ic / 2 - lf.size * 0.62), "GNC", font=lf, fill=WHITE)
    r = int(6 * sc)
    cx, cy = ix + (ic + gw) / 2 + int(3 * sc), iy + ic / 2
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=RED)
    # κείμενα
    x, y = sh + tx, sh + pad
    d.text((x, y), "GNC · GREEK NEWS CENTER", font=sf, fill=(110, 116, 128))
    d.text((sh + mw - pad - d.textlength(now_t, font=sf), y), now_t, font=sf, fill=(110, 116, 128))
    y += int(38 * sc)
    d.text((x, y), title, font=tf, fill=(20, 23, 28))
    y += int(46 * sc)
    for ln in lines:
        d.text((x, y), ln, font=bf, fill=(40, 44, 52)); y += int(40 * sc)
    return card, sh


def notif_pos(t, h):
    """Κατεβαίνει με ελαφριά αναπήδηση, μένει, ανεβαίνει."""
    a = t - NOTIF_AT
    if a < 0 or a > NOTIF_HOLD + 0.9:
        return None
    if a < 0.5:
        k = ease(a / 0.5); k = k + 0.06 * math.sin(k * math.pi)
    elif a < 0.5 + NOTIF_HOLD:
        k = 1.0
    else:
        k = 1 - ease((a - 0.5 - NOTIF_HOLD) / 0.4)
    return int(-h + (h + 0) * k)


def render(it, photo, out_path, W=1080, H=1920):
    el = it["L"]["el"]
    title = el["title"]
    summ = short_sum(el.get("sum", ""))
    import social as _s
    U = _s.ui(it)
    cat = (strip_acc(_s.cat_of(it)) if _s.lg_of(it) == "el" else _s.cat_of(it)).upper()
    k = len({s["n"] for s in it.get("s", [])})
    foot = (f"GNC 360° · {k} {U['outlets']} · {U['langs']}" if k > 1 else f"GNC 360° · {U['langs']}")
    bg = gradient(W, H).convert("RGBA")
    sc = W / 1080
    pad = int(80 * sc)
    meas = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    tf = None
    for size in (84, 76, 68, 60, 54):
        tf = F("NotoSerif-Bold.ttf", int(size * sc))
        tl = wrap(meas, title, tf, W - 2 * pad)
        if len(tl) <= 5:
            break
    tl = fit_lines(meas, title, tf, W - 2 * pad, 5)
    t_lh = int(tf.size * 1.22)
    sf = F("NotoSans-Regular.ttf", int(42 * sc))
    sl = fit_lines(meas, summ, sf, W - 2 * pad, 7)
    s_lh = int(42 * sc * 1.42)
    ph_h = int(H * 0.36) if photo is not None else 0
    logo_y = int(170 * sc) if photo is None else ph_h + int(10 * sc)
    # διάταξη: η περίληψη να μην πέφτει ποτέ πάνω στο κάτω μέρος
    lsz0 = int(120 * sc) if photo is None else int(92 * sc)
    y_title = logo_y + lsz0 // 2 + int(lsz0 * 0.62) + int(150 * sc) + int(110 * sc)
    limit = H - int(250 * sc)
    while True:
        y_sum = y_title + len(tl) * t_lh + int(30 * sc)
        room = (limit - y_sum) // s_lh
        if room >= 3 or tf.size <= int(50 * sc):
            break
        tf = F("NotoSerif-Bold.ttf", tf.size - int(6 * sc)); t_lh = int(tf.size * 1.22)
        tl = fit_lines(meas, title, tf, W - 2 * pad, 5)
    room = max(0, room)
    if len(sl) > room:
        sl = sl[:room]
        if sl:
            last = sl[-1]
            while last and meas.textlength(last + "…", font=sf) > W - 2 * pad:
                last = last.rsplit(" ", 1)[0] if " " in last else last[:-1]
            sl[-1] = last.rstrip(" ,.;·") + "…"
    # χρονισμοί
    words = title.split()
    T_TITLE = 1.3
    T_WORD = 0.11
    T_SUM = T_TITLE + len(words) * T_WORD + 0.35
    CPS = 32.0
    chars = len(" ".join(sl))
    T_SUM_END = T_SUM + chars / CPS
    T_HOLD_END = T_SUM_END + 5.0
    T_TRANS = 0.7
    T_END = T_HOLD_END + T_TRANS + 3.6
    total = T_END
    nframes = int(total * FPS)
    ka = None
    try:
        ka = Image.open(os.path.join(ROOT, "ka-group.png")).convert("RGBA")
        kh = int(58 * sc)
        ka = ka.resize((int(ka.width * kh / ka.height), kh), Image.LANCZOS)
    except Exception:
        ka = None
    ainp, aflt, amap = audio_args(total, sting_at=T_HOLD_END + 0.2, ding_at=NOTIF_AT + 0.25)
    try:
        import social as _s2
        _lg = _s2.lg_of(it)
    except Exception:
        _lg = "el"
    ncard, nsh = notif_card(_lg, W, sc)
    ffmpeg = (["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
               "-i", "-"] + ainp + aflt + amap +
              ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
               "-profile:v", "high", "-level", "4.1", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", out_path])
    proc = subprocess.Popen(ffmpeg, stdin=subprocess.PIPE)
    try:
        for fi in range(nframes):
            t = fi / FPS
            im = bg.copy()
            if t < T_HOLD_END + T_TRANS:
                # ---------- σκηνή 1 ----------
                if photo is not None:
                    z = 1.04 + 0.10 * (t / total)
                    p = cover(photo, W, ph_h, zoom=z, pan=math.sin(t * 0.25) * 0.3).convert("RGBA")
                    g = Image.new("L", (1, ph_h))
                    for y in range(ph_h):
                        g.putpixel((0, y), int(255 * max(0, min(1, (y - ph_h * 0.55) / (ph_h * 0.45)))))
                    p.paste(Image.new("RGBA", (W, ph_h), NAVY + (255,)), (0, 0), g.resize((W, ph_h)))
                    im.alpha_composite(p, (0, 0))
                d = ImageDraw.Draw(im)
                d.rectangle([0, 0, W, int(14 * sc)], fill=RED)
                lsz = int(120 * sc) if photo is None else int(92 * sc)
                cy = logo_y + lsz // 2
                a_in = ease(t / 0.8)
                rings(im, W // 2 + int(lsz * 0.95), cy, t, int(260 * sc), alpha=int(120 * a_in))
                d = ImageDraw.Draw(im)
                logo(d, W // 2, cy - int((1 - a_in) * 40 * sc), lsz, t)
                gy = cy + int(lsz * 0.62)
                gf = F("NotoSans-Bold.ttf", int(26 * sc))
                gt = "G R E E K   N E W S   C E N T E R"
                d.text((W / 2 - d.textlength(gt, font=gf) / 2, gy), gt, font=gf, fill=MUTED)
                lf = F("NotoSans-Bold.ttf", int(30 * sc))
                lt = "Ελληνικά · English · Français · Español"
                d.text((W / 2 - d.textlength(lt, font=lf) / 2, gy + int(46 * sc)), lt, font=lf, fill=WHITE)
                y = gy + int(150 * sc)
                # κατηγορία
                cf = F("NotoSans-Bold.ttf", int(34 * sc))
                while d.textlength(cat, font=cf) > W - 2 * pad - int(56 * sc) and cf.size > 18:
                    cf = F("NotoSans-Bold.ttf", cf.size - 2)
                cw = d.textlength(cat, font=cf) + int(56 * sc)
                ci = ease((t - 0.9) / 0.5)
                cx0 = pad - int((1 - ci) * (cw + pad))
                if ci > 0:
                    d.rounded_rectangle([cx0, y, cx0 + cw, y + int(66 * sc)], int(33 * sc), fill=RED)
                    d.text((cx0 + int(28 * sc), y + int(10 * sc)), cat, font=cf, fill=WHITE)
                y += int(110 * sc)
                # τίτλος λέξη-λέξη
                wi = 0
                for ln in tl:
                    x = pad
                    for w in ln.split():
                        p = ease((t - (T_TITLE + wi * T_WORD)) / 0.35)
                        if p > 0:
                            col = tuple(int(NAVY[i] + (WHITE[i] - NAVY[i]) * p) for i in range(3))
                            d.text((x, y + int((1 - p) * 26 * sc)), w, font=tf, fill=col)
                        x += d.textlength(w + " ", font=tf)
                        wi += 1
                    y += t_lh
                y += int(30 * sc)
                # περίληψη που γράφεται
                n_show = int(max(0, (t - T_SUM)) * CPS)
                left = n_show
                cur_xy = None
                for ln in sl:
                    if left <= 0:
                        break
                    part = ln[:left]
                    d.text((pad, y), part, font=sf, fill=(215, 224, 240))
                    cur_xy = (pad + d.textlength(part, font=sf), y)
                    left -= len(ln) + 1
                    y += s_lh
                if t >= T_SUM and (t < T_SUM_END or int(t * 2) % 2 == 0):
                    if cur_xy is None:
                        cur_xy = (pad, y)
                    d.rectangle([cur_xy[0] + 4, cur_xy[1] + int(8 * sc), cur_xy[0] + 4 + int(5 * sc), cur_xy[1] + int(50 * sc)], fill=RED)
                # κάτω μέρος
                fa = ease((t - T_SUM_END) / 0.6)
                ffo = F("NotoSans-Bold.ttf", int(32 * sc))
                while d.textlength(foot + "     gnc.gr", font=ffo) > W - 2 * pad and ffo.size > 18:
                    ffo = F("NotoSans-Bold.ttf", ffo.size - 2)
                if fa > 0:
                    col = tuple(int(NAVY2[i] + ((255, 107, 128)[i] - NAVY2[i]) * fa) for i in range(3))
                    d.text((pad, H - int(190 * sc)), foot, font=ffo, fill=col)
                    gw = d.textlength("gnc.gr", font=ffo)
                    d.text((W - pad - gw, H - int(190 * sc)), "gnc.gr", font=ffo, fill=tuple(int(NAVY2[i] + (WHITE[i] - NAVY2[i]) * fa) for i in range(3)))
                # γραμμή προόδου
                d.rectangle([0, H - int(8 * sc), int(W * min(1, t / T_HOLD_END)), H], fill=RED)
            if t >= T_HOLD_END:
                # ---------- σκηνή 2 (μπαίνει από κάτω) ----------
                p = ease((t - T_HOLD_END) / T_TRANS)
                end = bg.copy()
                e = ImageDraw.Draw(end)
                e.rectangle([0, 0, W, int(14 * sc)], fill=RED)
                tt = t - T_HOLD_END
                cy = int(H * 0.36)
                rings(end, W // 2 + int(200 * sc * 0.95), cy, tt, int(420 * sc), alpha=130)
                e = ImageDraw.Draw(end)
                logo(e, W // 2, cy, int(210 * sc), tt)
                gf = F("NotoSans-Bold.ttf", int(38 * sc))
                gt = "G R E E K   N E W S   C E N T E R"
                e.text((W / 2 - e.textlength(gt, font=gf) / 2, cy + int(150 * sc)), gt, font=gf, fill=MUTED)
                lf = F("NotoSans-Bold.ttf", int(56 * sc))
                for i2, lg in enumerate(("Ελληνικά", "English", "Français", "Español")):
                    a = ease((tt - 0.5 - i2 * 0.28) / 0.4)
                    if a > 0:
                        col = tuple(int(NAVY[j] + (WHITE[j] - NAVY[j]) * a) for j in range(3))
                        yy = cy + int((290 + i2 * 92) * sc) + int((1 - a) * 30 * sc)
                        e.text((W / 2 - e.textlength(lg, font=lf) / 2, yy), lg, font=lf, fill=col)
                uf = F("ArchivoBlack-Latin.ttf", int(84 * sc))
                e.text((W / 2 - e.textlength("gnc.gr", font=uf) / 2, H - int(420 * sc)), "gnc.gr", font=uf, fill=WHITE)
                sf2 = F("NotoSerif-Bold.ttf", int(40 * sc))
                sl2 = U["slogan"]
                e.text((W / 2 - e.textlength(sl2, font=sf2) / 2, H - int(300 * sc)), sl2, font=sf2, fill=(255, 107, 128))
                if ka is not None:
                    end.alpha_composite(ka, (W - pad - ka.width, H - int(120 * sc)))
                if p >= 1:
                    im = end
                else:
                    off = int(H * (1 - p))
                    im.alpha_composite(end.crop((0, 0, W, H - off)), (0, off))
            ny = notif_pos(t, ncard.height + int(190 * sc))
            if ny is not None:
                y = ny + int(190 * sc)  # κάτω από τη μπάρα/όνομα του Instagram Story, για να φαίνεται ολόκληρη
                if y + ncard.height > 0:
                    if im.mode != "RGBA":
                        im = im.convert("RGBA")
                    top = max(0, -y)
                    im.alpha_composite(ncard.crop((0, top, ncard.width, ncard.height)), (int(28 * sc) - nsh, y + top))
            proc.stdin.write(im.convert("RGB").tobytes())
    finally:
        proc.stdin.close()
        proc.wait()
    if proc.returncode != 0:
        raise RuntimeError("ffmpeg απέτυχε")
    return total


if __name__ == "__main__":
    import json, sys
    news = json.load(open(os.path.join(ROOT, "news.json"), encoding="utf-8"))
    it = next(x for x in news["items"] if x["id"] == sys.argv[1])
    ph = Image.open(sys.argv[3]).convert("RGB") if len(sys.argv) > 3 else None
    print(render(it, ph, sys.argv[2]))
