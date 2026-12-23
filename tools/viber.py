#!/usr/bin/env python3
"""GNC – αυτόματη δημοσίευση στο κανάλι Viber (Channels Post API).

Τρέχει μετά από κάθε ενημέρωση του news.json. Ανεβάζει έως 2 θέματα που δεν έχουν ανέβει ξανά:
το θέμα της ημέρας (αν είναι νέο) και το επόμενο πιο σημαντικό. Ώρες ησυχίας 23:00–07:00 Ελλάδας.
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


def main():
    if not TOKEN:
        print("Viber: δεν έχει οριστεί VIBER_TOKEN — παράλειψη"); return
    now = dt.datetime.now(ZoneInfo("Europe/Athens"))
    if now.hour >= 23 or now.hour < 7:
        print("Viber: ώρες ησυχίας — παράλειψη"); return
    news = json.load(open(os.path.join(ROOT, "news.json"), encoding="utf-8"))
    sent = json.load(open(STATE, encoding="utf-8")) if os.path.exists(STATE) else {}
    items = [n for n in news["items"] if not n.get("sens") and n.get("L", {}).get("el", {}).get("title")
             and n["c"] not in ("Καιρός",) and n["id"] not in sent
             and os.path.exists(os.path.join(ROOT, "n", n["id"], "index.html"))]
    if not items:
        print("Viber: τίποτα νέο"); return
    lead = [n for n in items if n.get("lead")]
    rest = sorted([n for n in items if not n.get("lead") and n["c"] != "Lifestyle"],
                  key=lambda n: (-len({s["n"] for s in n.get("s", [])}), -n.get("h", 0)))
    pick = (lead + rest)[:MAX_PER_RUN]
    # μόνο θέματα που καλύπτουν αρκετά μέσα, για να μη γεμίζει το κανάλι
    pick = [n for n in pick if n.get("lead") or len({s["n"] for s in n.get("s", [])}) >= 5]
    if not pick:
        print("Viber: κανένα θέμα δεν πέρασε το όριο"); return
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
    for n in pick:
        L = n["L"]["el"]
        k = len({s["n"] for s in n.get("s", [])})
        text = (f"📰 {L['title']}\n\n{L.get('sum', '')}\n\n"
                + (f"Από {k} μέσα · όλες οι οπτικές στο GNC 360°\n" if k > 1 else "")
                + f"👉 https://gnc.gr/n/{n['id']}/?utm_source=viber")
        r = call("post", {"from": frm, "type": "text", "text": text[:7000]})
        if r.get("status") == 0:
            sent[n["id"]] = now.isoformat(timespec="minutes")
            print("Viber: ανέβηκε", n["id"])
        else:
            print("Viber: σφάλμα", r.get("status"), r.get("status_message"))
    # κράτα μόνο τις τελευταίες 7 ημέρες
    cut = (now - dt.timedelta(days=7)).isoformat()
    sent = {k: v for k, v in sent.items() if v >= cut}
    json.dump(sent, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)


if __name__ == "__main__":
    main()
