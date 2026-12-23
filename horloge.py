"""Zet kracht- en mobiliteitsteksten om in getimede stappen voor Garmin (via intervals.icu).

Elke oefening wordt een eigen stap met timer; per been/kant/arm komt links en rechts apart
(links eerst, de aangedane rechterkant als laatste), met na elke set een rusttimer.
"""
import re

MARK = "Stappen op je horloge"
RE = re.compile(r"^(?P<name>.+?)\s+(?P<sets>\d+)x(?:(?P<lo>\d+)(?:-(?P<hi>\d+))?\s*(?P<unit>s|m)?\b)?\s*(?P<side>per (?:been|kant|arm))?(?P<rest>.*)$")
MIN = re.compile(r"^(?P<name>.+?)\s+(?P<n>\d+)\s*min\b(?P<rest>.*)$")
# rust na een set per type oefening (seconden)
REST_FASE = {"Fase 1": 75, "Fase 2": 120, "Fase 3": 150, "Fase 4": 90}
SKIP = ("RPE", "Kuitregel", "Fase", "Mobiliteit, rekken", "Kuitroutine", "Laatste blok", "Praattempo", "Na afloop")


def _clean(t):
    t = re.sub(r"\s+", " ", t.replace("(fase 1: goblet squat)", "(goblet)")).strip(" ,.:")
    return t[:40]


def _items(desc):
    """Lijst van (soort, tekst) uit de beschrijving."""
    out = []
    for line in desc.splitlines():
        line = line.strip()
        if not line or line.startswith("- ") or line.startswith(MARK) or line.startswith(SKIP) or re.match(r"^\d+x$", line):
            continue
        if line.startswith("Plyo"):
            body = line.split(":", 1)[1] if ":" in line else ""
            out += [("plyo", p) for p in body.split(",") if p.strip() and "geen plyo" not in p]
        elif line.startswith("Core:"):
            out += [("core", p) for p in line[5:].split(",") if p.strip()]
        else:
            out.append(("main", line))
    return out


def _blocks(desc, kind):
    fase = next((k for k in REST_FASE if k in desc), "Fase 1")
    B = []
    if kind == "kracht":
        B.append(dict(fixed=True, sets=1, work=[("Warming-up: fiets, roeier of touwtje", 300)], rest=0))
        B.append(dict(fixed=True, sets=1, work=[("Warming-up: lichte sets eerste oefening", 120)], rest=0))
    for typ, raw in _items(desc):
        raw = raw.strip()
        m, mm = RE.match(raw), MIN.match(raw)
        if mm and not (m and m["lo"]):
            B.append(dict(fixed=True, sets=1, work=[(_clean(mm["name"]), int(mm["n"]) * 60)], rest=0))
            continue
        if not m:
            continue
        name, sets = _clean(m["name"]), int(m["sets"])
        lo, hi, unit = m["lo"], m["hi"] or m["lo"], m["unit"]
        if not lo:  # bv. "Cat-cow 10x": herhalingen, geen sets
            B.append(dict(fixed=True, sets=1, work=[(f"{name} {sets} herh", max(30, sets * 4))], rest=0))
            continue
        reps = f"{lo}-{hi}" if m["hi"] else lo
        side = bool(m["side"])
        mob = kind == "mobiliteit"
        if unit == "s":
            work, label = int(hi), ""
        elif unit == "m":
            work, label = 40, f"{lo} m"
        else:
            r = int(hi)
            work = max(20, min(60, round(r * (1.5 if typ == "plyo" else 3 if mob else 4))))
            label = f"{reps} herh"
        main = typ == "main" and not mob
        if typ == "plyo":
            rest, floor = 60, 45
        elif mob:
            rest, floor = 10, 5
        elif typ == "core":
            rest, floor = 40, 20
        elif any(k in name.lower() for k in ("kuit", "soleus", "tibialis", "face pulls", "bird dog", "carry", "copenhagen")):
            rest, floor, main = 45, 30, False
        else:
            rest, floor = REST_FASE[fase], 60 if fase == "Fase 1" else 90
        txt = f"{name} {label}".strip()
        w = [(f"{txt} links", work), ("Wissel", 10 if not mob else 5), (f"{txt} rechts", work)] if side else [(txt, work)]
        B.append(dict(fixed=False, sets=sets, work=w, rest=rest, floor=floor, min_sets=1 if mob else 3 if main else 2, main=main))
    if kind == "kracht":
        B.append(dict(fixed=True, sets=1, work=[("Cooling-down: kuit en heup rekken", 180)], rest=0))
    return B


def _secs(B):
    return sum(b["sets"] * (sum(t for _, t in b["work"]) + b["rest"]) for b in B)


def build_steps(desc, kind, target_min=None):
    """kind: 'kracht' of 'mobiliteit'. Past rust en sets aan tot de geplande tijd. Geeft (stappentekst, seconden)."""
    B = _blocks(desc, kind)
    if target_min:
        goal = target_min * 60
        # 1) rust inkorten tot de ondergrens
        free = [b for b in B if not b["fixed"]]
        if target_min <= 40:  # herstel- of taperweek: hoofdoefeningen mogen naar 2 sets
            for b in free:
                if b.get("main"):
                    b["min_sets"] = 2
        while _secs(B) > goal and any(b["rest"] > b["floor"] for b in free):
            for b in free:
                if b["rest"] > b["floor"]:
                    b["rest"] = max(b["floor"], b["rest"] - 5)
        # 2) sets schrappen bij de langste blokken (niet onder het minimum)
        while _secs(B) > goal * 1.05:
            cand = [b for b in free if b["sets"] > b["min_sets"]]
            if not cand:
                break
            big = max(cand, key=lambda b: (not b.get("main"), b["sets"], sum(t for _, t in b["work"])))
            big["sets"] -= 1
    out = []
    for b in B:
        lines = [f"{b['sets']}x"] if b["sets"] > 1 else []
        lines += [f"- {t} {d}s" if d % 60 else f"- {t} {d // 60}m" for t, d in b["work"]]
        if b["rest"]:
            lines.append(f"- Rust {b['rest']}s")
        out.append("\n".join(lines))
    return "\n\n".join(out), _secs(B)


def with_steps(desc, kind, target_min=None):
    base = desc.split("\n\n" + MARK)[0].rstrip()
    steps, secs = build_steps(base, kind, target_min)
    return f"{base}\n\n{MARK} (elke oefening een timer, rust ertussen op timer; ben je eerder klaar, druk op lap):\n\n{steps}", secs
