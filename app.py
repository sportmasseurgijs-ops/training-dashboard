"""Training: agenda, dagadvies, herstel en voortgang op basis van intervals.icu (lokaal, Streamlit)."""
import calendar
import html
import os
from datetime import date, datetime, timedelta

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import coach as C
import detail as D
import herstel as H

st.set_page_config(page_title="Training", page_icon="◼", layout="wide")
# ---------------------------------------------------------------- toegang vanaf telefoon (pincode)
_host = (st.context.headers.get("Host") or "").split(":")[0]
if _host not in ("localhost", "127.0.0.1"):
    _pin = os.environ.get("DASHBOARD_PIN", "")
    if st.query_params.get("k") == _pin and _pin:
        st.session_state.auth = True
    if not st.session_state.get("auth"):
        st.markdown("## Training")
        code = st.text_input("Pincode", type="password", max_chars=12)
        if code and code == _pin:
            st.session_state.auth = True
            st.query_params["k"] = code
            st.rerun()
        elif code:
            st.error("Onjuiste pincode.")
        st.stop()

S = C.load_settings()
SKEY = str(sorted(S.items()))
TODAY = date.today()

# ---------------------------------------------------------------- stijl
FAM_COLOR = {"Lopen": "#2e9e6a", "Fietsen": "#2f6fdb", "Kracht": "#e08a1e", "Mobiliteit": "#8a8f98",
             "Wandelen": "#7a9e2e", "Zwemmen": "#1fa3b8", "Race": "#d9534f", "Notitie": "#8e6bbf", "Overig": "#8a8f98"}
st.markdown("""
<style>
.block-container {padding-top: 2.2rem; max-width: 1400px;}
@media (max-width: 640px) {.block-container {padding: 1rem .6rem;} .kpi .v {font-size: 1.2rem;} .dayhead {margin-top: 10px;}}
.dayhead {font-size: .8rem; font-weight: 600; text-transform: uppercase; letter-spacing: .04em; opacity: .7;
          padding: 4px 2px 6px; border-bottom: 2px solid rgba(128,128,128,.25); margin-bottom: 8px;}
.dayhead.today {opacity: 1; border-bottom-color: #2f6fdb; color: #2f6fdb;}
.card {border-left: 4px solid var(--c); background: color-mix(in srgb, var(--c) 9%, transparent);
       border-radius: 6px; padding: 6px 8px; margin-bottom: 6px; font-size: .82rem; line-height: 1.25;}
.card .t {font-weight: 600;}
.card .m {opacity: .7; font-size: .74rem; margin-top: 2px;}
.card.missed {opacity: .45; text-decoration: line-through;}
.card.extra {border-left-style: dashed;}
.badge {display: inline-block; font-size: .66rem; font-weight: 600; padding: 0 5px; border-radius: 3px;
        margin-left: 4px; background: rgba(128,128,128,.18); vertical-align: 1px;}
.badge.done {background: #2e9e6a; color: #fff;}
.badge.missed {background: #d9534f; color: #fff;}
.daysum {font-size: .72rem; opacity: .6; margin-top: 2px;}
table.month {width: 100%; border-collapse: collapse; table-layout: fixed;}
table.month th {font-size: .75rem; text-transform: uppercase; opacity: .6; padding: 4px; text-align: left;}
table.month td {vertical-align: top; height: 92px; border: 1px solid rgba(128,128,128,.2); padding: 4px 5px; font-size: .72rem;}
table.month td.other {opacity: .35;}
table.month td.today {outline: 2px solid #2f6fdb; outline-offset: -2px;}
table.month .n {font-weight: 600; font-size: .8rem; margin-bottom: 3px;}
table.month .it {border-left: 3px solid var(--c); padding-left: 4px; margin-bottom: 2px; white-space: nowrap;
                 overflow: hidden; text-overflow: ellipsis;}
.kpi {border: 1px solid rgba(128,128,128,.2); border-radius: 8px; padding: 10px 14px;}
.kpi .l {font-size: .75rem; opacity: .65; text-transform: uppercase; letter-spacing: .04em;}
.kpi .v {font-size: 1.5rem; font-weight: 650; margin-top: 2px;}
.kpi .s {font-size: .78rem; opacity: .7;}
div[class*="st-key-it-"] button {width: 100%; justify-content: flex-start; text-align: left; padding: 5px 8px;
       min-height: 0; border: 0; border-left: 4px solid var(--c, #888); border-radius: 6px; margin-bottom: 2px;
       background: color-mix(in srgb, var(--c, #888) 10%, transparent);}
div[class*="st-key-it-"] button:hover {background: color-mix(in srgb, var(--c, #888) 22%, transparent); border-left-color: var(--c);}
div[class*="st-key-it-"] button p {font-size: .8rem; line-height: 1.25; text-align: left; white-space: normal;}
div[class*="st-key-it-"] {margin-bottom: -10px;}
div[class*="st-key-it-m-"] button p {font-size: .7rem;}
div[class*="st-key-it-m-"] button {padding: 2px 5px; border-left-width: 3px;}
div[class*="st-key-it-"][class*="-Lopen-"] button {--c: #2e9e6a;}
div[class*="st-key-it-"][class*="-Fietsen-"] button {--c: #2f6fdb;}
div[class*="st-key-it-"][class*="-Kracht-"] button {--c: #e08a1e;}
div[class*="st-key-it-"][class*="-Mobiliteit-"] button {--c: #8a8f98;}
div[class*="st-key-it-"][class*="-Wandelen-"] button {--c: #7a9e2e;}
div[class*="st-key-it-"][class*="-Zwemmen-"] button {--c: #1fa3b8;}
div[class*="st-key-it-"][class*="-Race-"] button {--c: #d9534f;}
div[class*="st-key-it-"][class*="-Notitie-"] button {--c: #8e6bbf;}
div[class*="st-key-it-"][class*="-Overig-"] button {--c: #8a8f98;}
.legend span {display: inline-block; margin-right: 14px; font-size: .78rem;}
.legend i {display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 5px; vertical-align: -1px;}
</style>""", unsafe_allow_html=True)


