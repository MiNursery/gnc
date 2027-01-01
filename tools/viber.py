#!/usr/bin/env python3
"""GNC – αυτόματη δημοσίευση στο κανάλι Viber (Channels Post API).

Τρέχει μετά από κάθε ενημέρωση του news.json. Στέλνει ΜΟΝΟ 3 συνόψεις την ημέρα (08:00, 14:00, 20:00),
από ένα μήνυμα με τα 3 σημαντικότερα θέματα, και ξεχωριστά μόνο τις ΕΚΤΑΚΤΕΣ ειδήσεις (έως 2/ημέρα).
Ο κωδικός του καναλιού διαβάζεται από τη μεταβλητή VIBER_TOKEN (GitHub secret) και δεν γράφεται πουθενά.
"""
import datetime as dt, json, os, sys, urllib.request
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOKEN = os.environ.get("VIBER_TOKEN", "").strip()
API = "https://chatapi.viber.com/pa/"
STATE = os.path.join(ROOT, "tools", "viber-sent.json")
MAX_PER_RUN = 2


def call(method, body):
    req = urllib.request.Request(API + method, data=json.dumps(body).encode(),
                                 headers={"X-Viber-Auth-Token": TOKEN, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


# οι ειδήσεις ανεβαίνουν λίγο πριν τη ζυγή ώρα (π.χ. 19:45) — μετρά ως η σύνοψη της ζυγής ώρας
SLOTS = {7: "08:00", 8: "08:00", 9: "08:00", 13: "14:00", 14: "14:00", 15: "14:00", 19: "20:00", 20: "20:00", 21: "20:00"}
MAX_BRK_PER_DAY = 2


def nsrc(n):
    return len({s["n"] for s in n.get("s", [])})


IG = "📸 Ακολουθήστε μας στο Instagram: https://www.instagram.com/gnc_greece/"


def main():
    """Λιγότερες ειδοποιήσεις: 3 συνόψεις την ημέρα (08:00, 14:00, 20:00) με τα 3 σημαντικότερα νέα θέματα
    σε ΕΝΑ μήνυμα, και ξεχωριστό μήνυμα μόνο για ΕΚΤΑΚΤΗ είδηση (έως 2 την ημέρα)."""
    if not TOKEN:
        print("Viber: δεν έχει οριστεί VIBER_TOKEN — παράλειψη"); return
    now = dt.datetime.now(ZoneInfo("Europe/Athens"))
    today = now.date().isoformat()
    news = json.load(open(os.path.join(ROOT, "news.json"), encoding="utf-8"))
    sent = json.load(open(STATE, encoding="utf-8")) if os.path.exists(STATE) else {}
    ok = lambda n: (not n.get("sens") and n.get("L", {}).get("el", {}).get("title")
                    and os.path.exists(os.path.join(ROOT, "n", n["id"], "index.html")))
    brk = [n for n in news["items"] if ok(n) and n.get("brk") and ("brk:" + n["id"]) not in sent]
    brk_today = sum(1 for k, v in sent.items() if k.startswith("brk:") and v.startswith(today))
    slot = SLOTS.get(now.hour)
    slot_key = f"slot:{today} {slot}" if slot else ""
    posts = []
    if brk and brk_today < MAX_BRK_PER_DAY and 7 <= now.hour < 23:
        n = brk[0]
        L = n["L"]["el"]
        posts.append(("brk:" + n["id"], f"🔴 ΕΚΤΑΚΤΟ\n{L['title']}\n\n{L.get('sum', '')}\n\n👉 https://gnc.gr/n/{n['id']}/?utm_source=viber\n\n{IG}", [n["id"]]))
    if slot and slot_key not in sent:
        cand = [n for n in news["items"] if ok(n) and n["c"] not in ("Καιρός", "Lifestyle") and n["id"] not in sent]
        cand.sort(key=lambda n: (-(1 if n.get("lead") else 0), -nsrc(n), -n.get("h", 0)))
        top = cand[:3]
        if top:
            lines = [f"📰 GNC · Οι ειδήσεις των {slot}", ""]
            for i, n in enumerate(top, 1):
                lines += [f"{i}. {n['L']['el']['title']}", f"👉 https://gnc.gr/n/{n['id']}/?utm_source=viber", ""]
            lines.append("Όλες οι ειδήσεις και οι οπτικές: https://gnc.gr/?utm_source=viber")
            lines += ["", IG]
            posts.append((slot_key, "\n".join(lines), [n["id"] for n in top]))
    if not posts:
        print("Viber: τίποτα για αποστολή τώρα (επόμενη σύνοψη 08:00/14:00/20:00)"); return
    info = call("get_account_info", {})
    if info.get("status") == 0 and not info.get("webhook"):
        w = call("set_webhook", {"url": "https://cplqjrkonrtxvqvcpkpn.supabase.co/functions/v1/viber-webhook"})
        print("Viber: set_webhook", w.get("status"), w.get("status_message"))
        info = call("get_account_info", {})
    if info.get("status") != 0:
        print("Viber: σφάλμα get_account_info", info.get("status"), info.get("status_message")); sys.exit(1)
    admins = [m for m in info.get("members", []) if m.get("role") == "superadmin"] or info.get("members", [])
    if not admins:
        print("Viber: δεν βρέθηκε διαχειριστής καναλιού"); sys.exit(1)
    frm = admins[0]["id"]
    stamp = now.isoformat(timespec="minutes")
    for key, text, ids in posts:
        r = call("post", {"from": frm, "type": "text", "text": text[:7000]})
        if r.get("status") == 0:
            sent[key] = stamp
            for i in ids:
                sent[i] = stamp
            print("Viber: ανέβηκε", key)
        else:
            print("Viber: σφάλμα", r.get("status"), r.get("status_message"))
    cut = (now - dt.timedelta(days=7)).isoformat()
    sent = {k: v for k, v in sent.items() if v >= cut}
    json.dump(sent, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)


if __name__ == "__main__":
    main()
