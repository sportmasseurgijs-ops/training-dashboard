"""Coach-logica: data ophalen, herstelscore, dagbericht, weekbericht, versturen.

CLI:  .venv/bin/python coach.py daily  [--send]
      .venv/bin/python coach.py weekly [--send]
"""
import json
import os
import shutil
import subprocess
import sys
from datetime import date, datetime, timedelta

import pandas as pd
import requests

os.environ["TZ"] = "Europe/Amsterdam"
import time as _time  # noqa: E402
_time.tzset()

HERE = os.path.dirname(os.path.abspath(__file__))
MSG_DIR = os.path.join(HERE, "berichten")
SETTINGS_PATH = os.path.join(HERE, "settings.json")


# ---------------------------------------------------------------- config
def _load_env():
    p = os.path.join(HERE, ".env")
    if os.path.exists(p):
        for line in open(p):
            if "=" in line and not line.startswith("#"):
                k, v = line.strip().split("=", 1)
                os.environ.setdefault(k, v)


_load_env()
ATHLETE = os.environ["INTERVALS_ATHLETE_ID"]
AUTH = ("API_KEY", os.environ["INTERVALS_API_KEY"])
BASE = f"https://intervals.icu/api/v1/athlete/{ATHLETE}"

DEFAULTS = {
    # profiel & doel
    "naam": "Gijs",
    "doel": "Fitter worden en conditie opbouwen",
    "doel_datum": "",
    "focus": "Mix (lopen + fietsen + kracht)",
    "trainingsdagen": ["ma", "di", "do", "za", "zo"],
    "max_uren_week": 6.0,
    "kracht_per_week": 2,
    "opbouw_pct": 8,  # gewenste wekelijkse groei trainingsbelasting
    "loop_intervallen": False,  # bij False adviseert de coach intensiteit alleen op de fiets
    "blessure_notitie": "",
    # berichten
    "dag_aan": True, "dag_tijd": "07:30",
    "week_aan": True, "week_dag": "ma", "week_tijd": "08:00",
    "kanaal_mac": True, "kanaal_intervals": False,
    "engine": "Regels",  # of "Claude AI"
    "claude_model": "claude-sonnet-5-5",
    "lengte": "Normaal",  # Kort / Normaal / Uitgebreid
    "toon": "Zakelijk",  # Zakelijk / Coachend / Direct
    "toon_extra": "",
    # drempels
    "hrv_daling_pct": 10, "rhr_stijging": 5, "slaap_min_uren": 7.0,
    "tsb_oranje": -15, "tsb_rood": -25, "baseline_dagen": 7,
}

DAGEN = ["ma", "di", "wo", "do", "vr", "za", "zo"]
DAG_LANG = ["maandag", "dinsdag", "woensdag", "donderdag", "vrijdag", "zaterdag", "zondag"]
SPORT_NL = {"Run": "Hardlopen", "VirtualRun": "Zwift run", "TrailRun": "Trail", "Ride": "Fietsen",
            "VirtualRide": "Zwift rit", "GravelRide": "Gravel", "MountainBikeRide": "MTB",
            "WeightTraining": "Kracht", "Swim": "Zwemmen", "Walk": "Wandelen", "Hike": "Hiken",
            "Yoga": "Yoga", "Workout": "Overig"}

# Alle wellness-velden die intervals.icu kent (label, eenheid, hoger_is_beter)
WELLNESS_FIELDS = {
    "hrv": ("HRV (rMSSD)", "ms", True), "hrvSDNN": ("HRV SDNN", "ms", True),
    "restingHR": ("Rusthartslag", "bpm", False), "avgSleepingHR": ("Hartslag tijdens slaap", "bpm", False),
    "sleepSecs": ("Slaapduur", "u", True), "sleepScore": ("Slaapscore", "", True),
    "sleepQuality": ("Slaapkwaliteit (1=top, 4=slecht)", "", False),
    "readiness": ("Readiness", "", True), "spO2": ("SpO2", "%", True),
    "respiration": ("Ademhaling", "/min", None), "weight": ("Gewicht", "kg", None),
    "bodyFat": ("Vetpercentage", "%", None), "vo2max": ("VO2max", "", True),
    "steps": ("Stappen", "", True), "floorsClimbed": ("Trappen", "", True),
    "stress": ("Stress (1=laag, 4=hoog)", "", False), "fatigue": ("Vermoeidheid gevoel (1-4)", "", False),
    "soreness": ("Spierpijn (1-4)", "", False), "mood": ("Stemming (1=top, 4=slecht)", "", False),
    "motivation": ("Motivatie (1=top, 4=laag)", "", False), "injury": ("Blessure (1-4)", "", False),
    "systolic": ("Bloeddruk boven", "mmHg", None), "diastolic": ("Bloeddruk onder", "mmHg", None),
    "hydration": ("Hydratatie", "", True), "kcalConsumed": ("Kcal gegeten", "kcal", None),
    "baevskySI": ("Baevsky stressindex", "", False), "bloodGlucose": ("Bloedsuiker", "mmol/L", None),
}


IS_MAC = sys.platform == "darwin"
_KV_DAY = "2000-01-01"  # opslag als verborgen notitie in je eigen intervals.icu-account
_kv_cache = {}


def kv_get(name, default=None):
    import time
    c = _kv_cache.get(name)
    if c and time.time() - c[0] < 30:
        return c[1]
    try:
        evs = requests.get(f"{BASE}/events", auth=AUTH, timeout=15, params={"oldest": _KV_DAY, "newest": _KV_DAY}).json()
        e = next((x for x in evs if x.get("name") == f"[dashboard:{name}]"), None)
        val = json.loads(e["description"]) if e and e.get("description") else default
    except Exception:  # noqa: BLE001
        return c[1] if c else default
    _kv_cache[name] = (time.time(), val)
    return val


