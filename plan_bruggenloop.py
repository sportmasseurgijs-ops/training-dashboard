"""Trainingsplan Bruggenloop (4x kracht 50 min, 3x fiets, 2x lopen) 21,1 km (za 3 april 2027).

  .venv/bin/python plan_bruggenloop.py           -> toont overzicht (droog)
  .venv/bin/python plan_bruggenloop.py --apply   -> vervangt alle [Plan BL]-items vanaf vandaag en zet het plan in intervals.icu
"""
import sys
from datetime import date, timedelta

import coach as C
import horloge as HL

START = date(2026, 12, 23)      # vandaag (wo)
W1 = date(2026, 12, 28)         # maandag week 1
RACE = date(2027, 4, 3)         # za
TAG = "[Plan BL]"               # herkenbaar in de kalender

# ------------------------------------------------------------------ bouwstenen
KUIT = ("Kuitroutine (dagelijks, 10 min)\n"
        "Isometrische hielheffing 4x45 s (knie gestrekt en gebogen)\n"
        "Excentrisch afzakken van trede 3x12 per been, aangedane kant als laatste\n"
        "Soleus raise (knie gebogen) 3x15\n"
        "Tibialis raise 2x20\n"
        "Rekken gastrocnemius en soleus 2x45 s per been\n"
        "Foamrollen kuit 2 min")
KUITREGEL = ("Kuitregel: pijn tot 3/10 tijdens de training en geen toename de ochtend erna = doorgaan. "
             "Meer dan dat: plyo schrappen, loop vervangen door fiets Z2, na 48 uur opnieuw beoordelen.")


def run(minutes, steady=0, note=""):
    wu, cd = 5, 5
    main = minutes - wu - cd - steady
    txt = f"- {wu}m Z1 HR\n- {main}m Z2 HR\n"
    if steady:
        txt += f"- {steady}m Z3 HR\n"
    txt += f"- {cd}m Z1 HR\n\n"
    if steady:
        txt += "Laatste blok op halve-marathontempo, alleen bij een klachtenvrije kuit. Anders volledig Z2.\n"
    txt += "Praattempo in Z2. Geen intervallen.\nNa afloop 5 min rekken (kuit, hamstrings, heupbuigers).\n" + note
    return txt


def bike(steps, minutes, note=""):
    return steps + "\n\n" + note if note else steps, minutes