def fam(t, cat="WORKOUT"):
    if cat and cat.startswith("RACE"):
        return "Race"
    if cat and cat != "WORKOUT":
        return "Notitie"
    t = t or ""
    if "Run" in t:
        return "Lopen"
    if "Ride" in t or t == "Cyclocross":
        return "Fietsen"
    if t == "WeightTraining":
        return "Kracht"
    if t in ("Workout", "Yoga", "Pilates"):
        return "Mobiliteit"
    if t in ("Walk", "Hike"):
        return "Wandelen"
    if "Swim" in t:
        return "Zwemmen"
    return "Overig"


def clean(n):
    return (n or "").replace(" [Plan BL]", "").strip()


def mins(sec):
    return f"{round(sec / 60)} min" if sec else ""


def esc(s):
    return html.escape(str(s))


# ---------------------------------------------------------------- data
@st.cache_data(ttl=300)
def wellness(days):
    return C.fetch_wellness(TODAY - timedelta(days=days), TODAY)


@st.cache_data(ttl=300)
def acts_range(a, b):
    return C.fetch_activities(a, b)


@st.cache_data(ttl=60)
def events_range(a, b):
    return C.fetch_events(a, b)


@st.cache_data(ttl=300, show_spinner="Dagadvies wordt opgesteld…")
def daily(day, _k):
    msg, c = C.daily_message(day, S)
    return msg, c["rec"]


@st.cache_data(ttl=300, show_spinner="Week wordt geanalyseerd…")
def weekly(ws, _k):
    return C.weekly_message(ws, S)


def agenda(a, b):
    """Dict dag -> lijst items (gepland gekoppeld aan gedaan, plus extra activiteiten en notities)."""
    ev = events_range(a, b)
    ac = acts_range(a, b)
    days = {a + timedelta(i): [] for i in range((b - a).days + 1)}
    acts_by_day = {}
    if not ac.empty:
        for _, r in ac.iterrows():
            acts_by_day.setdefault(r.start.date(), []).append(r)
    for e in sorted(ev, key=lambda e: (e["start_date_local"], e.get("category") != "NOTE")):
        d = date.fromisoformat(e["start_date_local"][:10])
        if d not in days:
            continue
        f = fam(e.get("type"), e.get("category"))
        item = {"kind": "plan", "fam": f, "name": clean(e.get("name")) or e.get("category"), "sec": e.get("moving_time") or 0,
                "load": e.get("icu_training_load"), "desc": e.get("description") or "", "id": e["id"], "cat": e.get("category"), "act": None,
                "ev": e, "day": d}
        if e.get("category") == "WORKOUT":
            pool = acts_by_day.get(d, [])
            match = next((x for x in pool if fam(x.type) == f), None)
            if match is not None:
                pool.remove(match)
                item["act"] = match
                item["status"] = "done"
            else:
                item["status"] = "missed" if d < TODAY else "planned"
        else:
            item["status"] = "note"
        days[d].append(item)
    for d, pool in acts_by_day.items():
        if d in days:
            for x in pool:
                days[d].append({"kind": "extra", "fam": fam(x.type), "name": x["name"], "sec": x.moving_time, "load": x.icu_training_load,
                                "desc": "", "id": None, "cat": "ACT", "act": x, "status": "extra", "ev": None, "day": d})
    return days


def card(it):
    c = FAM_COLOR[it["fam"]]
    cls = {"missed": "card missed", "extra": "card extra"}.get(it["status"], "card")
    badge = {"done": '<span class="badge done">gedaan</span>', "missed": '<span class="badge missed">gemist</span>',
             "extra": '<span class="badge">extra</span>'}.get(it["status"], "")
    meta = []
    if it["act"] is not None:
        a = it["act"]
        meta.append(mins(a.moving_time))
        if a.distance and a.distance > 0:
            meta.append(f"{a.distance / 1000:.1f} km")
        if pd.notna(a.get("average_heartrate")):
            meta.append(f"{a.average_heartrate:.0f} bpm")
    elif it["sec"]:
        meta.append(mins(it["sec"]))
    if it["load"]:
        meta.append(f"load {it['load']:.0f}")
    label = it["fam"] if it["status"] != "note" else "Notitie"
    return (f'<div class="{cls}" style="--c:{c}"><div class="t">{esc(it["name"])}{badge}</div>'
            f'<div class="m">{label}{" · " + " · ".join(meta) if meta else ""}</div></div>')