def kv_set(name, value):
    import time
    body = {"category": "NOTE", "start_date_local": f"{_KV_DAY}T00:00:00", "name": f"[dashboard:{name}]",
            "description": json.dumps(value, ensure_ascii=False, default=str)}
    evs = requests.get(f"{BASE}/events", auth=AUTH, timeout=15, params={"oldest": _KV_DAY, "newest": _KV_DAY}).json()
    e = next((x for x in evs if x.get("name") == body["name"]), None)
    if e:
        requests.put(f"{BASE}/events/{e['id']}", auth=AUTH, json=body, timeout=15).raise_for_status()
    else:
        requests.post(f"{BASE}/events", auth=AUTH, json=body, timeout=15).raise_for_status()
    _kv_cache[name] = (time.time(), value)


def load_settings():
    s = dict(DEFAULTS)
    if os.path.exists(SETTINGS_PATH):
        s.update(json.load(open(SETTINGS_PATH)))
    remote = kv_get("settings")
    if remote:
        s.update(remote)
    return s


def save_settings(s):
    try:
        json.dump(s, open(SETTINGS_PATH, "w"), indent=2, ensure_ascii=False)
    except OSError:
        pass
    kv_set("settings", s)


# ---------------------------------------------------------------- API
def api(method, path, **kw):
    r = requests.request(method, BASE + path, auth=AUTH, timeout=25, **kw)
    r.raise_for_status()
    return r.json() if r.content else None


def fetch_wellness(oldest, newest):
    df = pd.DataFrame(api("GET", "/wellness", params={"oldest": str(oldest), "newest": str(newest)}))
    if df.empty:
        return df
    df["date"] = pd.to_datetime(df["id"])
    df["tsb"] = df["ctl"] - df["atl"]
    if "sleepSecs" in df:
        df["sleepH"] = df["sleepSecs"] / 3600
    return df.set_index("date", drop=False)


def fetch_activities(oldest, newest):
    df = pd.DataFrame(api("GET", "/activities", params={"oldest": str(oldest), "newest": str(newest)}))
    if df.empty:
        return df
    df["start"] = pd.to_datetime(df["start_date_local"])
    df["icu_training_load"] = df["icu_training_load"].fillna(0)
    df = df.sort_values("icu_training_load", ascending=False).drop_duplicates(["start_date_local", "type"])
    df["sport"] = df["type"].map(SPORT_NL).fillna(df["type"])
    return df.sort_values("start", ascending=False)


def fetch_events(oldest, newest):
    return api("GET", "/events", params={"oldest": str(oldest), "newest": str(newest)}) or []


# ---------------------------------------------------------------- herstel
def _num(v):
    try:
        return None if v is None or pd.isna(v) else float(v)
    except (TypeError, ValueError):
        return None


def recovery(w, day, s):
    """Herstelscore 0-100 + redenen voor een dag, t.o.v. de baseline van de dagen ervoor."""
    day = pd.Timestamp(day)
    if w.empty or day not in w.index:
        return {"score": None, "status": "onbekend", "redenen": ["Nog geen wellness-data voor vandaag."], "parts": {}}
    row = w.loc[day]
    base = w[(w.index < day) & (w.index >= day - pd.Timedelta(days=int(s["baseline_dagen"])))]
    parts, why = {}, []

    hrv, hb = _num(row.get("hrv")), _num(base["hrv"].mean()) if "hrv" in base else None
    if hrv and hb:
        d = (hrv - hb) / hb * 100
        parts["HRV"] = max(0, min(100, 75 + d * 2.5))
        if d <= -s["hrv_daling_pct"]:
            why.append(f"HRV {hrv:.0f} ms ligt {abs(d):.0f}% onder je baseline ({hb:.0f}): je lichaam is nog aan het herstellen")
        elif d >= 5:
            why.append(f"HRV {hrv:.0f} ms ligt {d:.0f}% boven je baseline ({hb:.0f}): goed hersteld")
        else:
            why.append(f"HRV {hrv:.0f} ms is normaal (baseline {hb:.0f})")
    elif hrv:
        why.append(f"HRV {hrv:.0f} ms (nog te weinig dagen voor een baseline)")

    rhr, rb = _num(row.get("restingHR")), _num(base["restingHR"].mean()) if "restingHR" in base else None
    if rhr and rb:
        d = rhr - rb
        parts["Rust-HR"] = max(0, min(100, 75 - d * 6))
        if d >= s["rhr_stijging"]:
            why.append(f"Rusthartslag {rhr:.0f} is {d:.0f} slagen hoger dan normaal: let op vermoeidheid of beginnende ziekte")
        elif d <= -2:
            why.append(f"Rusthartslag {rhr:.0f} is lager dan normaal ({rb:.0f}): prima")

    sh = _num(row.get("sleepH"))
    ss = _num(row.get("sleepScore"))
    if sh:
        sp = max(0, min(100, 100 - max(0, s["slaap_min_uren"] - sh) * 25))
        if ss:
            sp = (sp + ss) / 2
        parts["Slaap"] = sp
        txt = f"{int(sh)}u{int((sh % 1) * 60):02d} geslapen" + (f", score {ss:.0f}" if ss else "")
        why.append(txt + (" (te kort)" if sh < s["slaap_min_uren"] else ""))

    tsb = _num(row.get("tsb"))
    if tsb is not None:
        parts["Vorm"] = max(0, min(100, 80 + tsb * 2)) if tsb < 0 else min(100, 80 + tsb)
        if tsb <= s["tsb_rood"]:
            why.append(f"Vorm (TSB) {tsb:+.0f}: je bent flink vermoeid van de afgelopen trainingen")
        elif tsb <= s["tsb_oranje"]:
            why.append(f"Vorm (TSB) {tsb:+.0f}: je bouwt goed op, maar wel vermoeid")

    subj = [_num(row.get(k)) for k in ("fatigue", "soreness", "stress", "mood", "motivation")]
    subj = [v for v in subj if v]
    if subj:
        parts["Gevoel"] = max(0, 100 - (sum(subj) / len(subj) - 1) * 33)
        if sum(subj) / len(subj) >= 3:
            why.append("Je eigen gevoel (vermoeidheid, spierpijn, stress) is matig")
    if _num(row.get("injury")) and _num(row.get("injury")) >= 2:
        parts["Blessure"] = 20
        why.append("Blessure gemeld: niets forceren")

    if not parts:
        return {"score": None, "status": "onbekend", "redenen": why or ["Te weinig data."], "parts": {}}
    weights = {"HRV": 3, "Rust-HR": 2, "Slaap": 2, "Vorm": 2, "Gevoel": 1.5, "Blessure": 3}
    score = sum(v * weights[k] for k, v in parts.items()) / sum(weights[k] for k in parts)
    status = "groen" if score >= 70 else "oranje" if score >= 50 else "rood"
    return {"score": round(score), "status": status, "redenen": why, "parts": parts}