BIKE_HARD = {  # dinsdag, zwaar (VO2max)
    0: bike("Ramp test\nDoe in Zwift de standaard 'Ramp Test'.\nStel daarna de nieuwe FTP in, in Zwift en in intervals.icu (Settings, Ride, FTP).", 35),
    1: bike("- 12m ramp 50-75%\n\n5x\n- 3m 106-110%\n- 3m 50%\n\n- 8m 50%", 50),
    2: bike("- 12m ramp 50-75%\n\n4x\n- 4m 108-112%\n- 4m 50%\n\n- 8m 50%", 52),
    3: bike("- 10m ramp 50-75%\n\n3x\n- 8m 88-92%\n- 4m 55%\n\n- 8m 50%", 54),
    4: bike("- 12m ramp 50-75%\n\n5x\n- 4m 110-115%\n- 4m 50%\n\n- 8m 50%", 60),
    5: bike("- 12m ramp 50-75%\n\n8x\n- 30s 130%\n- 30s 50%\n\n- 4m 50%\n\n8x\n- 30s 130%\n- 30s 50%\n\n- 4m 50%\n\n8x\n- 30s 130%\n- 30s 50%\n\n- 4m 50%\n\n- 8m 50%", 56),
    6: bike("- 12m ramp 50-75%\n\n5x\n- 4m 108-112%\n- 4m 50%\n\n- 8m 50%", 60),
    7: bike("Ramp test (hertest)\nDoe in Zwift de 'Ramp Test'. Werk de FTP bij in Zwift en in intervals.icu.", 35),
    8: bike("- 12m ramp 50-75%\n\n6x\n- 4m 112-118%\n- 3m 50%\n\n- 8m 50%", 62),
    9: bike("- 12m ramp 50-75%\n\n10x\n- 40s 125%\n- 20s 50%\n\n- 5m 50%\n\n10x\n- 40s 125%\n- 20s 50%\n\n- 5m 50%\n\n10x\n- 40s 125%\n- 20s 50%\n\n- 5m 50%\n\n- 8m 50%", 65),
    10: bike("- 12m ramp 50-75%\n\n5x\n- 5m 110-115%\n- 4m 50%\n\n- 8m 50%", 65),
    11: bike("- 12m ramp 50-75%\n\n4x\n- 6m 106-110%\n- 4m 50%\n\n- 8m 50%", 60),
    12: bike("- 12m ramp 50-75%\n\n3x\n- 4m 108-112%\n- 4m 50%\n\n- 10m 50%", 46),
    13: bike("- 15m 55-65%\n\n3x\n- 1m 105%\n- 2m 50%\n\n- 6m 50%", 30),
}
BIKE_SS = {  # donderdag, sweetspot / drempel
    0: ("- 10m ramp 50-70%\n\n3x\n- 7m 85-90%\n- 3m 55%\n\n- 5m 50%", 45),
    1: ("- 10m ramp 50-70%\n\n3x\n- 10m 86-90%\n- 4m 55%\n\n- 6m 50%", 58),
    2: ("- 10m ramp 50-70%\n\n2x\n- 15m 88-92%\n- 5m 55%\n\n- 6m 50%", 56),
    3: ("- 45m 60-70%", 45),
    4: ("- 10m ramp 50-70%\n\n3x\n- 12m 90-94%\n- 4m 55%\n\n- 6m 50%", 64),
    5: ("- 10m ramp 50-70%\n\n2x\n- 15m 88-92%\n- 5m 55%\n\n- 6m 50%", 56),
    6: ("- 10m ramp 50-70%\n\n3x\n- 10m 94-98%\n- 4m 55%\n\n- 6m 50%", 58),
    7: ("- 45m 60-70%", 45),
    8: ("- 10m ramp 50-70%\n\n2x\n- 12m 95-100%\n- 4m 55%\n\n- 6m 50%", 48),
    9: ("- 10m ramp 50-70%\n\n3x\n- 8m 97-102%\n- 4m 55%\n\n- 6m 50%", 52),
    10: ("- 10m ramp 50-70%\n\n2x\n- 15m 95-100%\n- 4m 55%\n\n- 6m 50%", 54),
    11: ("- 10m ramp 50-70%\n\n2x\n- 15m 92-96%\n- 4m 55%\n\n- 6m 50%", 54),
    12: ("- 10m ramp 50-70%\n\n2x\n- 10m 92-96%\n- 5m 55%\n\n- 6m 50%", 46),
    13: ("- 30m 55-65%", 30),
}

FASE = [  # (naam, sets/reps, RPE)
    ("Fase 1 · Basis", "3x10-12", "RPE 7, 3 herhalingen in reserve"),
    ("Fase 2 · Kracht", "4x6-8", "RPE 8, 2 in reserve"),
    ("Fase 3 · Kracht en power", "4x4-6", "RPE 8-9, explosief omhoog"),
    ("Fase 4 · Onderhoud", "2x5", "RPE 6-7, fris blijven"),
]
PLYO = [
    "Plyo (vooraf, na warming-up): touwtjespringen 3x30 s, pogo-hops laag en tweebenig 3x15, step-down van box 2x8 per been",
    "Plyo: pogo-hops 3x20, box jumps 3x5, laterale lijnsprongen 3x15",
    "Plyo: eenbenige pogo 3x10 per been, bounding 3x20 m, depth drops 3x5, broad jumps 3x4",
    "Plyo: lichte pogo-hops 2x10 (in de raceweek geen plyo)",
]


def fase(wk):
    return 0 if wk <= 4 else 1 if wk <= 8 else 2 if wk <= 12 else 3


def lower_a(wk):
    f = fase(wk); n, sr, rpe = FASE[f]
    return (f"{n} · Lower A (kracht)\n{PLYO[f]}\n\n"
            f"Back squat (fase 1: goblet squat) {sr}\nRomanian deadlift {sr}\nBulgarian split squat {sr} per been\n"
            f"Hip thrust {sr}\nStaande kuitheffing zwaar 3x8-10\nSoleus raise zittend 3x12\n"
            f"Core: Pallof press 3x10 per kant, dead bug 3x8\n\n{rpe}\n\n{KUITREGEL}")


