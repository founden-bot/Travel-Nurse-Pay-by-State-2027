#!/usr/bin/env python3
"""Rebuilds the public list of travel nurse pay in the US from the file NursingJobs.Now publishes: README.md, the same figures as
data, and one row per figure and day in data/history.csv, so the list keeps how pay moved. Standard library only.

    LIST=travel python3 update.py

Every figure comes from that file (https://nursingjobs.now/travel-nurse-pay.json), which holds what /travel-nurse-pay shows. This
script only lays them out, and writes nothing when the file looks broken.

WHY A LIST (29 Dec 2026): asked for travel nurse pay by state in 2027, the web search an AI assistant uses found nothing current and
answered with October's figures, and its index held four of our lists on GitHub and three pages of our own site.
"""
import csv
import datetime as dt
import io
import json
import os
import re
import sys
import urllib.request

SOURCE = os.environ.get("SOURCE", "https://nursingjobs.now/travel-nurse-pay.json")
SITE = "https://nursingjobs.now"
OWNER = "founden-bot"
ROOT = os.environ.get("ROOT", os.path.dirname(os.path.abspath(__file__)))
LISTS = {"travel": {"repo": "Travel-Nurse-Pay-by-State-2027", "title": "Travel Nurse Pay by State and Specialty, 2027", "tag": "utm_source=github&utm_medium=travel-nurse-pay-list"}}
FEWEST = 5000     # fewer open assignments than this is a broken file, not a list
AGENCY = 300      # an agency is listed from this many open assignments
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
STATES = dict(p.split(":") for p in ("AL:Alabama,AK:Alaska,AZ:Arizona,AR:Arkansas,CA:California,CO:Colorado,CT:Connecticut,DE:Delaware,DC:District of Columbia,FL:Florida,GA:Georgia,HI:Hawaii,ID:Idaho,IL:Illinois,IN:Indiana,IA:Iowa,KS:Kansas,KY:Kentucky,LA:Louisiana,ME:Maine,MD:Maryland,MA:Massachusetts,MI:Michigan,MN:Minnesota,MS:Mississippi,MO:Missouri,MT:Montana,NE:Nebraska,NV:Nevada,NH:New Hampshire,NJ:New Jersey,NM:New Mexico,NY:New York,NC:North Carolina,ND:North Dakota,OH:Ohio,OK:Oklahoma,OR:Oregon,PA:Pennsylvania,RI:Rhode Island,SC:South Carolina,SD:South Dakota,TN:Tennessee,TX:Texas,UT:Utah,VT:Vermont,VA:Virginia,WA:Washington,WV:West Virginia,WI:Wisconsin,WY:Wyoming").split(","))
HEAD = ["date", "group", "name", "median_weekly", "p25_weekly", "p75_weekly", "open_assignments", "agencies"]


def text(value):
    return re.sub(r"\s+", " ", str(value or "")).replace("|", ", ").replace("[", "(").replace("]", ")").replace("<", "").replace(">", "").strip()


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def usd(n):
    return f"${n + 1e-9:,.0f}"