STATUS_LABEL = {"groen": "Groen", "oranje": "Oranje", "rood": "Rood", "onbekend": "Onbekend"}


# ---------------------------------------------------------------- context
def readiness(w, a, day, s):
    """Trainingsgereedheid 0-100 (eigen berekening, opgebouwd zoals Garmin Training Readiness)."""
    day = pd.Timestamp(day)
    if w.empty or day not in w.index:
        return {"score": None, "status": "Onbekend", "parts": {}, "hersteltijd": None}
    row, parts = w.loc[day], {}
    target = float(s.get("slaap_min_uren", 7))
    ss, sh = _num(row.get("sleepScore")), _num(row.get("sleepH"))
    if ss or sh:
        v = ss if ss else max(0, min(100, 100 - max(0, target - sh) * 25))
        parts["Slaap"] = (v, f"score {ss:.0f}" if ss else f"{sh:.1f} u")
    hist = w[(w.index <= day) & (w.index > day - pd.Timedelta(days=3))].get("sleepH", pd.Series(dtype=float)).dropna()
    if len(hist) >= 2:
        m = hist.mean()
        parts["Slaapgeschiedenis"] = (max(0, min(100, 100 - max(0, target - m) * 30)), f"gem. {m:.1f} u over {len(hist)} nachten")
    hv = w.get("hrv", pd.Series(dtype=float))
    last7 = hv[(hv.index <= day) & (hv.index > day - pd.Timedelta(days=7))].dropna()
    base = hv[(hv.index <= day - pd.Timedelta(days=7)) & (hv.index > day - pd.Timedelta(days=60))].dropna()
    if len(base) < 5:
        base = hv[hv.index < day].dropna()
    if len(last7) >= 2 and len(base) >= 3:
        z = (last7.mean() - base.mean()) / max(base.std() or 0, base.mean() * 0.05)
        lab = "gebalanceerd" if -1 <= z <= 1.5 else "laag" if z < -1 else "boven normaal"
        parts["HRV-status"] = (max(0, min(100, 80 + z * 15)) if z < 0 else 85, f"{last7.mean():.0f} ms 7d vs {base.mean():.0f} ms, {lab}")
    elif _num(row.get("hrv")):
        parts["HRV-status"] = (70, f"{row.get('hrv'):.0f} ms (te weinig dagen voor status)")
    atl, ctl = _num(row.get("atl")) or 0, _num(row.get("ctl")) or 0
    if ctl >= 15:
        ratio = atl / ctl
        parts["Acute belasting"] = (max(0, min(100, 100 - max(0, ratio - 1.0) * 80)), f"7d {atl:.0f} vs 42d {ctl:.0f} (ratio {ratio:.2f})")
    else:
        parts["Acute belasting"] = (max(0, min(100, 100 - max(0, atl - 25) * 2)), f"7d belasting {atl:.0f} (opbouwfase)")
    rest = 0.0
    if a is not None and not a.empty:
        now = pd.Timestamp.now() if day.date() == date.today() else day + pd.Timedelta(hours=8)
        rec = a[(a.start <= now) & (a.start > now - pd.Timedelta(hours=96))]
        for _, x in rec.iterrows():
            need = float(x.icu_training_load or 0) * 0.45 + (x.get("moving_time") or 0) / 3600 * 2
            done = (now - x.start).total_seconds() / 3600 - (x.get("moving_time") or 0) / 3600
            rest = max(rest, need - done)
    parts["Hersteltijd"] = (max(0, min(100, 100 - rest * 2.5)), f"nog ~{rest:.0f} u" if rest >= 1 else "hersteld")
    wts = {"Slaap": 1, "Slaapgeschiedenis": 1, "HRV-status": 1.5, "Acute belasting": 1, "Hersteltijd": 1}
    sc = sum(v * wts[k] for k, (v, _) in parts.items()) / sum(wts[k] for k in parts)
    if _num(row.get("injury")) and _num(row.get("injury")) >= 3:
        sc = min(sc, 40)
    st_ = "Hoog" if sc >= 75 else "Gemiddeld" if sc >= 50 else "Laag" if sc >= 25 else "Zeer laag"
    return {"score": sc, "status": st_, "parts": parts, "hersteltijd": rest}


def stress_index(w, s):
    """Fysiologische stress per dag 0-100 (eigen berekening): HRV-daling en rust-HR-stijging t.o.v. baseline,
    aangevuld met je eigen stressscore (1-4) als die is ingevuld."""
    out = []
    n = int(s.get("baseline_dagen", 28))
    for d in w.index:
        b = w[(w.index < d) & (w.index >= d - pd.Timedelta(days=n))]
        row, parts = w.loc[d], []
        hrv, hb = _num(row.get("hrv")), _num(b["hrv"].mean()) if "hrv" in b and len(b["hrv"].dropna()) >= 3 else None
        if hrv and hb:
            parts.append(max(0, min(100, 35 - (hrv - hb) / hb * 200)))
        rhr, rb = _num(row.get("restingHR")), _num(b["restingHR"].mean()) if "restingHR" in b and len(b["restingHR"].dropna()) >= 3 else None
        if rhr and rb:
            parts.append(max(0, min(100, 35 + (rhr - rb) * 10)))
        subj = _num(row.get("stress"))
        if subj:
            parts.append((subj - 1) / 3 * 100)
        out.append(sum(parts) / len(parts) if parts else None)
    return pd.Series(out, index=w.index, dtype=float)