def lower_b(wk):
    f = fase(wk); n, sr, rpe = FASE[f]
    return (f"{n} · Lower B (functioneel en eenbenig)\n{PLYO[f]}\n\n"
            f"Step-up op box {sr} per been\nEenbenige RDL {sr} per been\nLaterale lunge 3x8 per kant\n"
            f"Copenhagen plank 3x20 s per kant\nTibialis raise 3x15\nEenbenige excentrische kuitheffing 3x10 per been\n"
            f"Farmer carry 3x30 m\n\n{rpe}\n\n{KUITREGEL}")


def upper_a(wk):
    f = fase(wk); n, sr, rpe = FASE[f]
    return (f"{n} · Upper A\nBankdrukken of DB press {sr}\nBarbell of DB row {sr}\nOverhead press {sr}\n"
            f"Lat pulldown of pull-ups {sr}\nFace pulls 3x15\nCore: side plank 3x30 s per kant, hollow hold 3x20 s\n\n{rpe}")


def upper_b(wk):
    f = fase(wk); n, sr, rpe = FASE[f]
    return (f"{n} · Upper B\nIncline DB press {sr}\nChest-supported row {sr}\nLandmine press {sr} per arm\n"
            f"Chin-ups (eventueel met band) {sr}\nSuitcase carry 3x30 m per kant\nBird dog 3x8 per kant\n\n{rpe}")


MOB = ("Mobiliteit, rekken en kuitroutine (20 min)\n"
       "Heupbuigers (kniestand) 2x45 s per kant\nHamstrings 2x45 s\n90/90 heup 2x6 per kant\n"
       "Thoracale rotatie 2x8 per kant\nCat-cow 10x\n\n" + KUIT)

# Lopen 2x per week: wo (duurloop, minuten), zo (lange duurloop, minuten), steady-blok op zo
RUNS = {1: (35, 45, 0), 2: (35, 50, 0), 3: (40, 60, 0), 4: (30, 45, 0),
        5: (40, 65, 0), 6: (45, 75, 0), 7: (45, 85, 0), 8: (35, 60, 0),
        9: (45, 90, 10), 10: (50, 100, 15), 11: (50, 105, 20), 12: (50, 110, 20),
        13: (40, 75, 20), 14: (30, 0, 0)}
# Zaterdag: derde fietsrit, duur met tempo-blokken
BIKE_SAT = {
    1: ("- 60m 60-70%", 60),
    2: ("- 15m 60-70%\n\n2x\n- 10m 76-85%\n- 5m 60%\n\n- 15m 60-70%", 60),
    3: ("- 10m 60-70%\n\n2x\n- 12m 76-85%\n- 5m 60%\n\n- 11m 60-70%", 55),
    4: ("- 50m 60-70%", 50),
    5: ("- 10m 60-70%\n\n2x\n- 12m 76-85%\n- 4m 60%\n\n- 6m 60-70%", 48),
    6: ("- 10m 60-70%\n\n3x\n- 3m 95%\n- 2m 80%\n- 3m 95%\n- 4m 60%\n\n- 9m 60-70%", 55),
    7: ("- 10m 60-70%\n\n2x\n- 12m 80-88%\n- 4m 60%\n\n- 3m 60-70%", 45),
    8: ("- 50m 60-70%", 50),
    9: ("- 40m 60-70%", 40),
    10: ("- 35m 60-70%", 35),
    11: ("- 30m 55-65%", 30),
    12: ("- 30m 55-65%", 30),
    13: ("- 30m 55-65%", 30),
}
HERSTEL = {4, 8}
BLOKKEN = {1: ("Blok 1 · Basis (wk 1-4)", "Aerobe basis, loopvolume voorzichtig opbouwen, krachttechniek. Week 4 is een herstelweek."),
           5: ("Blok 2 · Opbouw (wk 5-8)", "Zwaardere VO2max op de fiets, langere duurloop, kracht 4x6-8. Week 8 is herstel met FTP-hertest."),
           9: ("Blok 3 · Specifiek (wk 9-12)", "Lange duurloop naar 105-110 min met een afsluitend blok op halve-marathontempo (bij een klachtenvrije kuit). Fietsvolume iets omlaag."),
           13: ("Taper en race (wk 13-14)", "Volume omlaag en intensiteit kort, zodat je fris aan de start staat.")}