def main():
    me = LISTS["travel"]
    link = lambda path: f"{SITE}{path}?{me['tag']}"
    if SOURCE.startswith("http"):
        req = urllib.request.Request(SOURCE, headers={"User-Agent": "nursingjobsnow-public-list/1.0", "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=90) as r:
            doc = json.load(r)
    else:
        with open(SOURCE) as f:
            doc = json.load(f)
    nurses = doc["nurses"]
    if nurses["jobs"] < FEWEST or not nurses["median"]:
        sys.exit(f"{nurses['jobs']} assignments read: keeping the last list")
    # One agency's pay is no market's figure (the file's own `market`).
    known = lambda rows: sorted((r for r in rows if r["median"] and r["market"]), key=lambda r: -r["median"])
    states = [{**s, "name": STATES[s["code"]]} for s in known(doc["states"]) if s["code"] in STATES]
    work = known(doc["specialties"])
    agencies = sorted((a for a in doc["agencies"] if a["median"] and a["jobs"] >= AGENCY), key=lambda a: -a["jobs"])
    if len(states) < 30:
        sys.exit(f"{len(states)} states read: keeping the last list")
    day = doc["measured_at"][:10]
    read = f"{MONTHS[int(day[5:7]) - 1]} {int(day[8:10])}, {day[:4]}"

    # The history first: a day already in it is written again, never twice.
    kept, path = [], os.path.join(ROOT, "data", "history.csv")
    if os.path.exists(path):
        with open(path, newline="") as f:
            kept = [r for r in csv.DictReader(f) if r["date"] != day]
    today = [{"date": day, "group": g, "name": n, "median_weekly": r["median"], "p25_weekly": r["p25"], "p75_weekly": r["p75"], "open_assignments": r["jobs"], "agencies": r["employers"]}
             for g, n, r in [("all", "All travel nurses", nurses), *(("state", s["name"], s) for s in states), *(("specialty", text(w["name"]), w) for w in work)]]
    # Four weeks back, once the history reaches that far.
    before = (dt.date.fromisoformat(day) - dt.timedelta(days=28)).isoformat()
    then_day = max((r["date"] for r in kept if r["date"] <= before), default=None)
    then = {(r["group"], r["name"]): float(r["median_weekly"]) for r in kept if r["date"] == then_day}
    moved = lambda g, n, r: f" {usd(r['median'])[0]}{r['median'] - then[(g, n)]:+,.0f}".replace("$+", "+$").replace("$-", "-$") if (g, n) in then else ""

    def table(first, rows):
        out = [f"| {first} | Middle pay, a week | Half pay between | Open now | Agencies |" + (" In 4 weeks |" if then else ""), "|---|---|---|---|---|" + ("---|" if then else "")]
        for name, g, n, r in rows:
            out.append(f"| {name} | **{usd(r['median'])}** | {usd(r['p25'])} to {usd(r['p75'])} | {r['jobs']:,} | {r['employers']} |" + (f"{moved(g, n, r)} |" if then else ""))
        return out

    top, low = states[:3], states[-1]
    by = {w["slug"]: w for w in work}
    low_first = lambda n: n if n[1:2].isupper() else n[:1].lower() + n[1:]
    say = [f"{low_first(text(by[s]['name']))}s {usd(by[s]['median'])}" for s in ("cath-lab-nurse", "or-nurse", "labor-and-delivery-nurse", "icu-nurse", "er-nurse", "telemetry-nurse", "med-surg-nurse") if s in by]
    lines = [
        f"**An open travel nurse assignment in the US pays {usd(nurses['median'])} a week in the middle, and half pay between {usd(nurses['p25'])} and {usd(nurses['p75'])}. Read {read} from {nurses['jobs']:,} open assignments at {nurses['employers']} staffing agencies. Updated every day.**", "",
        f"- **Pays most:** {top[0]['name']} ({usd(top[0]['median'])}), {top[1]['name']} ({usd(top[1]['median'])}) and {top[2]['name']} ({usd(top[2]['median'])}). **Least:** {low['name']} ({usd(low['median'])}).",
        f"- **By specialty:** {', '.join(say)}." if say else "",
        "- **What a weekly figure is:** the gross an agency posts, taxable hourly pay plus money for housing and meals. That money is tax-free only for a nurse who keeps a home elsewhere and pays for it.", "",
        f"[Pay and open assignments by state on NursingJobs.Now]({link('/travel-nurse-pay')}) · [Is this offer fair? Check it against its state and specialty]({link('/travel-nurse-offer-check')})", "",
        f"**Looking for the contracts themselves?** [Travel nurse jobs by state, specialty, agency and start month](https://github.com/{OWNER}/Travel-Nurse-Jobs-2027), read every day.", "",
        "Jump to: [by state](#by-state), [by specialty](#by-specialty), [by agency](#by-agency), [data](#the-data)", "",
        "## By state", "", "Registered and practical nurses, every specialty together. Middle pay is the median: half of the assignments pay more, half pay less. Each state opens its own page, with its cities and specialties.", "",
        *table("State", [(f"[{s['name']}]({link('/travel-nurse-pay/' + slug(s['name']))})", "state", s["name"], s) for s in states]), "",
        "## By specialty", "",
        *table("Specialty", [(text(w["name"]), "specialty", text(w["name"]), w) for w in work]), "",
        "## By agency", "",
        f"The agencies with {AGENCY} or more open assignments. A higher middle can come from a different mix of states and specialties, so compare offers for the same job.", "",
        "| Agency | Open now | Middle pay, a week |", "|---|---|---|",
        *[f"| [{text(a['name'])}]({link('/employers/' + a['slug'])}) | {a['jobs']:,} | {usd(a['median'])} |" for a in agencies], "",
        "## Before you take an offer", "",
        f"- [What the housing and meal money can be, by place]({link('/travel-nurse-stipends')})",
        f"- [Do you have a tax home?]({link('/travel-nurse-tax-home-calculator')})",
        f"- [Travel nurse agencies compared]({link('/travel-nurse-agencies')})",
        f"- [Strike nurse jobs]({link('/strike-nurse-jobs')})", "",
        "## The data", "",
        "Every night NursingJobs.Now reads the travel assignments staffing agencies have open and takes the weekly pay each one states. A job posted many times at one rate counts once. A row is shown when at least three agencies stand behind it.", "",
        "- [data/pay-by-state.csv](data/pay-by-state.csv) and [data/pay-by-specialty.csv](data/pay-by-specialty.csv): the figures above.",
        "- [data/history.csv](data/history.csv): every day's figures since December 29, 2026.", "",
        f"Free to use with credit to [NursingJobs.Now]({link('/travel-nurse-pay')}) (CC BY 4.0). New graduate, or looking for a staff job? See [new grad nurse jobs](https://github.com/{OWNER}/2027-New-Grad-Nurse-Jobs) and [nurse hiring events](https://github.com/{OWNER}/Nurse-Hiring-Events).",
    ]
    lines = [l for i, l in enumerate(lines) if l or i == 0 or lines[i - 1]]

    def rows_csv(head, rows):
        f = io.StringIO()
        w = csv.DictWriter(f, head, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
        return f.getvalue()

    base = f"https://{OWNER}.github.io/{me['repo']}/"
    written = {
        "README.md": "\n".join([f"# {me['title']}", "", *lines, ""]),
        "data/history.csv": rows_csv(HEAD, [*kept, *today]),
        "data/pay-by-state.csv": rows_csv(HEAD, [r for r in today if r["group"] == "state"]),
        "data/pay-by-specialty.csv": rows_csv(HEAD, [r for r in today if r["group"] == "specialty"]),
        "data/pages.txt": base + "\n",
    }
    for path, body in written.items():
        full = os.path.join(ROOT, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(body)
    days = len({r["date"] for r in kept}) + 1
    print(f"{nurses['jobs']} assignments, {len(states)} states, {len(work)} specialties, {len(agencies)} agencies, history: {days} day(s)")


if __name__ == "__main__":
    main()