def item_button(it, prefix, compact=False):
    """Aanklikbaar kaartje; opent het detailvenster."""
    uid = it["id"] or (it["act"]["id"] if it["act"] is not None else id(it))
    meta = ""
    if not compact:
        if it["act"] is not None:
            meta = " · " + mins(it["act"].moving_time)
        elif it["sec"]:
            meta = " · " + mins(it["sec"])
    name = it["name"].replace("[", "(").replace("]", ")").replace("*", "")
    label = {"done": f"✓ {name}", "missed": f"~~{name}~~", "extra": f"+ {name}"}.get(it["status"], name) + meta
    if st.button(label, key=f"it-{prefix}-{it['fam']}-{uid}", width="stretch"):
        D.show(it, FAM_COLOR[it["fam"]], events_range.clear)


def legend():
    return '<div class="legend">' + "".join(f'<span><i style="background:{FAM_COLOR[k]}"></i>{k}</span>'
                                          for k in ("Lopen", "Fietsen", "Kracht", "Mobiliteit", "Race", "Notitie")) + "</div>"


def kpi(col, label, value, sub=""):
    col.markdown(f'<div class="kpi"><div class="l">{esc(label)}</div><div class="v">{esc(value)}</div><div class="s">{esc(sub)}</div></div>',
                 unsafe_allow_html=True)


# ---------------------------------------------------------------- dialog: training toevoegen
TEMPLATES = {
    "Leeg": ("", 45, "Hardlopen"),
    "Duurloop Z2": ("- 5m Z1 HR\n- 35m Z2 HR\n- 5m Z1 HR", 45, "Hardlopen"),
    "Herstelloop": ("- 25m Z1 HR", 25, "Hardlopen"),
    "Zwift Z2": ("- 60m 60-70%", 60, "Zwift rit"),
    "Zwift VO2max 5x4": ("- 12m ramp 50-75%\n\n5x\n- 4m 110-115%\n- 4m 50%\n\n- 8m 50%", 60, "Zwift rit"),
    "Zwift sweetspot 3x10": ("- 10m ramp 50-70%\n\n3x\n- 10m 88-92%\n- 4m 55%\n\n- 6m 50%", 58, "Zwift rit"),
    "Kracht": ("", 45, "Kracht"),
    "Mobiliteit en kuitroutine": ("", 20, "Mobiliteit"),
}
SPORTS = {"Hardlopen": "Run", "Zwift run": "VirtualRun", "Fietsen": "Ride", "Zwift rit": "VirtualRide",
          "Kracht": "WeightTraining", "Mobiliteit": "Workout", "Zwemmen": "Swim", "Wandelen": "Walk"}
CATS = {"WORKOUT": "Training", "NOTE": "Notitie", "RACE_A": "Wedstrijd A", "RACE_B": "Wedstrijd B",
        "SICK": "Ziek", "INJURED": "Blessure", "HOLIDAY": "Vakantie"}


@st.dialog("Toevoegen aan agenda")
def add_dialog(d0):
    cat = st.segmented_control("Soort", list(CATS), default="WORKOUT", format_func=CATS.get) or "WORKOUT"
    d = st.date_input("Datum", d0, format="DD-MM-YYYY")
    if cat == "WORKOUT":
        tpl = st.selectbox("Sjabloon", list(TEMPLATES))
        txt, dur0, sp0 = TEMPLATES[tpl]
        sport = st.selectbox("Sport", list(SPORTS), index=list(SPORTS).index(sp0))
        name = st.text_input("Naam", "" if tpl == "Leeg" else tpl)
        dur = st.number_input("Duur (min)", 5, 400, dur0, step=5)
        desc = st.text_area("Inhoud", txt, height=150, help="intervals.icu-syntax, bijv. '- 10m Z2 HR' of '5x' + stappen.")
        rep = st.number_input("Wekelijks herhalen (aantal weken)", 1, 16, 1)
    else:
        name = st.text_input("Titel")
        desc = st.text_area("Omschrijving", height=100)
        rep, dur, sport = 1, 0, None
    if st.button("Toevoegen", type="primary", width="stretch", disabled=not name):
        for i in range(rep):
            body = {"category": cat, "start_date_local": f"{d + timedelta(weeks=i)}T00:00:00", "name": name, "description": desc}
            if cat == "WORKOUT":
                body.update(type=SPORTS[sport], moving_time=int(dur * 60))
            elif cat.startswith("RACE"):
                body.update(type="Run")
            C.api("POST", "/events", json=body)
        events_range.clear()
        st.rerun()


# ---------------------------------------------------------------- header
h1, h2 = st.columns([6, 1])
h1.markdown(f"## Training\n<span style='opacity:.6'>{TODAY:%A %d %B %Y} · data uit intervals.icu</span>", unsafe_allow_html=True)
if h2.button("Verversen", width="stretch"):
    st.cache_data.clear()
    st.rerun()

T = st.tabs(["Vandaag", "Agenda", "Herstel", "Voortgang", "Instellingen"])