def day_context(day=None, s=None):
    s = s or load_settings()
    day = day or date.today()
    w = fetch_wellness(day - timedelta(days=42), day)
    a = fetch_activities(day - timedelta(days=28), day)
    ev = fetch_events(day, day + timedelta(days=6))
    rec = recovery(w, day, s)
    today_plan = [e for e in ev if e.get("category") == "WORKOUT" and e["start_date_local"][:10] == str(day)]
    upcoming = [e for e in ev if e.get("category") == "WORKOUT" and e["start_date_local"][:10] > str(day)]
    done_today = a[a.start.dt.date == day] if not a.empty else a
    wk_start = day - timedelta(days=day.weekday())
    week_a = a[a.start.dt.date >= wk_start] if not a.empty else a
    last_hard = None
    if not a.empty:
        hard = a[a.icu_training_load >= 50]
        if not hard.empty:
            last_hard = (day - hard.start.max().date()).days
    prev4 = a[(a.start.dt.date < wk_start)] if not a.empty else a
    avg_week_load = prev4.icu_training_load.sum() / 4 if not prev4.empty else 0
    return {"day": day, "s": s, "w": w, "a": a, "rec": rec, "today_plan": today_plan, "upcoming": upcoming,
            "done_today": done_today, "week_a": week_a, "last_hard_days": last_hard,
            "avg_week_load": avg_week_load, "row": w.loc[pd.Timestamp(day)] if pd.Timestamp(day) in w.index else None}


def _suggestion(c):
    s, st = c["s"], c["rec"]["status"]
    day = c["day"]
    is_train_day = DAGEN[day.weekday()] in s["trainingsdagen"]
    week_hours = c["week_a"].moving_time.sum() / 3600 if not c["week_a"].empty else 0
    kracht = int((c["week_a"].type == "WeightTraining").sum()) if not c["week_a"].empty else 0
    if st == "rood":
        return "Rustdag of 20-30 min heel rustig wandelen/fietsen (Z1). Mobiliteit/stretchen mag."
    if not is_train_day:
        return f"{DAG_LANG[day.weekday()].capitalize()} is geen ingestelde trainingsdag: rust of lichte activiteit (wandelen)."
    if week_hours >= s["max_uren_week"]:
        return f"Je zit al op {week_hours:.1f} u deze week (max {s['max_uren_week']:.0f}): houd het bij herstel."
    if kracht < s["kracht_per_week"] and st == "groen":
        return f"Krachttraining (je hebt er deze week {kracht} van de {s['kracht_per_week']}), eventueel + 20 min rustig Z2."
    if st == "oranje":
        return "Rustige duurtraining 40-60 min in Z2 (praattempo). Geen intervallen vandaag."
    if c["last_hard_days"] is None or c["last_hard_days"] >= 3:
        f = s["focus"].lower()
        if "fiets" in f or not s.get("loop_intervallen", True):
            return "Kwaliteitssessie: sweetspot 3x10 min op 88-92% FTP, of 5x3 min Z4."
        return "Kwaliteitssessie: 5x3 min Z4 met 2 min herstel, of tempo 3x8 min Z3."
    return "Duurtraining 45-75 min Z2. De laatste zware sessie is recent; nu volume, geen intensiteit."


def _plan_advice(c):
    st, out = c["rec"]["status"], []
    for e in c["today_plan"]:
        nm = e.get("name") or "training"
        mins = f" ({round(e['moving_time']/60)} min)" if e.get("moving_time") else ""
        intense = any(z in (e.get("description") or "") for z in ("Z4", "Z5", "Z6", "9", "10", "11", "12")) or (e.get("icu_training_load") or 0) >= 60
        if st == "groen" or st == "onbekend":
            out.append(f"Gepland: **{nm}**{mins}. Uitvoeren zoals gepland.")
        elif st == "oranje":
            out.append(f"Gepland: **{nm}**{mins}. " + ("Aanpassen: intervallen vervangen door Z2, of 1-2 herhalingen minder." if intense else "Uitvoeren op lage intensiteit; inkorten indien nodig."))
        else:
            out.append(f"Gepland: **{nm}**{mins}. Verplaatsen naar later deze week; vandaag rust.")
    return out


# ---------------------------------------------------------------- berichten
def daily_rules(c):
    s, rec = c["s"], c["rec"]
    L = s["lengte"]
    score = f"{rec['score']}/100" if rec["score"] is not None else "–"
    duiding = {"groen": "Herstel is op orde; belasting is verantwoord.",
               "oranje": "Herstel is onvolledig; houd de intensiteit laag.",
               "rood": "Herstel is onvoldoende; prioriteit is rust.",
               "onbekend": "Onvoldoende data voor een betrouwbare inschatting."}[rec["status"]]
    lines = [f"# Dagadvies {DAG_LANG[c['day'].weekday()]} {c['day']:%d-%m} · {STATUS_LABEL[rec['status']]} ({score})", "",
             duiding, ""]
    if L != "Kort":
        lines += ["**Waarom:**"] + [f"- {r}" for r in rec["redenen"]] + [""]
    plan = _plan_advice(c)
    lines += ["**Vandaag:**"] + ([f"- {p}" for p in plan] if plan else [f"- {_suggestion(c)}"])
    if not c["done_today"].empty:
        lines.append(f"- Al gedaan vandaag: {', '.join(c['done_today'].name.astype(str))}")
    if L == "Uitgebreid":
        wa = c["week_a"]
        load = wa.icu_training_load.sum() if not wa.empty else 0
        target = c["avg_week_load"] * (1 + s["opbouw_pct"] / 100)
        lines += ["", "**Week tot nu:**",
                  f"- {len(wa)} trainingen · {wa.moving_time.sum()/3600 if not wa.empty else 0:.1f} u · load {load:.0f}"
                  + (f" (weekdoel ±{target:.0f})" if target else "")]
        if c["upcoming"]:
            lines += ["", "**Komende dagen gepland:**"] + [
                f"- {datetime.fromisoformat(e['start_date_local']):%a %d-%m}: {e.get('name')}" for e in c["upcoming"][:4]]
        tips = {"rood": "Herstel ondersteunen: ruim slapen, voldoende eiwit en koolhydraten, goed hydrateren.",
                "oranje": "Plan vanavond voldoende slaap in; morgen opnieuw beoordelen.",
                "groen": "Geschikte dag voor een kwaliteitsprikkel als die op het schema staat.",
                "onbekend": "Draag het horloge 's nachts voor een betrouwbare herstelmeting."}
        lines += ["", f"Aandachtspunt: {tips[rec['status']]}"]
    return "\n".join(lines)


