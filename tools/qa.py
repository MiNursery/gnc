#!/usr/bin/env python3
"""GNC ελεγκτής ποιότητας: ελέγχει news.json, headlines.json και onthisday.json
με τους ίδιους κανόνες που χρησιμοποιεί η σελίδα. Τυπώνει JSON με τα ευρήματα.
Χρήση: python3 tools/qa.py [φάκελος repo]"""
import json, re, sys, os, datetime, collections

R = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
J = lambda p: json.load(open(os.path.join(R, p), encoding="utf-8"))
PARTIES = ['ΕΛΑΣ', 'Ελληνική Λύση', 'Ελπίδα για τη Δημοκρατία', 'ΚΚΕ', 'Κόμμα Σαμαρά', 'ΜέΡΑ25', 'Νέα Αριστερά', 'ΝΔ',
           'Νίκη', 'ΠΑΣΟΚ', 'Πλεύση Ελευθερίας', 'ΣΥΡΙΖΑ', 'Συμμαχία Ελλήνων', 'Φωνή της Λογικής']
CATS = {'Ελλάδα', 'Πολιτική', 'Οικονομία', 'Κόσμος', 'Αθλητικά', 'Πολιτισμός', 'Υγεία', 'Τεχνολογία & Επιστήμη', 'Καιρός', 'Lifestyle'}
BADTXT = re.compile(r'undefined|NaN|\bnull\b|\{[nk]\}|\b1 (μέσα|πηγές|ανεξάρτητες)\b|  |\s[,.;·]|<[a-z/]')
TONE = re.compile(r'(?<![^\W\d_])(σκάνδαλο-μαμούθ|ιστορική μεταρρύθμιση|επιτυχία της κυβέρνησης|σοκ|απίστευτ\w*|ντροπή|ξεφτίλ\w*|θρίλερ|χαμός|πανικός)(?![^\W\d_])', re.I)
BADFR = re.compile(r'undefined|NaN|\bnull\b|\{[nk]\}|  |\s[,.]|<[a-z/]')

GR_CH = re.compile(r"[\u0370-\u03ff\u1f00-\u1fff]")
_MON = {"Ιανουαρ":1,"Φεβρουαρ":2,"Μαρτ":3,"Απριλ":4,"Μαΐ":5,"Μαι":5,"Ιουν":6,"Ιουλ":7,"Αυγουστ":8,"Σεπτεμβρ":9,"Οκτωβρ":10,"Νοεμβρ":11,"Δεκεμβρ":12}