# ================================================================ VANDAAG
with T[0]:
    msg, rec = daily(TODAY, SKEY)
    w = wellness(14)
    row = w.iloc[-1] if not w.empty else None
    k = st.columns(6)
    _hist = C.load_predictions()
    if _hist:
        _p = _hist[-1]
        kpi(k[5], "Halve marathon", C.hms(_p["sec"])[:4] if _p["sec"] >= 3600 else C.hms(_p["sec"]),
            f"verwachting · doel 1:45 · {(date(2027, 4, 3) - TODAY).days} dagen")
    kpi(k[0], "Herstel", f"{rec['score']}/100" if rec["score"] is not None else "–", C.STATUS_LABEL[rec["status"]])
    if row is not None:
        b7 = w.iloc[-8:-1]
        hrv, rhr, sl = C._num(row.get("hrv")), C._num(row.get("restingHR")), C._num(row.get("sleepH"))
        kpi(k[1], "HRV", f"{hrv:.0f} ms" if hrv else "–", f"7d gem. {b7.hrv.mean():.0f}" if "hrv" in b7 and b7.hrv.notna().any() else "")
        kpi(k[2], "Slaap", f"{int(sl)}u{int(sl % 1 * 60):02d}" if sl else "–", f"score {row.sleepScore:.0f}" if pd.notna(row.get("sleepScore")) else "")
        kpi(k[3], "Rusthartslag", f"{rhr:.0f}" if rhr else "–", f"7d gem. {b7.restingHR.mean():.0f}" if "restingHR" in b7 and b7.restingHR.notna().any() else "")
        kpi(k[4], "Vorm (TSB)", f"{row.tsb:+.0f}", f"fitness {row.ctl:.1f}")
    st.write("")
    l, r = st.columns([3, 2], gap="large")
    with l:
        st.markdown("#### Dagadvies")
        with st.container(border=True):
            st.markdown(msg.split("\n", 1)[1] if msg.startswith("# ") else msg)
        b1, b2, _ = st.columns([1, 1, 2])
        if b1.button("Versturen", width="stretch"):
            C.save_message("dag", msg, TODAY)
            st.toast("Verstuurd via: " + (", ".join(C.send("dag", msg, TODAY, S)) or "geen kanaal ingesteld"))
        if b2.button("Archiveren", width="stretch"):
            C.save_message("dag", msg, TODAY)
            st.toast("Opgeslagen in archief")
        with st.expander("Hoe voel je je vandaag?"):
            with st.form("gevoel", border=False):
                opts = {1: "1 · goed", 2: "2", 3: "3", 4: "4 · slecht"}
                c = st.columns(3)
                vals = {}
                for i, (key, lab) in enumerate((("fatigue", "Vermoeidheid"), ("soreness", "Spierpijn"), ("stress", "Stress"),
                                                ("mood", "Stemming"), ("motivation", "Motivatie"), ("injury", "Blessure"))):
                    vals[key] = c[i % 3].select_slider(lab, [None, 1, 2, 3, 4], value=None, format_func=lambda v: "–" if v is None else opts[v])
                c1, c2 = st.columns([1, 3])
                wt = c1.number_input("Gewicht (kg)", 0.0, 250.0, 0.0, 0.1)
                cm = c2.text_input("Notitie")
                if st.form_submit_button("Opslaan", width="stretch"):
                    body = {k_: v for k_, v in vals.items() if v is not None}
                    if wt:
                        body["weight"] = wt
                    if cm:
                        body["comments"] = cm
                    C.api("PUT", f"/wellness/{TODAY}", json=body)
                    st.cache_data.clear()
                    st.rerun()
    with r:
        mon = TODAY - timedelta(days=TODAY.weekday())
        ag = agenda(mon, mon + timedelta(days=6))
        st.markdown("#### Vandaag op schema")
        items = ag[TODAY]
        if items:
            for i_ in items:
                item_button(i_, "v")
        else:
            st.caption("Rustdag.")
        tom = TODAY + timedelta(days=1)
        if tom in ag and ag[tom]:
            st.markdown("#### Morgen")
            for i_ in ag[tom]:
                item_button(i_, "t")
        st.markdown("#### Deze week")
        plan_s = sum(i["sec"] for d in ag.values() for i in d if i["kind"] == "plan" and i["cat"] == "WORKOUT")
        done_s = sum((i["act"].moving_time if i["act"] is not None else 0) for d in ag.values() for i in d)
        n_plan = sum(1 for d in ag.values() for i in d if i["kind"] == "plan" and i["cat"] == "WORKOUT")
        n_done = sum(1 for d in ag.values() for i in d if i["status"] == "done")
        st.progress(min(1.0, done_s / plan_s) if plan_s else 0.0,
                    text=f"{done_s / 3600:.1f} van {plan_s / 3600:.1f} uur · {n_done} van {n_plan} trainingen")