def claude_available():
    return bool(shutil.which("claude") or os.path.exists(os.path.expanduser("~/.local/bin/claude")))


def _claude(prompt, s):
    exe = shutil.which("claude") or os.path.expanduser("~/.local/bin/claude")
    r = subprocess.run([exe, "-p", prompt, "--model", s["claude_model"]], capture_output=True, text=True, timeout=180)
    if r.returncode != 0 or not r.stdout.strip():
        raise RuntimeError(r.stderr[:300])
    return r.stdout.strip()


def _ai_prompt(kind, base_msg, data, s):
    return (f"Je bent een ervaren, persoonlijke duur- en krachtcoach. Schrijf in het Nederlands een {kind} voor {s['naam']}.\n"
            f"Doel: {s['doel']} {('(datum ' + s['doel_datum'] + ')') if s['doel_datum'] else ''}. Focus: {s['focus']}. "
            f"Trainingsdagen: {', '.join(s['trainingsdagen'])}. Max {s['max_uren_week']} u/week. "
            f"{'Geen loopintervallen (alleen intensiteit op de fiets). ' if not s.get('loop_intervallen', True) else ''}"
            f"{('Blessure/aandachtspunt: ' + s['blessure_notitie'] + '. ') if s.get('blessure_notitie') else ''}\n"
            f"Toon: {s['toon']}. Lengte: {s['lengte']}. {s['toon_extra']}\n"
            "Stijl: volwassen, nuchter en professioneel, zoals een ervaren coach die met een volwassen sporter praat. Geen emoji, geen uitroeptekens, geen aanmoedigingsfrases of hype. Gebruik markdown met een korte kop. Wees concreet (duur, zones, intensiteit) en onderbouw met de data. Verzin geen data.\n\n"
            f"Data (JSON):\n{json.dumps(data, default=str, ensure_ascii=False)}\n\n"
            f"Regel-gebaseerd concept ter referentie:\n{base_msg}")


def daily_message(day=None, s=None):
    c = day_context(day, s)
    msg = daily_rules(c)
    if c["s"]["engine"] == "Claude AI" and claude_available():
        row = c["row"]
        data = {"herstel": c["rec"], "wellness_vandaag": None if row is None else {k: _num(row.get(k)) for k in list(WELLNESS_FIELDS) + ["ctl", "atl", "tsb"] if k in row},
                "gepland_vandaag": [{k: e.get(k) for k in ("name", "type", "description", "moving_time")} for e in c["today_plan"]],
                "laatste_trainingen": c["a"].head(10)[["start_date_local", "sport", "name", "moving_time", "icu_training_load"]].to_dict("records") if not c["a"].empty else []}
        try:
            msg = _claude(_ai_prompt("dagadvies (wat moet ik vandaag doen)", msg, data, c["s"]), c["s"])
        except Exception as e:  # noqa: BLE001
            msg += f"\n\n_(Claude niet bereikbaar, regel-advies getoond: {e})_"
    return msg, c


def week_stats(a, w, start):
    end = start + timedelta(days=6)
    aw = a[(a.start.dt.date >= start) & (a.start.dt.date <= end)] if not a.empty else a
    ww = w[(w.index >= pd.Timestamp(start)) & (w.index <= pd.Timestamp(end))] if not w.empty else w
    mean = lambda col: _num(ww[col].mean()) if col in ww else None  # noqa: E731
    return {
        "start": start, "end": end, "n": len(aw),
        "uren": aw.moving_time.sum() / 3600 if not aw.empty else 0,
        "km": aw.distance.fillna(0).sum() / 1000 if not aw.empty else 0,
        "load": aw.icu_training_load.sum() if not aw.empty else 0,
        "per_sport": aw.groupby("sport").agg(n=("id", "count"), uren=("moving_time", lambda x: x.sum() / 3600),
                                             load=("icu_training_load", "sum")).round(1).to_dict("index") if not aw.empty else {},
        "zwaarste": aw.sort_values("icu_training_load").iloc[-1][["name", "sport", "icu_training_load"]].to_dict() if not aw.empty else None,
        "ctl_start": _num(ww.ctl.iloc[0]) if not ww.empty else None, "ctl_end": _num(ww.ctl.iloc[-1]) if not ww.empty else None,
        "tsb_end": _num(ww.tsb.iloc[-1]) if not ww.empty else None,
        "hrv": mean("hrv"), "rhr": mean("restingHR"), "slaap": mean("sleepH"), "slaapscore": mean("sleepScore"),
        "stappen": mean("steps"), "actieve_dagen": aw.start.dt.date.nunique() if not aw.empty else 0,
    }


def _delta(a, b, fmt="{:+.1f}", inv=False):
    if a is None or b is None:
        return ""
    d = a - b
    arrow = "↑" if d > 0 else "↓" if d < 0 else "→"
    return f" ({arrow} {fmt.format(d)} t.o.v. vorige week)"