def NUMS(t):
    """Οι αριθμοί ενός κειμένου, χωρίς διαχωριστικά (1.400 = 1,400 = 1 400 = 1400)· 4,5 και 4.5 ίδια."""
    t = re.sub(r"(?<=\d)[ \u00a0\u202f'](?=\d{3}\b)", "", t or "")
    # ημερομηνίες 29/12(/2026): κρατάμε ημέρα και έτος, όχι τον μήνα (οι μεταφράσεις γράφουν «December»)
    t = re.sub(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b", lambda m: m.group(1) + (" " + m.group(3) if m.group(3) else ""), t)
    out = set()
    for m in re.finditer(r"\d+(?:[.,]\d+)*", t):
        x = m.group(0)
        if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", x):
            x = re.sub(r"[.,]", "", x)
        else:
            x = x.replace(",", ".")
        x = x.lstrip("0") or "0"
        if len(x) >= 1:
            out.add(x)
    return out


def main():
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=2)))
    d = J('news.json'); I = d['items']; issues = []
    add = lambda kind, msg, id=None, sev="fix": issues.append({"kind": kind, "id": id, "msg": msg, "sev": sev})

    def tmin(t, year=now.year):
        m = re.match(r'(\d{1,2})/(\d{1,2})(?:,\s*(\d{1,2}):(\d{2}))?', t or '')
        if not m: return None
        dd, mm = int(m[1]), int(m[2]); y = year - 1 if (mm == 12 and now.month == 1) else year
        try: return datetime.datetime(y, mm, dd, int(m[3] or 12), int(m[4] or 0)).timestamp() / 60
        except ValueError: return None

    try:
        up = datetime.datetime.fromisoformat(d['updated'])
        age = (now - up).total_seconds() / 3600
        if age > (6.6 if now.hour < 7 else 2.6): add("stale", f"Το news.json ενημερώθηκε πριν από {age:.1f} ώρες", sev="alert")
    except Exception: add("stale", "Άκυρο πεδίο updated", sev="alert")

    vis = [i for i in I if not i.get('sens')]
    last = max((tmin(i.get('t')) or 0) for i in I)
    srcn = lambda i: len({s.get('n') for s in i.get('s') or []})
    # recent outlets (same rule as the page): headlines in the last 12h / 24h
    R12, R24 = {}, {}
    try:
        h = J('headlines.json'); its = h.get('items') or []
        ts = [(x, tmin((x.get('time') or '').replace(' ', ', ', 1))) for x in its]
        hl = max((t for _, t in ts if t), default=0)
        for x, t in ts:
            if not t: continue
            u = (x.get('url') or '').split('?')[0]
            if hl - t <= 24 * 60: R24.setdefault(u, x.get('src'))
            if hl - t <= 12 * 60: R12.setdefault(u, x.get('src'))
        col = datetime.datetime.fromisoformat(h['collected'])
        if (now - col).total_seconds() / 3600 > 3: add("headlines", f"Οι τίτλοι RSS είναι παλιοί ({h['collected']})", sev="alert")
    except Exception as e: add("headlines", f"headlines.json: {e}", sev="alert")
    rc = lambda i, Rm: len({Rm[(s.get('u') or '').split('?')[0]] for s in i.get('s') or [] if (s.get('u') or '').split('?')[0] in Rm})

    # structure and text
    ids = collections.Counter(i['id'] for i in I)
    for k, v in ids.items():
        if v > 1: add("dup", "Διπλό id", k)
    norm = lambda s: set(re.findall(r'[α-ωa-z0-9]{4,}', s.lower().translate(str.maketrans('άέήίόύώϊϋΐΰ', 'αεηιουωιυιυ'))))
    T = [(i['id'], norm(i['L']['el']['title'])) for i in vis]
    for a in range(len(T)):
        for b in range(a + 1, len(T)):
            x, y = T[a][1], T[b][1]
            if x and y and len(x & y) / len(x | y) >= 0.6: add("dup", f"Πιθανό διπλό θέμα με {T[b][0]}", T[a][0])
    for i in I:
        L = i.get('L', {}); el = L.get('el', {})
        if i.get('c') not in CATS: add("cat", f"Άκυρη κατηγορία {i.get('c')}", i['id'])
        if len(el.get('title', '')) > 90: add("text", "Τίτλος πάνω από 90 χαρακτήρες", i['id'])
        for f in ('title', 'sum'):
            for lg in ('el', 'en', 'fr', 'es'):
                txt = (L.get(lg) or {}).get(f) or ''
                m = (BADFR if lg == 'fr' else BADTXT).search(txt)
                if m: add("text", f"{lg}.{f}: «{txt[max(0, m.start()-25):m.end()+25]}»", i['id'])
        for f in ('title', 'sum'):
            m = TONE.search(el.get(f, ''))
            if m: add("tone", f"Πιθανός μη ουδέτερος τόνος: «{m.group(0)}» στο {f}", i['id'], "check")
        if not i.get('sens'):
            for lg in ('en', 'fr', 'es'):
                if not (L.get(lg) or {}).get('title'): add("lang", f"Λείπει μετάφραση {lg}", i['id'])
        # ---- έλεγχος μεταφράσεων (αυτόματος· ο ελεγκτής Δ κάνει τον ουσιαστικό έλεγχο) ----
        for lg in ('en', 'fr', 'es'):
            T = L.get(lg) or {}
            if not T.get('title'):
                continue
            for f in ('title', 'sum'):
                if GR_CH.search(T.get(f, '')): add("lang", f"{lg}.{f}: ελληνικά γράμματα μέσα στη μετάφραση", i['id'])
                if T.get(f, '').strip() and T.get(f, '').strip() == el.get(f, '').strip(): add("lang", f"{lg}.{f}: ίδιο με τα ελληνικά (αμετάφραστο)", i['id'])
            for f in ('facts', 'views', 'tg'):
                if len(T.get(f) or []) != len(el.get(f) or []):
                    add("lang", f"{lg}.{f}: {len(T.get(f) or [])} αντί για {len(el.get(f) or [])} (αμετάφραστα)", i['id'], "check" if i.get('brief') else "fix")
            for f in ('title', 'sum'):
                ne, nt = NUMS(el.get(f, '')), NUMS(T.get(f, ''))
                miss = ne - nt
                if miss: add("lang", f"{lg}.{f}: λείπουν/άλλαξαν αριθμοί {sorted(miss)[:4]}", i['id'], "check")
            for k, (fe, ft) in enumerate(zip(el.get('facts') or [], T.get('facts') or [])):
                miss = NUMS(fe) - NUMS(ft)
                if miss: add("lang", f"{lg}.facts[{k}]: λείπουν/άλλαξαν αριθμοί {sorted(miss)[:4]}", i['id'], "check")
            te, tt = len(el.get('sum', '')), len(T.get('sum', ''))
            if te > 60 and tt and not (0.55 <= tt / te <= 1.8): add("lang", f"{lg}.sum: ύποπτο μήκος ({tt} έναντι {te}) — κομμένη ή υπερβολική μετάφραση;", i['id'], "check")
            if len(el.get('facts') or []) < 2 or len(el.get('views') or []) < 1: add("360", "Ελλιπές GNC 360°", i['id'])
            if not all((i.get(k) or '').strip() for k in ('q', 'q2', 'q3')): add("q", "Λείπουν λέξεις φωτογραφίας", i['id'])
        if i.get('brk') and (i.get('sens') or i.get('brief')): add("brk", "brk μαζί με sens/brief", i['id'])
        for lg in ('el', 'en', 'fr', 'es'):
            yu = (L.get(lg) or {}).get('you')
            if yu is None: continue
            if i.get('sens'): add("you", "«Τι σημαίνει για εσάς» σε ευαίσθητο θέμα", i['id'])
            if not isinstance(yu, list) or not 1 <= len(yu) <= 3 or not all(isinstance(x, str) and 0 < len(x) <= 160 for x in yu):
                add("you", f"{lg}.you: πρέπει να είναι 1–3 σύντομες γραμμές", i['id'])
            else:
                for x in yu:
                    m = BADTXT.search(x) if lg != 'fr' else BADFR.search(x)
                    if m: add("text", f"{lg}.you: «{x[:60]}»", i['id'])
        if i.get('lead'): add("lead", "Χειροκίνητο θέμα της ημέρας (lead) — ισχύει μόνο τη μέρα του fs ή την ημερομηνία που γράφει (π.χ. lead:\"30/12\")", i['id'], "info")
        t = tmin(i.get('t'))
        if t and t - last > 1: add("time", "Ώρα στο μέλλον", i['id'])
        ptags = set(i.get('tags') or []) & set(PARTIES)
        exempt = bool(ptags) or 'Πανιώνιος' in (i.get('tags') or []) or i['id'].startswith('psifoforia-')
        if t and last - t > 30 * 60 and not exempt: add("old", f"Θέμα παλαιότερο των 30 ωρών ({i.get('t')})", i['id'])

    # politics balance
    k = {p: sum(p in (i.get('tags') or []) for i in vis) for p in PARTIES}
    for p, n in k.items():
        if n == 0: add("party", f"Το κόμμα «{p}» δεν έχει κανένα θέμα")
    pt = [i for i in vis if set(i.get('tags') or []) & set(PARTIES)]
    nd = sum(set(i['tags']) & set(PARTIES) == {'ΝΔ'} for i in pt)
    if pt and nd / len(pt) > 0.4: add("party", f"«Μόνο ΝΔ» {nd}/{len(pt)} > 40%")
    for who, pat in (("Τσίπρας", "Τσίπρ"), ("Βελόπουλος", "Βελόπουλ"), ("Λατινοπούλου", "Λατινοπούλ"), ("Σαμαράς", "Σαμαρ")):
        if not any(re.search(pat, i['L']['el']['title'] + " " + i['L']['el'].get('sum', '')) and (tmin(i.get('t')) or 0) >= last - 24 * 60 for i in vis):
            add("party", f"Κανένα θέμα για {who} τις τελευταίες 24 ώρες — ψάξτε αν υπάρχει νέα δήλωση/κίνηση (ενισχυμένη κάλυψη)", sev="check")
    main_ = [i for i in vis if not i.get('brief')]
    cc = collections.Counter(i['c'] for i in main_)
    if cc['Lifestyle'] < 3: add("mix", f"Lifestyle: μόνο {cc['Lifestyle']} κύρια θέματα (στόχος 3–6)")
    if cc['Καιρός'] < 1: add("mix", "Δεν υπάρχει θέμα Καιρού")
    if len([i for i in I if not i.get('brief')]) > 70: add("mix", "Πάνω από 70 κύρια θέματα")
    if not any('Πανιώνιος' in (i.get('tags') or []) for i in vis): add("mix", "Δεν υπάρχει θέμα Πανιωνίου")

    # what the home page will show (same rules as index.html)
    ok = lambda i: not i.get('sens') and i['c'] not in ('Καιρός', 'Lifestyle') and (i['c'] != 'Κόσμος' or i.get('brk') or (i.get('h') or 0) >= 90)
    day = None; pool = []
    td = now.strftime("%d/%m")
    forced = [i for i in vis if not i.get('sens') and i['c'] != 'Καιρός' and (tmin(i.get('t')) or 0) >= last - 12 * 60
              and (i.get('lead') == td or (i.get('lead') in (1, True) and i.get('fs') == td))]
    if forced: day = forced[0]; pool = [day]
    for win in (() if day else (6 * 60, 12 * 60, 24 * 60)):
        c = [i for i in vis if ok(i) and (tmin(i.get('t')) or 0) >= last - win]
        if c:
            c.sort(key=lambda i: (-rc(i, R12), -i.get('h', 0))); t = c[0]; pool = []
            if t.get('brk'): pool = [t]
            else:
                seen = set()
                for i in c[:8]:
                    if len(pool) >= 3: break
                    if i is not t and rc(i, R12) < max(4, rc(t, R12) * 0.35): continue
                    k = re.split(r'[:–—]', i['L']['el']['title'])[0].strip().lower()
                    if k in seen: continue
                    seen.add(k); pool.append(i)
            day = pool[(now.hour // 2) % len(pool)]
            break
    th = sorted([i for i in vis if i is not day and not i.get('brief') and not i.get('pin') and (tmin(i.get('t')) or 0) >= last - 24 * 60 and rc(i, R24) > 0],
                key=lambda i: (-rc(i, R24), -i.get('h', 0)))[:5]
    bl = [i for i in vis if i is not day and not i.get('pin') and i['c'] not in ('Καιρός', 'Lifestyle') and (tmin(i.get('t')) or 0) >= last - 12 * 60 and 1 <= srcn(i) <= 3 and i.get('h', 0) >= 20]
    bl.sort(key=lambda i: (bool(i.get('brief')), -i.get('h', 0)))
    home = {"day": day and [day['id'], day['L']['el']['title'], rc(day, R12)],
            "day_rotation": [[i['id'], rc(i, R12)] for i in (pool if day else [])],
            "thermo": [[i['id'], rc(i, R24)] for i in th],
            "blind": bl and [bl[0]['id'], bl[0]['L']['el']['title'], srcn(bl[0])]}
    for i in (pool if day and not forced else []):
        if rc(i, R12) == 0: add("home", "Θέμα της ημέρας (εναλλαγή) χωρίς κανένα μέσο τις τελευταίες 12 ώρες", i['id'])
    if len(th) < 3: add("home", "Το θερμόμετρο έχει λιγότερα από 3 θέματα")

    # on this day
    try:
        o = J('onthisday.json'); today = now.strftime('%m-%d')
        if o.get('date') != today and (o.get('next') or {}).get('date') != today:
            add("otd", f"«Σαν σήμερα» για {o.get('date')} αντί για {today}", sev="alert")
        if len(o.get('items') or []) < 5: add("otd", "«Σαν σήμερα» με λιγότερα από 5 γεγονότα")
    except Exception as e: add("otd", f"onthisday.json: {e}", sev="alert")

    print(json.dumps({"at": now.isoformat(timespec='minutes'), "items": len(I), "main": len(main_), "parties": k,
                      "home": home, "issues": issues}, ensure_ascii=False, indent=1))

main()