# ================================================================ AGENDA
with T[1]:
    if "wk" not in st.session_state:
        st.session_state.wk = TODAY - timedelta(days=TODAY.weekday())
    if "mo" not in st.session_state:
        st.session_state.mo = TODAY.replace(day=1)
    c0, c1, c2, c3, c4, _, c5 = st.columns([1.4, .5, .7, .5, 2.2, .5, 1.2])
    view = c0.segmented_control("Weergave", ["Week", "Maand"], default="Week", label_visibility="collapsed") or "Week"
    if view == "Week":
        if c1.button("‹", width="stretch"):
            st.session_state.wk -= timedelta(weeks=1)
        if c2.button("Vandaag", width="stretch"):
            st.session_state.wk = TODAY - timedelta(days=TODAY.weekday())
        if c3.button("›", width="stretch"):
            st.session_state.wk += timedelta(weeks=1)
        mon = st.session_state.wk
        wkno = (mon - date(2026, 12, 28)).days // 7 + 1
        c4.markdown(f"**{mon:%d %b} – {mon + timedelta(days=6):%d %b %Y}**" + (f" · planweek {wkno}" if 0 <= wkno <= 15 else ""))
    else:
        if c1.button("‹", width="stretch"):
            m = st.session_state.mo
            st.session_state.mo = (m - timedelta(days=1)).replace(day=1)
        if c2.button("Vandaag", width="stretch"):
            st.session_state.mo = TODAY.replace(day=1)
        if c3.button("›", width="stretch"):
            m = st.session_state.mo
            st.session_state.mo = (m + timedelta(days=32)).replace(day=1)
        c4.markdown(f"**{st.session_state.mo:%B %Y}**")
    if c5.button("+ Toevoegen", type="primary", width="stretch"):
        add_dialog(max(TODAY, st.session_state.wk) if view == "Week" else TODAY)
    st.markdown(legend(), unsafe_allow_html=True)

    if view == "Week":
        mon = st.session_state.wk
        ag = agenda(mon, mon + timedelta(days=6))
        cols = st.columns(7, gap="small")
        for i, (d, items) in enumerate(ag.items()):
            with cols[i]:
                cls = "dayhead today" if d == TODAY else "dayhead"
                tot = sum((it["act"].moving_time if it["act"] is not None else it["sec"]) for it in items if it["status"] != "missed")
                st.markdown(f'<div class="{cls}">{C.DAGEN[i]} {d:%d-%m}<div class="daysum">{mins(tot) or "rust"}</div></div>',
                            unsafe_allow_html=True)
                for it in items:
                    item_button(it, "w")
        # hele week naar horloge
        wk_ids = [it["id"] for d_, items in ag.items() if d_ >= TODAY for it in items if it["kind"] == "plan" and it["cat"] == "WORKOUT"]
        sy = C.athlete_sync()
        b1, b2 = st.columns([1, 3])
        if b1.button(f"Week naar Garmin sturen ({len(wk_ids)})", disabled=not wk_ids, width="stretch"):
            with st.spinner(f"{len(wk_ids)} workouts versturen…"):
                ok, last, errs = C.push_to_devices(wk_ids, wait=30)
            if errs:
                st.error(f"{len(errs)} workout(s) met fout: " + "; ".join(map(str, errs.values()))[:300])
            st.toast(f"Verstuurd om {C.fmt_utc(last)}. Sync je horloge via de Garmin Connect-app." if ok else "Opgeslagen; volgt bij de volgende sync-ronde.")
        b2.caption(f"Garmin-upload: {'aan' if sy['garmin'] else 'uit'} · Zwift-upload: {'aan' if sy['zwift'] else 'uit'} · "
                   f"laatste upload naar Garmin: {C.fmt_utc(sy['last'])}. Geplande workouts gaan ook automatisch mee.")
        # weektotalen
        st.divider()
        fams = {}
        for items in ag.values():
            for it in items:
                if it["cat"] in ("WORKOUT", "ACT"):
                    f = fams.setdefault(it["fam"], [0, 0])
                    if it["kind"] == "plan":
                        f[0] += it["sec"]
                    if it["act"] is not None:
                        f[1] += it["act"].moving_time
        if fams:
            tc = st.columns(len(fams) + 1)
            kpi(tc[0], "Totaal", f"{sum(v[1] for v in fams.values()) / 3600:.1f} u", f"gepland {sum(v[0] for v in fams.values()) / 3600:.1f} u")
            for j, (f, (p, dn)) in enumerate(sorted(fams.items())):
                kpi(tc[j + 1], f, f"{dn / 3600:.1f} u", f"gepland {p / 3600:.1f} u")
        st.caption("Klik op een training voor het volledige schema, je uitgevoerde cijfers en om te verplaatsen of verwijderen.")
    else:
        m = st.session_state.mo
        cal = calendar.Calendar(0).monthdatescalendar(m.year, m.month)
        ag = agenda(cal[0][0], cal[-1][-1])
        hc = st.columns(7, gap="small")
        for j, x in enumerate(C.DAGEN):
            hc[j].markdown(f'<div class="dayhead">{x}</div>', unsafe_allow_html=True)
        for week in cal:
            wc = st.columns(7, gap="small")
            for j, d in enumerate(week):
                with wc[j]:
                    style = "opacity:.35;" if d.month != m.month else ""
                    style += "color:#2f6fdb;" if d == TODAY else ""
                    st.markdown(f'<div style="font-weight:600;font-size:.8rem;{style}">{d.day}</div>', unsafe_allow_html=True)
                    for it in ag.get(d, []):
                        item_button(it, "m", compact=True)
            st.markdown('<hr style="margin:4px 0 6px;opacity:.25">', unsafe_allow_html=True)
        st.caption("Klik op een training om alles te zien.")

# ================================================================ HERSTEL
with T[2]:
    H.render(wellness, acts_range, S)