def smin(wk):
    if wk in HERSTEL:
        return 40
    if wk == 13:
        return 40
    return 45 if 9 <= wk <= 12 else 50


def ev(d, typ, name, desc, mins, cat="WORKOUT"):
    e = {"category": cat, "start_date_local": f"{d}T00:00:00", "name": f"{name} {TAG}", "description": desc}
    if cat == "WORKOUT" or cat.startswith("RACE"):
        e.update(type=typ, moving_time=int(mins * 60))
        if cat == "WORKOUT" and typ in ("WeightTraining", "Workout"):
            e["description"], e["moving_time"] = HL.with_steps(desc, "kracht" if typ == "WeightTraining" else "mobiliteit", mins)
    return e


def build():
    E = []
    # ---- week 0 (wo 23 t/m zo 27 dec)
    E += [ev(START, "Run", "Duurloop 35 min Z2", run(35), 35),
          ev(START, "Workout", "Mobiliteit en kuitroutine", MOB, 20),
          ev(START + timedelta(1), "WeightTraining", "Upper A", upper_a(0), 50),
          ev(START + timedelta(1), "VirtualRide", "Zwift Z2 45 min", "- 45m 60-70%", 45),
          ev(START + timedelta(2), "WeightTraining", "Lower A", lower_a(0), 50),
          ev(START + timedelta(3), "VirtualRide", "Zwift Z2 met korte aanzetten", "- 15m 55-70%\n\n5x\n- 30s 110%\n- 2m 55%\n\n- 20m 60-70%", 50),
          ev(START + timedelta(3), "WeightTraining", "Upper B", upper_b(0), 50),
          ev(START + timedelta(4), "Run", "Lange duurloop 40 min", run(40), 40)]
    # ---- week 1-14
    for wk in range(1, 15):
        mo = W1 + timedelta(weeks=wk - 1)
        d = lambda i: mo + timedelta(i)  # noqa: E731
        if wk in BLOKKEN:
            E.append(ev(mo, None, BLOKKEN[wk][0], BLOKKEN[wk][1], 0, "NOTE"))
        wo, zo, steady = RUNS[wk]
        h = " (herstelweek)" if wk in HERSTEL else ""
        race = wk == 14
        sm = smin(wk)
        # ma: Lower A (zwaar) + plyo
        if not race:
            E.append(ev(d(0), "WeightTraining", "Lower A" + h, lower_a(wk), sm))
        # di: Zwift VO2max + Upper A
        steps, bm = BIKE_HARD[wk - 1]
        E.append(ev(d(1), "VirtualRide", "Zwift Ramp test" if wk in (1, 8) else ("Zwift openers" if race else "Zwift VO2max"), steps, bm))
        E.append(ev(d(1), "WeightTraining", "Upper A" + (" licht" if race else ""), upper_a(wk), 30 if race else sm))
        # wo: duurloop + mobiliteit
        if race:
            E.append(ev(d(2), "Run", "Duurloop 30 min, 10 min racetempo",
                        run(30, 10).replace("Laatste blok", "10 min op racetempo als opfrisser.\nLaatste blok"), 30))
        else:
            E.append(ev(d(2), "Run", f"Duurloop {wo} min Z2{h}", run(wo), wo))
        E.append(ev(d(2), "Workout", "Mobiliteit en kuitroutine", MOB, 20))
        # do: Zwift drempel/sweetspot + Lower B
        s2, m2 = BIKE_SS[wk - 1]
        E.append(ev(d(3), "VirtualRide", "Zwift Z2" if wk in (4, 8, 14) else "Zwift sweetspot / drempel", s2, m2))
        if not race:
            E.append(ev(d(3), "WeightTraining", "Lower B" + h, lower_b(wk), sm))
        # vr: Upper B
        if race:
            E.append(ev(d(4), "Run", "Shake-out 20 min", run(20, note="Heel rustig, benen losmaken. Spullen klaarleggen."), 20))
        else:
            E.append(ev(d(4), "WeightTraining", "Upper B" + h, upper_b(wk), sm))
        # za: derde fietsrit of race
        if race:
            E.append(ev(d(5), "Run", "Bruggenloop 21,1 km",
                        "Racetempo bepalen na week 12 op basis van tempo en hartslag in de lange duurlopen. Eerste 5 km bewust rustig.\n"
                        "Ontbijt 3 uur vooraf, 15 min inlopen met een paar versnellingen.", 120, "RACE_A"))
        else:
            s3, m3 = BIKE_SAT[wk]
            E.append(ev(d(5), "VirtualRide", f"Zwift duur {m3} min" + (" met tempo" if "x" in s3 else ""), s3 + "\n\nCadans 85-95.", m3))
        # zo: lange duurloop
        if race:
            E.append(ev(d(6), "Walk", "Herstelwandeling 30-45 min", "Rustig wandelen en daarna de kuitroutine. Daarna evaluatie en het volgende blok.", 40))
        else:
            E.append(ev(d(6), "Run", f"Lange duurloop {zo} min" + (f" met {steady} min HM-tempo" if steady else "") + h, run(zo, steady), zo))
    # ---- week 15: herstel na race
    mo = W1 + timedelta(weeks=14)
    E.append(ev(mo, None, "Week 15 · Herstel na de race",
                "Licht bewegen, geen intensiteit. Evalueer de race; daarna volgt het nieuwe blok (doorbouwen naar 10 km en VO2max).", 0, "NOTE"))
    E += [ev(mo, "Workout", "Mobiliteit en kuitroutine", MOB, 20),
          ev(mo + timedelta(1), "VirtualRide", "Zwift Z1-Z2 40 min", "- 40m 55-65%", 40),
          ev(mo + timedelta(1), "WeightTraining", "Upper A", upper_a(13), 40),
          ev(mo + timedelta(3), "Run", "Herstelloop 25 min", run(25), 25),
          ev(mo + timedelta(3), "WeightTraining", "Lower B licht", lower_b(13), 40),
          ev(mo + timedelta(5), "VirtualRide", "Zwift Z2 50 min", "- 50m 60-70%", 50),
          ev(mo + timedelta(6), "Run", "Duurloop 40 min Z2", run(40), 40)]
    return E