def weekly_message(week_start=None, s=None):
    s = s or load_settings()
    today = date.today()
    week_start = week_start or (today - timedelta(days=today.weekday() + 7))  # vorige week ma
    a = fetch_activities(week_start - timedelta(days=35), week_start + timedelta(days=6))
    w = fetch_wellness(week_start - timedelta(days=35), week_start + timedelta(days=6))
    ev = fetch_events(week_start, week_start + timedelta(days=6))
    cur, prev = week_stats(a, w, week_start), week_stats(a, w, week_start - timedelta(days=7))
    four = [week_stats(a, w, week_start - timedelta(days=7 * i)) for i in range(1, 5)]
    avg_load = sum(x["load"] for x in four) / 4

    planned = [e for e in ev if e.get("category") == "WORKOUT"]
    done_days = set(a[(a.start.dt.date >= week_start)].start.dt.date.astype(str)) if not a.empty else set()
    hit = [e for e in planned if e.get("paired_activity_id") or e["start_date_local"][:10] in done_days]

    L = []
    L += [f"# Weekoverzicht {cur['start']:%d-%m} t/m {cur['end']:%d-%m}", ""]
    L += ["## Training",
          f"- **{cur['n']} trainingen** op {cur['actieve_dagen']} dagen" + _delta(cur["n"], prev["n"], "{:+.0f}"),
          f"- **{cur['uren']:.1f} uur** · {cur['km']:.0f} km" + _delta(cur["uren"], prev["uren"]),
          f"- **Trainingsbelasting {cur['load']:.0f}**" + _delta(cur["load"], prev["load"], "{:+.0f}") + f" · gem. laatste 4 weken {avg_load:.0f}"]
    for sp, v in cur["per_sport"].items():
        L.append(f"  - {sp}: {v['n']}x, {v['uren']:.1f} u, load {v['load']:.0f}")
    if cur["zwaarste"]:
        z = cur["zwaarste"]
        L.append(f"- Zwaarste sessie: {z['name']} ({z['sport']}, load {z['icu_training_load']:.0f})")
    if planned:
        L.append(f"- Planning: **{len(hit)}/{len(planned)}** geplande trainingen gedaan")
    L += ["", "## Fitness"]
    if cur["ctl_end"] is not None:
        L.append(f"- Fitness (CTL) {cur['ctl_start']:.1f} → **{cur['ctl_end']:.1f}** ({cur['ctl_end']-cur['ctl_start']:+.1f})")
        L.append(f"- Vorm (TSB) eind van de week: {cur['tsb_end']:+.1f}")
    L += ["", "## Herstel"]
    for key, lab, f in (("hrv", "HRV gem.", "{:.0f} ms"), ("rhr", "Rusthartslag gem.", "{:.0f} bpm"),
                        ("slaap", "Slaap gem.", "{:.1f} u"), ("slaapscore", "Slaapscore gem.", "{:.0f}"), ("stappen", "Stappen gem.", "{:.0f}")):
        if cur[key] is not None:
            L.append(f"- {lab}: **{f.format(cur[key])}**" + _delta(cur[key], prev[key]))

    # racevoorspelling
    hist = [h for h in load_predictions() if h["datum"] < str(cur["end"] + timedelta(days=1))]
    pnow = race_prediction(min(cur["end"] + timedelta(days=1), today))
    prev_p = next((h for h in reversed(hist) if h["datum"] < str(cur["start"])), None)
    L += ["", "## Halve marathon (Bruggenloop)", prediction_text(pnow, prev_p)]

    # conclusie + advies
    L += ["", "## Conclusie & volgende week"]
    target = max(cur["load"], avg_load) * (1 + s["opbouw_pct"] / 100)
    hrv_drop = cur["hrv"] and prev["hrv"] and cur["hrv"] < prev["hrv"] * (1 - s["hrv_daling_pct"] / 100)
    if hrv_drop or (cur["tsb_end"] is not None and cur["tsb_end"] <= s["tsb_rood"]):
        L.append("- Herstel staat onder druk (HRV gedaald of vorm sterk negatief). Advies: herstelweek op circa 60% van de belasting, zonder intervallen.")
        target = cur["load"] * 0.6
    elif cur["load"] < avg_load * 0.7:
        L.append("- Belasting lag duidelijk onder het gemiddelde. Volgende week geleidelijk terug naar het normale niveau.")
    else:
        L.append(f"- Belasting en herstel in balans. Volgende week opbouwen met circa {s['opbouw_pct']}%.")
    L.append(f"- **Doel volgende week: load ±{target:.0f}**, max {s['max_uren_week']:.0f} uur, {s['kracht_per_week']}x kracht, op: {', '.join(s['trainingsdagen'])}.")
    if s["lengte"] == "Uitgebreid":
        L.append("- Opbouw: 1 kwaliteitssessie (intervallen/tempo), 1 lange duur, de rest Z2 + kracht.")
    if s["doel"]:
        L.append(f"- Doel: {s['doel']}" + (f" ({(date.fromisoformat(s['doel_datum']) - today).days} dagen te gaan)" if s["doel_datum"] else ""))
    msg = "\n".join(L)

    if s["engine"] == "Claude AI" and claude_available():
        data = {"deze_week": cur, "vorige_week": prev, "gem_load_4w": avg_load, "gepland": len(planned), "gedaan": len(hit),
                "voorspelling_halve_marathon": pnow}
        try:
            msg = _claude(_ai_prompt("weekoverzicht (hoe ging de afgelopen week + plan volgende week)", msg, data, s), s)
        except Exception as e:  # noqa: BLE001
            msg += f"\n\n_(Claude niet bereikbaar, regel-overzicht getoond: {e})_"
    return msg, {"cur": cur, "prev": prev, "avg_load": avg_load}


# ---------------------------------------------------------------- opslaan & versturen
def save_message(kind, msg, day):
    try:
        os.makedirs(MSG_DIR, exist_ok=True)
        p = os.path.join(MSG_DIR, f"{day}-{kind}.md")
        open(p, "w").write(msg)
        return p
    except OSError:
        return "(niet lokaal opgeslagen)"