# ================================================================ VOORTGANG
with T[3]:
    sub = st.segmented_control("Onderdeel", ["Fitness", "Racevoorspelling", "Weekoverzicht", "Plan"], default="Fitness",
                               label_visibility="collapsed") or "Fitness"
    if sub == "Fitness":
        fd = st.segmented_control("Periode", [30, 90, 180, 365, 3650], default=90, key="fd",
                                  format_func=lambda d: "Alles" if d == 3650 else f"{d} dagen") or 90
        w, a = wellness(fd), acts_range(TODAY - timedelta(days=fd), TODAY)
        if not w.empty:
            last, prev = w.iloc[-1], w.iloc[-8] if len(w) > 7 else w.iloc[0]
            k = st.columns(5)
            kpi(k[0], "Fitness (CTL)", f"{last.ctl:.1f}", f"{last.ctl - prev.ctl:+.1f} in 7 dagen")
            kpi(k[1], "Vermoeidheid (ATL)", f"{last.atl:.1f}", f"{last.atl - prev.atl:+.1f} in 7 dagen")
            kpi(k[2], "Vorm (TSB)", f"{last.tsb:+.1f}")
            kpi(k[3], "Ramp rate", f"{last.get('rampRate') or 0:.1f}", "CTL-groei per week")
            eftp = next((x.get("eftp") for x in (last.get("sportInfo") or []) if x.get("type") == "Ride"), None)
            kpi(k[4], "eFTP fiets", f"{eftp:.0f} W" if eftp else "–")
            fig = go.Figure()
            fig.add_bar(x=w.date, y=w.tsb, name="Vorm (TSB)", marker_color=["#2e9e6a" if v >= 0 else "#d9534f" for v in w.tsb], opacity=0.4)
            fig.add_scatter(x=w.date, y=w.ctl, name="Fitness (CTL)", line=dict(color="#2f6fdb", width=3))
            fig.add_scatter(x=w.date, y=w.atl, name="Vermoeidheid (ATL)", line=dict(color="#e08a1e", width=2, dash="dot"))
            fig.update_layout(height=320, margin=dict(l=0, r=0, t=30, b=0), legend=dict(orientation="h", y=1.12), hovermode="x unified")
            st.plotly_chart(fig)
        if not a.empty:
            metric = st.segmented_control("Per week", ["Uren", "Load", "Km", "Aantal"], default="Uren") or "Uren"
            agg = {"Load": ("icu_training_load", "sum"), "Uren": ("moving_time", lambda x: x.sum() / 3600),
                   "Km": ("distance", lambda x: x.fillna(0).sum() / 1000), "Aantal": ("id", "count")}[metric]
            a = a.assign(fam=a.type.map(fam))
            wk = a.assign(week=a.start.dt.to_period("W").dt.start_time).groupby(["week", "fam"], as_index=False).agg(v=agg)
            f2 = go.Figure()
            for fm, g in wk.groupby("fam"):
                f2.add_bar(x=g.week, y=g.v, name=fm, marker_color=FAM_COLOR.get(fm))
            f2.update_layout(barmode="stack", height=280, margin=dict(l=0, r=0, t=20, b=0), legend=dict(orientation="h", y=-0.2))
            st.plotly_chart(f2)
            with st.expander("Alle trainingen"):
                t = a.copy()
                t["Datum"] = t.start.dt.strftime("%a %d-%m-%Y")
                t["Min"] = (t.moving_time / 60).round().astype("Int64")
                t["Km"] = (t.distance.fillna(0) / 1000).round(1)
                cols = {"Datum": "Datum", "fam": "Sport", "name": "Naam", "Min": "Min", "Km": "Km", "average_heartrate": "Gem. HR",
                        "icu_average_watts": "Watt", "icu_training_load": "Load"}
                st.dataframe(t[[c for c in cols if c in t]].rename(columns=cols), hide_index=True, width="stretch")
    elif sub == "Racevoorspelling":
        hist = C.load_predictions()
        p = hist[-1] if hist else None
        if st.button("Voorspelling nu bijwerken"):
            p = C.record_prediction()
            hist = C.load_predictions()
        if not p:
            st.info("Nog te weinig loopdata voor een voorspelling.")
        else:
            prev = hist[-2] if len(hist) > 1 else None
            k = st.columns(4)
            kpi(k[0], "Verwachte eindtijd", C.hms(p["sec"]), f"{C.pace_str(p['pace'])} · bijgewerkt {datetime.fromisoformat(p['datum']):%d-%m}")
            kpi(k[1], "Bandbreedte", f"{C.hms(p['laag'])[:4]} – {C.hms(p['hoog'])[:4]}", f"betrouwbaarheid {p['conf']}")
            kpi(k[2], "Doel 1:45:00", "binnen bereik" if p["verschil_sec"] <= 0 else f"+{C.hms(p['verschil_sec'])[2:]}",
                f"nodig: {C.pace_str(C.HM_DOEL_SEC / 21.0975)}")
            kpi(k[3], "Sinds vorige week", "–" if not prev else ("-" if p["sec"] < prev["sec"] else "+") + C.hms(abs(p["sec"] - prev["sec"]))[2:],
                "lager is sneller")
            hd = pd.DataFrame(hist)
            hd["d"] = pd.to_datetime(hd.datum)
            f = go.Figure()
            f.add_scatter(x=hd.d, y=hd.hoog / 60, line=dict(width=0), showlegend=False, hoverinfo="skip")
            f.add_scatter(x=hd.d, y=hd.laag / 60, fill="tonexty", line=dict(width=0), fillcolor="rgba(47,111,219,0.12)", name="bandbreedte")
            f.add_scatter(x=hd.d, y=hd.sec / 60, mode="lines+markers", name="verwachting", line=dict(color="#2f6fdb", width=3),
                          text=[C.hms(x) for x in hd.sec], hovertemplate="%{text}<extra></extra>")
            f.add_hline(y=105, line=dict(color="#2e9e6a", dash="dash"), annotation_text="doel 1:45")
            f.add_vline(x=pd.Timestamp("2027-04-03").timestamp() * 1000, line=dict(color="#d9534f", dash="dot"), annotation_text="Bruggenloop")
            f.update_layout(height=320, margin=dict(l=0, r=0, t=30, b=0), yaxis_title="minuten", hovermode="x unified",
                            xaxis=dict(range=[hd.d.min() - pd.Timedelta(days=3), pd.Timestamp("2027-04-10")]))
            st.plotly_chart(f)
            st.markdown(f"""**Hoe deze voorspelling werkt**
- Uit je loopjes van de laatste 6 weken haal ik de relatie tussen tempo en hartslag. Langere en recentere loopjes tellen zwaarder.
- Daarmee bereken ik je tempo bij 85% van je hartslagreserve, een gangbare intensiteit voor een halve marathon. Ik gebruik rust-HR {p['rust']:.0f} en max-HR {p['hrmax']:.0f}.
- Zolang je langste loop korter is dan 16 km, tel ik er een duurcorrectie bij op. Die is nu +{p['duurcorrectie_pct']}% (langste loop {p['langste_km']} km).
- Elke maandag wordt de voorspelling automatisch bijgewerkt in het weekoverzicht. De bandbreedte wordt smaller naarmate er meer en langere loopjes zijn.
{"- Let op: tot nu toe zijn het alleen loopbandritten. Buiten lopen geeft een betrouwbaarder tempo." if p["alleen_loopband"] else ""}
- Klopt je max-HR van {p['hrmax']:.0f} niet? Pas die dan aan in intervals.icu; dat verandert de voorspelling.""")
    elif sub == "Weekoverzicht":
        mondays = [TODAY - timedelta(days=TODAY.weekday() + 7 * i) for i in range(0, 104)]
        ws = st.selectbox("Week", mondays, index=1,
                          format_func=lambda d: f"{d:%d-%m} t/m {d + timedelta(days=6):%d-%m-%Y}" + (" (lopend)" if d == mondays[0] else ""))
        wmsg, info = weekly(ws, SKEY)
        l, r = st.columns([3, 2], gap="large")
        with l:
            with st.container(border=True):
                st.markdown(wmsg)
            if st.button("Weekoverzicht versturen"):
                C.save_message("week", wmsg, ws)
                st.toast("Verstuurd via: " + (", ".join(C.send("week", wmsg, TODAY, S)) or "geen kanaal ingesteld"))
        with r:
            cur, prev = info["cur"], info["prev"]
            comp = pd.DataFrame({"Deze week": [cur["uren"], cur["n"]], "Vorige week": [prev["uren"], prev["n"]]}, index=["Uren", "Trainingen"])
            f = go.Figure([go.Bar(name=c, x=comp.index, y=comp[c]) for c in comp])
            f.update_layout(barmode="group", height=260, margin=dict(l=0, r=0, t=30, b=0), title="Vergelijking met vorige week")
            st.plotly_chart(f)
    else:
        st.markdown(C.kv_get("plan") or "Nog geen plan opgeslagen.")