def summary(E):
    import collections
    wk = collections.defaultdict(lambda: collections.Counter())
    for e in E:
        if e["category"] != "WORKOUT":
            continue
        d = date.fromisoformat(e["start_date_local"][:10])
        n = 0 if d < W1 else (d - W1).days // 7 + 1
        t = {"Run": "Loop", "VirtualRide": "Fiets", "WeightTraining": "Kracht", "Workout": "Mobiliteit", "Walk": "Wandel"}[e["type"]]
        wk[n][t] += e["moving_time"] / 60
    print(f"{'wk':>3} {'start':>6} {'Loop':>6} {'Fiets':>6} {'Kracht':>6} {'Mob':>5} {'Totaal':>7}")
    for n in sorted(wk):
        c = wk[n]
        st = START if n == 0 else W1 + timedelta(weeks=n - 1)
        print(f"{n:>3} {st:%d-%m} {c['Loop']/60:6.1f} {c['Fiets']/60:6.1f} {c['Kracht']/60:6.1f} {c['Mobiliteit']/60:5.1f} {sum(c.values())/60:7.1f}")


if __name__ == "__main__":
    E = build()
    summary(E)
    print(len(E), "items")
    if "--apply" in sys.argv:
        old = [e for e in C.fetch_events(START, RACE + timedelta(days=60)) if TAG in (e.get("name") or "")]
        for e in old:
            C.api("DELETE", f"/events/{e['id']}")
        print("verwijderd:", len(old))
        for e in E:
            C.api("POST", "/events", json=e)
        print("geplaatst:", len(E))
