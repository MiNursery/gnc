#!/usr/bin/env python3
"""GNC – ο ήχος μας (πρωτότυπη σύνθεση, φτιαγμένη από κώδικα: δεν ανήκει σε κανέναν άλλο).

  tools/sound/gnc-theme.wav   μουσική χαλί ~26 δευτ. (118 BPM, Ρε ελάσσονα, ρυθμός «ειδήσεων»)
  tools/sound/gnc-sting.wav   το ηχητικό μας λογότυπο: 3 νότες-«παλμοί» όπως τα κύματα του λογότυπου

python tools/gnc_sound.py
"""
import os, wave
import numpy as np

SR = 44100
BPM = 118
BEAT = 60 / BPM
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sound")
rng = np.random.default_rng(2027)


def n2f(n):  # MIDI -> Hz
    return 440.0 * 2 ** ((n - 69) / 12)


def env(n, a=0.005, d=0.2, s=0.0, r=0.05, length=None):
    length = length or n
    t = np.arange(n) / SR
    e = np.ones(n)
    ai = int(a * SR)
    if ai:
        e[:ai] = np.linspace(0, 1, ai)
    dec = np.exp(-np.maximum(0, t - a) / max(d, 1e-4))
    e = e * (s + (1 - s) * dec) if s < 1 else e
    ri = int(r * SR)
    if ri and ri < n:
        e[-ri:] *= np.linspace(1, 0, ri)
    return e


def saw(f, n, detune=0.0):
    t = np.arange(n) / SR
    out = np.zeros(n)
    for d in ((-detune, 0, detune) if detune else (0,)):
        ph = (t * f * (1 + d)) % 1.0
        out += 2 * ph - 1
    return out / (3 if detune else 1)


def lowpass(x, cut):
    a = np.exp(-2 * np.pi * cut / SR)
    y = np.zeros_like(x)
    acc = 0.0
    for i in range(len(x)):  # απλό φίλτρο 1ης τάξης
        acc = (1 - a) * x[i] + a * acc
        y[i] = acc
    return y


def lp_fast(x, cut, passes=2):
    # γρήγορο φίλτρο με συνέλιξη (εκθετικός πυρήνας)
    k = int(SR / (2 * np.pi * cut) * 4) + 1
    ker = np.exp(-np.arange(k) * 2 * np.pi * cut / SR)
    ker /= ker.sum()
    for _ in range(passes):
        x = np.convolve(x, ker)[:len(x)]
    return x


def kick(n=int(0.42 * SR)):
    t = np.arange(n) / SR
    f = 45 + 95 * np.exp(-t * 28)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) * np.exp(-t * 7.5) * 0.62


def hat(n=int(0.07 * SR)):
    x = rng.standard_normal(n)
    x = x - lp_fast(x, 6000, 1)
    return x * np.exp(-np.arange(n) / SR * 70) * 0.10


def clap(n=int(0.22 * SR)):
    x = rng.standard_normal(n)
    x = lp_fast(x, 3500, 1) - lp_fast(x, 900, 1)
    e = np.exp(-np.arange(n) / SR * 18)
    for off in (0.0, 0.011, 0.022):
        i = int(off * SR)
        e[i:i + 80] += 0.6
    return x * e * 0.30


def pluck(f, n):
    t = np.arange(n) / SR
    x = (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(4 * np.pi * f * t) + 0.12 * np.sin(6 * np.pi * f * t))
    return x * np.exp(-t * 9) * 0.22


def bell(f, n):
    t = np.arange(n) / SR
    x = np.zeros(n)
    for m, a, dcy in ((1, 1.0, 2.2), (2.01, 0.45, 3.2), (3.0, 0.22, 4.5), (4.2, 0.12, 6)):
        x += a * np.sin(2 * np.pi * f * m * t) * np.exp(-t * dcy)
    att = min(n, int(0.004 * SR))
    x[:att] *= np.linspace(0, 1, att)
    return x * 0.33


def place(buf, x, t):
    i = int(t * SR)
    if i >= len(buf):
        return
    j = min(len(buf), i + len(x))
    buf[i:j] += x[:j - i]


def whoosh(n=int(0.9 * SR)):
    x = rng.standard_normal(n)
    t = np.linspace(0, 1, n)
    lo = lp_fast(x, 400, 1)
    hi = lp_fast(x, 4000, 1)
    y = (lo * (1 - t) + hi * t) * np.sin(np.pi * t) ** 2
    return y * 0.25


def sting():
    """Ηχητικό λογότυπο: Ρε–Λα–Ρε (ψηλά) σαν τρία «κύματα», με λίγη ηχώ."""
    n = int(2.6 * SR)
    b = np.zeros(n)
    for k, (note, tt) in enumerate(((74, 0.0), (81, 0.16), (86, 0.32))):
        place(b, bell(n2f(note), int(2.0 * SR)) * (0.9 + 0.1 * k), tt)
    place(b, bell(n2f(62), int(2.2 * SR)) * 0.5, 0.32)  # βάση
    echo = np.zeros_like(b)
    d = int(0.21 * SR)
    echo[d:] = b[:-d] * 0.32
    echo[2 * d:] += b[:-2 * d] * 0.12
    return b + echo