def list_messages():
    if not os.path.isdir(MSG_DIR):
        return []
    return sorted((f for f in os.listdir(MSG_DIR) if f.endswith(".md")), reverse=True)


def send(kind, msg, day, s):
    sent = []
    title = msg.splitlines()[0].lstrip("# ").strip()
    if s["kanaal_mac"] and IS_MAC:
        body = next((l for l in msg.splitlines()[1:] if l.strip()), "").replace("*", "")[:180]
        q = lambda t: '"' + t.replace("\\", "\\\\").replace('"', '\\"') + '"'  # noqa: E731
        r = subprocess.run(["osascript", "-e", f'display notification {q(body)} with title {q(title)} sound name "Tink"'],
                           capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError("Mac-melding mislukt: " + r.stderr.strip())
        sent.append("Mac-melding")
    if s["kanaal_intervals"]:
        tag = "Dagadvies" if kind == "dag" else "Weekoverzicht"
        existing = [e for e in fetch_events(day, day) if e.get("category") == "NOTE" and (e.get("name") or "").startswith(tag)]
        body = {"category": "NOTE", "start_date_local": f"{day}T00:00:00", "name": tag + (" · " + title.split("·")[-1].strip() if "·" in title else ""),
                "description": msg}
        if existing:
            api("PUT", f"/events/{existing[0]['id']}", json=body)
        else:
            api("POST", "/events", json=body)
        sent.append("intervals.icu-notitie")
    return sent


# ---------------------------------------------------------------- racevoorspelling halve marathon
PRED_PATH = os.path.join(HERE, "voorspelling.json")
HM_M = 21097.5
HM_HRR = 0.85        # typische intensiteit halve marathon (85% hartslagreserve)
HM_DOEL_SEC = 6300   # 1:45:00


def hms(sec):
    sec = int(round(sec))
    return f"{sec // 3600}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


def pace_str(sec_per_km):
    return f"{int(sec_per_km // 60)}:{int(round(sec_per_km % 60)):02d}/km"


def race_prediction(asof=None, days=42):
    """Inschatting halve-marathontijd uit de relatie tempo-hartslag van recente loopjes
    plus een duurcorrectie voor de langste recente loop. Geen garantie: een model."""
    asof = asof or date.today()
    a = fetch_activities(asof - timedelta(days=days), asof)
    if a.empty:
        return None
    r = a[a.type.str.contains("Run") & (a.distance.fillna(0) >= 1500) & a.average_heartrate.notna()].copy()
    if len(r) < 2:
        return None
    hrmax = float(r.athlete_max_hr.dropna().max()) if "athlete_max_hr" in r and r.athlete_max_hr.notna().any() else 190.0
    hrmax = max(hrmax, float(r.max_heartrate.max()))
    rest = float(r.icu_resting_hr.dropna().median()) if "icu_resting_hr" in r and r.icu_resting_hr.notna().any() else 55.0
    r["v"] = r.distance / r.moving_time
    r["hrr"] = (r.average_heartrate - rest) / (hrmax - rest)
    age = (pd.Timestamp(asof) - r.start).dt.days
    r["w"] = (r.distance / 1000) * (0.5 ** (age / 21))          # langer en recenter telt zwaarder
    import numpy as np
    method = "regressie tempo-hartslag"
    if r.hrr.max() - r.hrr.min() >= 0.08 and len(r) >= 3:
        b, c = np.polyfit(r.hrr, r.v, 1, w=np.sqrt(r.w))
        v_race = b * HM_HRR + c if b > 0 else None
    else:
        v_race = None
    if not v_race or v_race <= 0:
        method = "verhouding tempo/hartslag"
        v_race = float(np.average(r.v / r.hrr, weights=r.w)) * HM_HRR
    longest = r.distance.max() / 1000
    endurance = 1 + 0.10 * max(0.0, 1 - longest / 16)            # tot +10% als je nog geen 16 km loopt
    sec = HM_M / v_race * endurance
    n, indoor = len(r), bool(r.get("trainer", pd.Series(dtype=bool)).fillna(False).all())
    conf = "hoog" if n >= 8 and longest >= 15 else "middel" if n >= 5 and longest >= 8 else "laag"
    marge = {"hoog": 0.03, "middel": 0.05, "laag": 0.08}[conf]
    return {"datum": str(asof), "sec": sec, "laag": sec * (1 - marge), "hoog": sec * (1 + marge), "conf": conf,
            "pace": sec / 21.0975, "n": n, "langste_km": round(longest, 1), "hrmax": hrmax, "rust": rest,
            "duurcorrectie_pct": round((endurance - 1) * 100, 1), "methode": method, "alleen_loopband": indoor,
            "doel_sec": HM_DOEL_SEC, "verschil_sec": sec - HM_DOEL_SEC}


def load_predictions():
    remote = kv_get("voorspelling")
    if remote is not None:
        return remote
    return json.load(open(PRED_PATH)) if os.path.exists(PRED_PATH) else []


def record_prediction(asof=None):
    p = race_prediction(asof)
    if not p:
        return None
    hist = [h for h in load_predictions() if h["datum"] != p["datum"]] + [p]
    hist = sorted(hist, key=lambda h: h["datum"])
    try:
        json.dump(hist, open(PRED_PATH, "w"), indent=1)
    except OSError:
        pass
    kv_set("voorspelling", hist)
    return p


def prediction_text(p, prev=None):
    if not p:
        return "Nog te weinig loopdata voor een voorspelling."
    t = [f"- **Verwachte eindtijd: {hms(p['sec'])}** ({pace_str(p['pace'])}), bandbreedte {hms(p['laag'])} – {hms(p['hoog'])}",
         f"- Betrouwbaarheid: {p['conf']} ({p['n']} loopjes, langste {p['langste_km']} km"
         + (", alleen loopband" if p["alleen_loopband"] else "") + ")"]
    if prev:
        d = p["sec"] - prev["sec"]
        t.append(f"- Verandering t.o.v. {datetime.fromisoformat(prev['datum']):%d-%m}: {'-' if d < 0 else '+'}{hms(abs(d))[2:]}"
                 + (" (sneller)" if d < 0 else " (langzamer)" if d > 0 else ""))
    gap = p["verschil_sec"]
    t.append(f"- Doel 1:45:00 ({pace_str(HM_DOEL_SEC / 21.0975)}): " + ("binnen bereik." if gap <= 0 else f"nog {hms(gap)[2:]} te gaan."))
    return "\n".join(t)


# ---------------------------------------------------------------- naar horloge
def athlete_sync():
    a = requests.get(f"https://intervals.icu/api/v1/athlete/{ATHLETE}", auth=AUTH, timeout=20).json()
    return {"garmin": a.get("icu_garmin_upload_workouts"), "zwift": a.get("zwift_upload_workouts"),
            "last": a.get("icu_garmin_last_upload")}


def push_to_devices(event_ids, wait=20):
    """Slaat workouts opnieuw op; intervals.icu stuurt ze dan direct naar Garmin (en Zwift).
    Geeft (gelukt, laatste uploadtijd, fouten per event) terug."""
    import time
    before = athlete_sync()["last"]
    for eid in event_ids:
        e = api("GET", f"/events/{eid}")
        api("PUT", f"/events/{eid}", json={"name": e.get("name"), "description": e.get("description")})
    last = before
    for _ in range(max(1, wait // 3)):
        time.sleep(3)
        last = athlete_sync()["last"]
        if last != before:
            break
    errors = {}
    for eid in event_ids:
        pe = api("GET", f"/events/{eid}").get("push_errors")
        if pe:
            errors[eid] = pe
    return last != before, last, errors


def download_workout(eid, ext=".fit"):
    r = requests.get(f"{BASE}/events/{eid}/download{ext}", auth=AUTH, timeout=20)
    r.raise_for_status()
    return r.content


def fmt_utc(ts):
    if not ts:
        return "nooit"
    return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone().strftime("%d-%m %H:%M")


# ---------------------------------------------------------------- planning (launchd)
LABEL = "nl.gijs.intervals-coach"


def install_schedule(s):
    if not IS_MAC:
        return ["(in de cloud verzorgt GitHub Actions de planning)"]
    py = os.path.join(HERE, ".venv", "bin", "python")
    la = os.path.expanduser("~/Library/LaunchAgents")
    os.makedirs(la, exist_ok=True)
    out = []
    for kind, on, t, wd in (("daily", s["dag_aan"], s["dag_tijd"], None),
                            ("weekly", s["week_aan"], s["week_tijd"], DAGEN.index(s["week_dag"]) + 1)):
        plist = os.path.join(la, f"{LABEL}.{kind}.plist")
        subprocess.run(["launchctl", "unload", plist], capture_output=True)
        if os.path.exists(plist):
            os.remove(plist)
        if not on:
            continue
        h, m = map(int, t.split(":"))
        cal = f"<key>Hour</key><integer>{h}</integer><key>Minute</key><integer>{m}</integer>"
        if wd:
            cal += f"<key>Weekday</key><integer>{wd % 7}</integer>"
        path_env = f"{os.path.expanduser('~/.local/bin')}:/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin"
        open(plist, "w").write(f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>{LABEL}.{kind}</string>
<key>ProgramArguments</key><array><string>{py}</string><string>{os.path.join(HERE, 'coach.py')}</string><string>{kind}</string><string>--send</string></array>
<key>WorkingDirectory</key><string>{HERE}</string>
<key>EnvironmentVariables</key><dict><key>PATH</key><string>{path_env}</string></dict>
<key>StartCalendarInterval</key><dict>{cal}</dict>
<key>StandardOutPath</key><string>{os.path.join(HERE, 'coach.log')}</string>
<key>StandardErrorPath</key><string>{os.path.join(HERE, 'coach.log')}</string>
</dict></plist>""")
        subprocess.run(["launchctl", "load", plist], capture_output=True)
        out.append(f"{kind} om {t}" + (f" op {s['week_dag']}" if wd else ""))
    return out


def already_sent(kind, day):
    tag = "Dagadvies" if kind == "daily" else "Weekoverzicht"
    return any(e.get("category") == "NOTE" and (e.get("name") or "").startswith(tag) for e in fetch_events(day, day))


def remote_messages(days=180):
    """Berichtenarchief uit de notities in intervals.icu (werkt ook in de cloud)."""
    evs = fetch_events(date.today() - timedelta(days=days), date.today())
    out = [(e["start_date_local"][:10], "week" if e["name"].startswith("Weekoverzicht") else "dag", e.get("description") or "")
           for e in evs if e.get("category") == "NOTE" and (e.get("name") or "").startswith(("Dagadvies", "Weekoverzicht"))]
    return sorted(out, reverse=True)


def run(kind, do_send=False, fallback=False):
    if fallback and already_sent(kind, date.today()):
        print(f"[{datetime.now():%Y-%m-%d %H:%M}] {kind}: al verstuurd vandaag, overgeslagen")
        return ""
    s = load_settings()
    if kind == "daily":
        msg, _ = daily_message(date.today(), s)
        k, d = "dag", date.today()
    else:
        record_prediction()
        msg, info = weekly_message(None, s)
        k, d = "week", info["cur"]["start"]
    p = save_message(k, msg, d)
    sent = send(k, msg, date.today(), s) if do_send else []
    print(f"[{datetime.now():%Y-%m-%d %H:%M}] {kind} → {p} {sent}")
    return msg


if __name__ == "__main__":
    kind = sys.argv[1] if len(sys.argv) > 1 else "daily"
    print(run(kind, "--send" in sys.argv, "--fallback" in sys.argv))