# ================================================================ INSTELLINGEN
with T[4]:
    sub = st.segmented_control("Onderdeel", ["Profiel en coach", "Berichtenarchief", "Acties"], default="Profiel en coach",
                               label_visibility="collapsed") or "Profiel en coach"
    if sub == "Profiel en coach":
        with st.form("settings", border=False):
            st.markdown("##### Profiel en doel")
            c1, c2, c3 = st.columns(3)
            S["naam"] = c1.text_input("Naam", S["naam"])
            S["doel"] = c2.text_input("Doel", S["doel"])
            dd = c3.date_input("Doeldatum", date.fromisoformat(S["doel_datum"]) if S["doel_datum"] else None, format="DD-MM-YYYY")
            S["doel_datum"] = str(dd) if dd else ""
            c1, c2, c3, c4 = st.columns(4)
            foci = ["Mix (lopen + fietsen + kracht)", "Hardlopen", "Fietsen", "Triatlon", "Kracht + conditie", "Afvallen / gezondheid"]
            S["focus"] = c1.selectbox("Focus", foci, index=foci.index(S["focus"]) if S["focus"] in foci else 0)
            S["max_uren_week"] = c2.number_input("Max uren per week", 1.0, 30.0, float(S["max_uren_week"]), 0.5)
            S["kracht_per_week"] = c3.number_input("Krachttrainingen per week", 0, 7, int(S["kracht_per_week"]))
            S["opbouw_pct"] = c4.slider("Opbouw per week (%)", 0, 20, int(S["opbouw_pct"]))
            S["trainingsdagen"] = st.multiselect("Trainingsdagen", C.DAGEN, S["trainingsdagen"])
            c1, c2, c3, c4 = st.columns(4)
            S["leeftijd"] = c1.number_input("Leeftijd", 0, 100, int(S.get("leeftijd") or 0), help="Voor de schatting van je dagelijkse verbruik")
            S["lengte_cm"] = c2.number_input("Lengte (cm)", 0, 230, int(S.get("lengte_cm") or 0))
            S["gewicht_kg"] = c3.number_input("Gewicht (kg)", 0.0, 250.0, float(S.get("gewicht_kg") or 75.0), 0.5)
            gs = ["", "Man", "Vrouw"]
            S["doelgewicht"] = c3.number_input("Doelgewicht (kg)", 0.0, 250.0, float(S.get("doelgewicht") or 0.0), 0.5)
            S["geslacht"] = c4.selectbox("Geslacht (voor BMR)", gs, index=gs.index(S.get("geslacht") or ""), format_func=lambda x: x or "–")
            c1, c2 = st.columns([1, 3])
            S["loop_intervallen"] = c1.toggle("Loopintervallen toegestaan", S.get("loop_intervallen", True))
            S["blessure_notitie"] = c2.text_input("Blessure of aandachtspunt", S.get("blessure_notitie", ""))
            st.divider()
            st.markdown("##### Berichten")
            c1, c2, c3 = st.columns(3)
            S["dag_aan"] = c1.toggle("Dagadvies", S["dag_aan"])
            S["dag_tijd"] = c1.time_input("Tijdstip", datetime.strptime(S["dag_tijd"], "%H:%M").time(), key="dt").strftime("%H:%M")
            S["week_aan"] = c2.toggle("Weekoverzicht", S["week_aan"])
            wc1, wc2 = c2.columns(2)
            S["week_dag"] = wc1.selectbox("Dag", C.DAGEN, index=C.DAGEN.index(S["week_dag"]))
            S["week_tijd"] = wc2.time_input("Tijdstip", datetime.strptime(S["week_tijd"], "%H:%M").time(), key="wt").strftime("%H:%M")
            S["kanaal_mac"] = c3.toggle("Mac-melding", S["kanaal_mac"])
            S["kanaal_intervals"] = c3.toggle("Notitie in intervals.icu (zichtbaar op telefoon)", S["kanaal_intervals"])
            st.divider()
            st.markdown("##### Coach")
            c1, c2, c3 = st.columns(3)
            S["engine"] = c1.radio("Engine", ["Regels", "Claude AI"], index=["Regels", "Claude AI"].index(S["engine"]), horizontal=True)
            models = ["claude-sonnet-5-5", "claude-opus-5-5", "claude-haiku-5-5"]
            S["claude_model"] = c1.selectbox("Claude-model", models, index=models.index(S["claude_model"]))
            S["lengte"] = c2.radio("Lengte", ["Kort", "Normaal", "Uitgebreid"], index=["Kort", "Normaal", "Uitgebreid"].index(S["lengte"]), horizontal=True)
            tones = ["Zakelijk", "Coachend", "Direct"]
            S["toon"] = c3.radio("Toon", tones, index=tones.index(S["toon"]) if S["toon"] in tones else 0, horizontal=True)
            S["toon_extra"] = st.text_input("Extra instructie voor de coach", S["toon_extra"])
            st.divider()
            st.markdown("##### Drempels herstelscore")
            c = st.columns(6)
            S["hrv_daling_pct"] = c[0].number_input("HRV-daling (%)", 1, 50, int(S["hrv_daling_pct"]))
            S["rhr_stijging"] = c[1].number_input("Rust-HR stijging", 1, 20, int(S["rhr_stijging"]))
            S["slaap_min_uren"] = c[2].number_input("Min. slaap (u)", 4.0, 10.0, float(S["slaap_min_uren"]), 0.5)
            S["tsb_oranje"] = c[3].number_input("TSB oranje", -60, 0, int(S["tsb_oranje"]))
            S["tsb_rood"] = c[4].number_input("TSB rood", -80, 0, int(S["tsb_rood"]))
            S["baseline_dagen"] = c[5].number_input("Baseline (dagen)", 3, 60, int(S["baseline_dagen"]))
            if st.form_submit_button("Opslaan", type="primary"):
                C.save_settings(S)
                done = C.install_schedule(S)
                st.cache_data.clear()
                st.toast("Opgeslagen. Automatisch: " + (", ".join(done) or "uit"))
    elif sub == "Berichtenarchief":
        msgs = {f"{d} · {'Weekoverzicht' if k_ == 'week' else 'Dagadvies'}": (k_, txt) for d, k_, txt in C.remote_messages()}
        for f in C.list_messages():  # lokaal archief (Mac) aanvullen
            d, k_ = f[:10], f[11:-3]
            label = f"{d} · {'Weekoverzicht' if k_ == 'week' else 'Plan' if k_ == 'plan' else 'Dagadvies'}"
            msgs.setdefault(label, (k_, open(os.path.join(C.MSG_DIR, f)).read()))
        if not msgs:
            st.info("Nog geen berichten.")
        else:
            flt = st.segmented_control("Filter", ["Alles", "Dag", "Week"], default="Alles", label_visibility="collapsed") or "Alles"
            keys = sorted((k_ for k_, v in msgs.items() if flt == "Alles" or v[0] == flt.lower()), reverse=True)
            l, r = st.columns([1, 3])
            pick = l.radio("Bericht", keys, label_visibility="collapsed")
            if pick:
                with r.container(border=True):
                    st.markdown(msgs[pick][1])
    else:
        c1, c2, c3 = st.columns(3)
        if c1.button("Testmelding", width="stretch"):
            st.toast("Verstuurd via: " + ", ".join(C.send("dag", "# Test\n\nTestbericht van de coach.", TODAY, {**S, "kanaal_intervals": False})))
        if c2.button("Dagadvies nu draaien en versturen", width="stretch"):
            st.markdown(C.run("daily", True))
        if c3.button("Weekoverzicht nu draaien en versturen", width="stretch"):
            st.markdown(C.run("weekly", True))
        log = os.path.join(C.HERE, "coach.log")
        if os.path.exists(log):
            st.markdown("##### Log automatische runs")
            st.code("".join(open(log).readlines()[-30:]) or "leeg")