def theme(seconds=26.0):
    n = int(seconds * SR)
    L = np.zeros(n)
    R = np.zeros(n)
    bar = 4 * BEAT
    # Dm – Bb – F – C (i–VI–III–VII)
    chords = [(62, 65, 69), (58, 62, 65), (65, 69, 72), (60, 64, 67)]
    roots = [38, 34, 41, 36]
    nbars = int(seconds / bar) + 1
    place(L, whoosh(), 0.0); place(R, whoosh()[::-1] * 0.6, 0.0)
    for b in range(nbars):
        t0 = b * bar
        ch = chords[b % 4]
        # pad (στερεοφωνικό, απαλό)
        pn = int(bar * SR) + int(0.3 * SR)
        pad = sum(saw(n2f(m), pn, detune=0.004) for m in ch) / 3
        pad = lp_fast(pad, 1600) * env(pn, a=0.25, d=9, s=1.0, r=0.3) * 0.17
        place(L, pad, t0); place(R, pad * 0.9, t0 + 0.012)
        # μπάσο σε όγδοα
        for k in range(8):
            bn = int(BEAT / 2 * SR * 0.9)
            bs = lp_fast(saw(n2f(roots[b % 4] + (12 if k in (3, 7) else 0)), bn), 520) * env(bn, a=0.003, d=0.16, s=0.25, r=0.02)
            place(L, bs * 0.42, t0 + k * BEAT / 2); place(R, bs * 0.42, t0 + k * BEAT / 2)
        # arpeggio σε δέκατα έκτα (από το 2ο μέτρο)
        if b >= 1:
            seq = [ch[0] + 12, ch[1] + 12, ch[2] + 12, ch[1] + 24, ch[2] + 12, ch[0] + 24, ch[1] + 12, ch[2] + 24]
            for k in range(16):
                pn2 = int(0.25 * SR)
                p = pluck(n2f(seq[k % 8]), pn2) * (1.0 if k % 4 == 0 else 0.7)
                pan = 0.5 + 0.35 * np.sin(k * 0.8)
                place(L, p * (1 - pan) * 2.3, t0 + k * BEAT / 4); place(R, p * pan * 2.3, t0 + k * BEAT / 4)
        # τύμπανα (από το 2ο μέτρο)
        if b >= 1:
            for k in range(4):
                place(L, kick(), t0 + k * BEAT); place(R, kick(), t0 + k * BEAT)
                h = hat()
                place(L, h * 0.8, t0 + k * BEAT + BEAT / 2); place(R, h, t0 + k * BEAT + BEAT / 2)
                if k in (1, 3):
                    c = clap()
                    place(L, c, t0 + k * BEAT); place(R, c * 0.9, t0 + k * BEAT + 0.006)
            if b % 4 == 3:  # γέμισμα στο τέλος της φράσης
                for k in range(4):
                    place(L, hat() * 1.2, t0 + 3 * BEAT + k * BEAT / 4); place(R, hat() * 1.2, t0 + 3 * BEAT + k * BEAT / 4)
    # το «μοτίβο» μας: οι 3 νότες του λογότυπου, κάθε 2 μέτρα από το 3ο (δίνει ταυτότητα)
    for b in range(2, nbars, 2):
        t0 = b * bar
        top = chords[b % 4][0] + 12
        for k, (nn, tt) in enumerate(((top, 0.0), (top + 7, BEAT / 2), (top + 12, BEAT))):
            x = bell(n2f(nn), int(1.2 * SR)) * 0.55
            place(L, x * (0.8 if k == 1 else 1.0), t0 + tt); place(R, x * (1.0 if k == 1 else 0.8), t0 + tt + 0.008)
    # ηχητικό λογότυπο στην αρχή
    s = sting() * 0.8
    place(L, s, 0.15); place(R, s, 0.15)
    mix = np.stack([L, R], axis=1)
    mix = np.tanh(mix * 1.4) / np.tanh(1.4)  # ήπιο «γέμισμα»
    mix /= max(1e-9, np.abs(mix).max()) / 0.89
    return mix


def ding():
    """Ο ήχος ειδοποίησης του GNC: δύο καθαρές νότες-καμπανάκι (Ρε–Λα), σύντομες και απαλές."""
    n = int(0.75 * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for f0, st, amp in ((1174.66, 0.0, 0.55), (1760.0, 0.12, 0.45)):
        i = int(st * SR)
        tt = t[: n - i]
        e = np.exp(-tt / 0.22) * np.minimum(1, tt / 0.004)
        out[i:] += amp * e * (np.sin(2 * np.pi * f0 * tt) + 0.25 * np.sin(2 * np.pi * f0 * 2.01 * tt) + 0.08 * np.sin(2 * np.pi * f0 * 3.02 * tt))
    return out / np.abs(out).max() * 0.7


def save(path, x):
    x = np.clip(x, -1, 1)
    if x.ndim == 1:
        x = np.stack([x, x], axis=1)
    pcm = (x * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(pcm.tobytes())


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    save(os.path.join(OUT, "gnc-theme.wav"), theme())
    st = sting()
    st = st / np.abs(st).max() * 0.85
    save(os.path.join(OUT, "gnc-sting.wav"), st)
    save(os.path.join(OUT, "gnc-ding.wav"), ding())
    print("έτοιμα:", os.listdir(OUT))
