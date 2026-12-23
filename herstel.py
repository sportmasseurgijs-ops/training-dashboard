"""Tabblad Herstel: overzicht, slaap, hart & HRV, calorieën & activiteit, ruwe data."""
from datetime import date, timedelta

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import coach as C

GREEN, ORANGE, RED, BLUE, GREY = "#2e9e6a", "#e08a1e", "#d9534f", "#2f6fdb", "#8a8f98"
SQ = {1: "Uitstekend", 2: "Goed", 3: "Matig", 4: "Slecht"}
FAMC = {"Lopen": GREEN, "Fietsen": BLUE, "Kracht": ORANGE, "Mobiliteit": GREY, "Wandelen": "#7a9e2e", "Zwemmen": "#1fa3b8", "Overig": GREY}


def _fam(t):
    t = t or ""
    if "Run" in t:
        return "Lopen"
    if "Ride" in t:
        return "Fietsen"
    if t == "WeightTraining":
        return "Kracht"
    if t in ("Workout", "Yoga"):
        return "Mobiliteit"
    if t in ("Walk", "Hike"):
        return "Wandelen"
    return "Zwemmen" if "Swim" in t else "Overig"


def kpi(col, label, value, sub="", tone=None):
    color = {"good": GREEN, "warn": ORANGE, "bad": RED}.get(tone, "inherit")
    col.markdown(f'<div class="kpi"><div class="l">{label}</div><div class="v" style="color:{color}">{value}</div>'
                 f'<div class="s">{sub}</div></div>', unsafe_allow_html=True)


def hm(h):
    if h is None or pd.isna(h):
        return "–"
    return f"{int(h)}u{int(round(h % 1 * 60)):02d}"


def layout(f, h=280, title=None):
    f.update_layout(height=h, margin=dict(l=0, r=0, t=36 if title else 10, b=0), title=dict(text=title, font=dict(size=14)) if title else None,
                    legend=dict(orientation="h", y=-0.18), hovermode="x unified", plot_bgcolor="rgba(0,0,0,0)")
    return f


def band(f, x, y, color=BLUE, name="7d gem."):
    m, sd = y.rolling(7, min_periods=3).mean(), y.rolling(28, min_periods=5).std()
    f.add_scatter(x=x, y=m + sd, line=dict(width=0), showlegend=False, hoverinfo="skip")
    f.add_scatter(x=x, y=m - sd, fill="tonexty", line=dict(width=0), fillcolor="rgba(47,111,219,0.10)", name="normaal bereik", hoverinfo="skip")
    f.add_scatter(x=x, y=m, name=name, line=dict(color=color, dash="dot"))


def stat(series, fn="mean"):
    s = series.dropna()
    return None if s.empty else getattr(s, fn)()


def bmr(s, weight):
    try:
        a, h, sex = int(s.get("leeftijd") or 0), float(s.get("lengte_cm") or 0), s.get("geslacht") or ""
    except (TypeError, ValueError):
        return None
    if not (a and h and sex and weight):
        return None
    return 10 * weight + 6.25 * h - 5 * a + (5 if sex == "Man" else -161)


def render(wellness_fn, acts_fn, S):
    c0, c1 = st.columns([3, 1])
    sub = c0.segmented_control("Onderdeel", ["Overzicht", "Readiness en stress", "Slaap", "Hart en HRV", "Calorieën en activiteit", "Ruwe data"],
                               default="Overzicht", label_visibility="collapsed", key="hsub") or "Overzicht"
    days = c1.selectbox("Periode", [14, 30, 90, 180, 365, 3650], index=1, key="hdays",
                        format_func=lambda d: "Alles" if d == 3650 else f"{d} dagen", label_visibility="collapsed")
    w_all = wellness_fn(days + 28)
    if w_all.empty:
        st.info("Nog geen herstel-data.")
        return
    start = pd.Timestamp(date.today() - timedelta(days=days))
    w = w_all[w_all.index >= start]
    sh = w.get("sleepH", pd.Series(index=w.index, dtype=float))
    target = float(S.get("slaap_min_uren", 7))

    # ============================================================ OVERZICHT
    if sub == "Overzicht":
        scores = []
        for d in w.index:
            r = C.recovery(w_all, d.date(), S)
            scores.append(r["score"])
        w = w.assign(score=scores)
        last = w.iloc[-1]
        k = st.columns(6)
        sc = last.score
        kpi(k[0], "Herstelscore", f"{sc:.0f}" if sc is not None and not pd.isna(sc) else "–",
            f"gem. {stat(w.score):.0f}" if stat(w.score) else "", "good" if sc and sc >= 70 else "warn" if sc and sc >= 50 else "bad" if sc else None)
        kpi(k[1], "Slaap afgelopen nacht", hm(last.get("sleepH")), f"score {last.sleepScore:.0f}" if pd.notna(last.get("sleepScore")) else "")
        kpi(k[2], "HRV", f"{last.hrv:.0f} ms" if pd.notna(last.get("hrv")) else "–", f"gem. {stat(w.hrv):.0f} ms" if stat(w.get('hrv', pd.Series(dtype=float))) else "")
        kpi(k[3], "Rusthartslag", f"{last.restingHR:.0f}" if pd.notna(last.get("restingHR")) else "–",
            f"gem. {stat(w.restingHR):.0f}" if stat(w.get('restingHR', pd.Series(dtype=float))) else "")
        rd = C.readiness(w_all, acts_fn(date.today() - timedelta(days=5), date.today()), w.index[-1].date(), S)
        kpi(k[4], "Readiness", f"{rd['score']:.0f}" if rd["score"] is not None else "–", rd["status"],
            "good" if (rd["score"] or 0) >= 75 else "warn" if (rd["score"] or 0) >= 50 else "bad" if rd["score"] is not None else None)
        kpi(k[5], "Vorm (TSB)", f"{last.tsb:+.0f}", f"fitness {last.ctl:.1f}")
        st.write("")
        f = go.Figure()
        f.add_bar(x=w.date, y=w.score, marker_color=[GREEN if v and v >= 70 else ORANGE if v and v >= 50 else RED for v in w.score.fillna(0)],
                  name="herstelscore", text=w.score.round(0), textposition="outside")
        f.add_hline(y=70, line=dict(color=GREEN, dash="dot", width=1))
        f.add_hline(y=50, line=dict(color=ORANGE, dash="dot", width=1))
        f.update_yaxes(range=[0, 110])
        st.plotly_chart(layout(f, 260, "Herstelscore per dag"))
        l, r = st.columns(2)
        f = go.Figure()
        f.add_bar(x=w.date, y=sh, marker_color=[GREEN if v >= target else ORANGE for v in sh.fillna(0)], name="slaap (u)")
        f.add_hline(y=target, line=dict(color=GREY, dash="dash"), annotation_text=f"doel {target:g} u")
        l.plotly_chart(layout(f, 240, "Slaap"))
        f = go.Figure()
        if "hrv" in w:
            f.add_scatter(x=w.date, y=w.hrv, name="HRV (ms)", mode="lines+markers", line=dict(color=GREEN), connectgaps=True)
        if "restingHR" in w:
            f.add_scatter(x=w.date, y=w.restingHR, name="Rust-HR", mode="lines+markers", line=dict(color=RED), yaxis="y2", connectgaps=True)
        f.update_layout(yaxis2=dict(overlaying="y", side="right"))
        r.plotly_chart(layout(f, 240, "HRV en rusthartslag"))
        # samenvatting in tekst
        rec = C.recovery(w_all, w.index[-1].date(), S)
        with st.container(border=True):
            st.markdown(f"**Vandaag: {C.STATUS_LABEL[rec['status']]}**  \n" + "  \n".join(f"- {x}" for x in rec["redenen"]))

    # ============================================================ READINESS EN STRESS
    elif sub == "Readiness en stress":
        a5 = acts_fn(date.today() - timedelta(days=days + 5), date.today())
        rd = C.readiness(w_all, a5, w.index[-1].date(), S)
        tone = lambda v: "good" if v >= 75 else "warn" if v >= 50 else "bad"
        si = C.stress_index(w_all, S)
        si_w = si[si.index >= start]
        k = st.columns(4)
        kpi(k[0], "Training readiness", f"{rd['score']:.0f}" if rd["score"] is not None else "–", rd["status"], tone(rd["score"]) if rd["score"] is not None else None)
        kpi(k[1], "Hersteltijd", f"{rd['hersteltijd']:.0f} u" if rd["hersteltijd"] and rd["hersteltijd"] >= 1 else "0 u", "geschat op basis van je laatste trainingen")
        lsi = si_w.dropna()
        kpi(k[2], "Stress vandaag", f"{lsi.iloc[-1]:.0f}" if not lsi.empty else "–", f"gem. {lsi.mean():.0f} over periode" if not lsi.empty else "",
            None if lsi.empty else ("good" if lsi.iloc[-1] < 40 else "warn" if lsi.iloc[-1] < 60 else "bad"))
        subj = w.get("stress", pd.Series(dtype=float)).dropna()
        kpi(k[3], "Eigen stressscore", f"{subj.iloc[-1]:.0f} / 4" if not subj.empty else "–", "invullen bij Vandaag, Hoe voel je je")
        st.write("")
        if rd["parts"]:
            l, r = st.columns([2, 3], gap="large")
            with l:
                st.markdown("**Waar de readiness uit bestaat**")
                for name, (v, txt) in rd["parts"].items():
                    col = GREEN if v >= 75 else ORANGE if v >= 50 else RED
                    st.markdown(f'<div style="margin:6px 0 2px;font-size:.9rem"><b>{name}</b> <span style="color:#8a8f98">· {txt}</span></div>'
                                f'<div style="background:#eef0f3;border-radius:4px;height:8px"><div style="width:{v:.0f}%;background:{col};height:8px;border-radius:4px"></div></div>',
                                unsafe_allow_html=True)
            with r:
                hist = []
                for d in w.index:
                    hist.append(C.readiness(w_all, a5, d.date(), S)["score"])
                hs = pd.Series(hist, index=w.index, dtype=float)
                f = go.Figure()
                f.add_bar(x=w.date, y=hs, marker_color=[GREEN if v >= 75 else ORANGE if v >= 50 else RED for v in hs.fillna(0)], name="readiness",
                          text=hs.round(0), textposition="outside")
                f.update_yaxes(range=[0, 110])
                st.plotly_chart(layout(f, 260, "Training readiness per dag"))
        f = go.Figure()
        f.add_bar(x=si_w.index, y=si_w, marker_color=[GREEN if v < 40 else ORANGE if v < 60 else RED for v in si_w.fillna(0)], name="stress (berekend)")
        if not subj.empty:
            f.add_scatter(x=subj.index, y=(subj - 1) / 3 * 100, mode="markers", marker=dict(size=10, color=GREY, symbol="diamond"), name="eigen score")
        f.update_yaxes(range=[0, 100])
        st.plotly_chart(layout(f, 260, "Stress per dag (hoger = meer belasting)"))
        l, r = st.columns(2)
        for col, key, lab, colr in ((l, "avgSleepingHR", "Hartslag tijdens slaap", RED), (r, "respiration", "Ademhaling (/min)", BLUE)):
            ser = w.get(key, pd.Series(dtype=float)).dropna()
            if not ser.empty:
                f = go.Figure()
                f.add_scatter(x=ser.index, y=ser, mode="lines+markers", line=dict(color=colr), name=lab)
                col.plotly_chart(layout(f, 220, lab))
        with st.container(border=True):
            st.markdown(
                "**Hoe dit werkt.** Garmin stuurt Training Readiness, Body Battery en stress niet door naar intervals.icu, "
                "dus die getallen kun je hier niet 1-op-1 zien. Deze pagina berekent ze daarom zelf, op dezelfde manier als Garmin: "
                "uit je slaap (afgelopen nacht en de laatste 3 nachten), HRV-status (7 dagen tegen je baseline), acute belasting "
                "en geschatte hersteltijd na je laatste trainingen. Stress komt uit je HRV en rusthartslag tegen je baseline, "
                "plus je eigen stressscore als je die invult. Met maar een paar weken data zijn de waarden nog grof; ze worden "
                "nauwkeuriger naarmate er meer nachten binnenkomen.  \n"
                "**Lezen:** 75+ is klaar voor een zware training, 50-75 normaal trainen, onder 50 rustig of hersteltraining."
            )

    # ============================================================ SLAAP
    elif sub == "Slaap":
        if sh.dropna().empty:
            st.info("Nog geen slaapdata.")
            return
        last7, prev7 = sh.iloc[-7:], sh.iloc[-14:-7]
        debt = max(0.0, sum(target - v for v in last7.dropna()))
        under = int((sh.dropna() < target).sum())
        sd_min = stat(sh, "std")
        k = st.columns(6)
        ln = sh.dropna()
        kpi(k[0], "Afgelopen nacht", hm(ln.iloc[-1]), f"score {w.sleepScore.dropna().iloc[-1]:.0f}" if "sleepScore" in w and w.sleepScore.notna().any() else "",
            "good" if ln.iloc[-1] >= target else "warn")
        kpi(k[1], "Gemiddeld 7 dagen", hm(stat(last7)), f"vorige 7: {hm(stat(prev7))}" if stat(prev7) else "")
        kpi(k[2], f"Gemiddeld {days if days < 3650 else 'alles'} d", hm(stat(sh)), f"{len(ln)} nachten gemeten")
        kpi(k[3], "Slaaptekort 7 dagen", hm(debt), f"t.o.v. doel {target:g} u/nacht", "good" if debt < 1 else "warn" if debt < 4 else "bad")
        kpi(k[4], "Nachten onder doel", f"{under} / {len(ln)}", f"{under / len(ln) * 100:.0f}%")
        kpi(k[5], "Regelmaat", f"± {sd_min * 60:.0f} min" if sd_min else "–", "spreiding slaapduur", "good" if sd_min and sd_min < 0.75 else "warn")
        st.write("")
        f = go.Figure()
        f.add_bar(x=w.date, y=sh, name="slaapduur", marker_color=[GREEN if v >= target else ORANGE if v >= target - 1 else RED for v in sh.fillna(0)],
                  text=[hm(v) if pd.notna(v) else "" for v in sh], textposition="outside")
        f.add_scatter(x=w.date, y=sh.rolling(7, min_periods=3).mean(), name="7d gem.", line=dict(color=BLUE, dash="dot"))
        f.add_hline(y=target, line=dict(color=GREY, dash="dash"), annotation_text=f"doel {target:g} u")
        f.update_yaxes(range=[0, max(10, (sh.max() or 0) + 1)], title="uur")
        st.plotly_chart(layout(f, 300, "Slaapduur per nacht"))
        l, r = st.columns(2)
        if "sleepScore" in w and w.sleepScore.notna().any():
            f = go.Figure()
            f.add_scatter(x=w.date, y=w.sleepScore, mode="lines+markers", name="slaapscore", line=dict(color=BLUE), connectgaps=True)
            for y0, y1, c in ((0, 60, "rgba(217,83,79,.08)"), (60, 80, "rgba(224,138,30,.08)"), (80, 100, "rgba(46,158,106,.08)")):
                f.add_hrect(y0=y0, y1=y1, fillcolor=c, line_width=0)
            f.update_yaxes(range=[0, 100])
            l.plotly_chart(layout(f, 260, "Slaapscore (Garmin)"))
        if "sleepQuality" in w and w.sleepQuality.notna().any():
            q = w.sleepQuality.dropna().astype(int).map(SQ).value_counts().reindex(list(SQ.values())).fillna(0)
            f = go.Figure(go.Bar(x=q.index, y=q.values, marker_color=[GREEN, "#7fbf7f", ORANGE, RED], text=q.values.astype(int), textposition="auto"))
            r.plotly_chart(layout(f, 260, "Slaapkwaliteit (aantal nachten)"))
        l, r = st.columns(2)
        dow = pd.DataFrame({"dag": w.date.dt.weekday, "u": sh}).dropna().groupby("dag").u.mean().reindex(range(7))
        f = go.Figure(go.Bar(x=C.DAGEN, y=dow.values, marker_color=[GREEN if v >= target else ORANGE for v in dow.fillna(0)],
                             text=[hm(v) if pd.notna(v) else "" for v in dow.values], textposition="auto"))
        f.add_hline(y=target, line=dict(color=GREY, dash="dash"))
        l.plotly_chart(layout(f, 260, "Gemiddelde slaap per weekdag (nacht vóór die dag)"))
        if "hrv" in w:
            pair = pd.DataFrame({"slaap": sh, "hrv": w.hrv}).dropna()
            f = go.Figure(go.Scatter(x=pair.slaap, y=pair.hrv, mode="markers", marker=dict(size=10, color=BLUE),
                                     text=[d.strftime("%d-%m") for d in pair.index], hovertemplate="%{text}: %{x:.1f} u · HRV %{y:.0f}<extra></extra>"))
            if len(pair) >= 4:
                b, c = np.polyfit(pair.slaap, pair.hrv, 1)
                xs = np.linspace(pair.slaap.min(), pair.slaap.max(), 10)
                f.add_scatter(x=xs, y=b * xs + c, mode="lines", line=dict(color=GREY, dash="dot"), name="trend")
                r.caption(f"Per extra uur slaap ligt je HRV gemiddeld {b:+.0f} ms {'hoger' if b > 0 else 'lager'} (op basis van {len(pair)} nachten).")
            f.update_xaxes(title="uur slaap")
            f.update_yaxes(title="HRV (ms)")
            r.plotly_chart(layout(f, 260, "Slaap en HRV van diezelfde ochtend"))
        with st.container(border=True):
            avg = stat(last7)
            tips = []
            if avg and avg < target:
                tips.append(f"Je slaapt de afgelopen week gemiddeld {hm(avg)}, onder je doel van {target:g} u. Een vaste bedtijd met 30 min extra helpt het snelst.")
            if sd_min and sd_min > 0.75:
                tips.append("Je slaapduur wisselt flink per nacht. Regelmaat (zelfde bed- en opsta-tijd) verbetert herstel en HRV.")
            if debt >= 4:
                tips.append(f"Slaaptekort van {hm(debt)} deze week: houd zware trainingen beperkt tot dat is ingehaald.")
            if not tips:
                tips.append("Slaap is op orde. Zo houden, zeker in de zwaardere trainingsweken.")
            st.markdown("**Duiding**  \n" + "  \n".join(f"- {t}" for t in tips))
        st.caption("Slaapfasen (diep, REM, licht) en bedtijden levert Garmin niet door aan intervals.icu; die staan alleen in Garmin Connect.")

    # ============================================================ HART & HRV
    elif sub == "Hart en HRV":
        k = st.columns(5)
        hrv = w.get("hrv", pd.Series(dtype=float))
        rhr = w.get("restingHR", pd.Series(dtype=float))
        if hrv.notna().any():
            lh = hrv.dropna().iloc[-1]
            b7, b28 = stat(hrv.iloc[-8:-1]), stat(w_all.hrv.iloc[-29:-1]) if "hrv" in w_all else None
            d7 = (lh - b7) / b7 * 100 if b7 else None
            kpi(k[0], "HRV vandaag", f"{lh:.0f} ms", f"{d7:+.0f}% t.o.v. 7d" if d7 is not None else "",
                "good" if d7 is not None and d7 >= -5 else "warn" if d7 is not None and d7 >= -S["hrv_daling_pct"] else "bad" if d7 is not None else None)
            kpi(k[1], "HRV 7 dagen", f"{b7:.0f} ms" if b7 else "–", f"28d: {b28:.0f} ms" if b28 else "")
            cv = stat(hrv.iloc[-7:], "std") / stat(hrv.iloc[-7:]) * 100 if hrv.iloc[-7:].notna().sum() >= 3 else None
            kpi(k[2], "HRV-schommeling", f"{cv:.0f}%" if cv else "–", "variatie 7 dagen (laag = stabiel)", "good" if cv and cv < 10 else "warn" if cv else None)
        if rhr.notna().any():
            lr = rhr.dropna().iloc[-1]
            r7 = stat(rhr.iloc[-8:-1])
            kpi(k[3], "Rusthartslag", f"{lr:.0f} bpm", f"7d gem. {r7:.0f}" if r7 else "", "good" if r7 and lr <= r7 + 2 else "warn" if r7 else None)
            kpi(k[4], "Laagste rust-HR", f"{rhr.min():.0f} bpm", f"hoogste {rhr.max():.0f}")
        st.write("")
        l, r = st.columns(2)
        if hrv.notna().any():
            f = go.Figure()
            band(f, w.date, hrv)
            f.add_scatter(x=w.date, y=hrv, mode="lines+markers", name="HRV", line=dict(color=GREEN), connectgaps=True)
            l.plotly_chart(layout(f, 280, "HRV (rMSSD, ms)"))
        if rhr.notna().any():
            f = go.Figure()
            band(f, w.date, rhr, color=RED)
            f.add_scatter(x=w.date, y=rhr, mode="lines+markers", name="rust-HR", line=dict(color=RED), connectgaps=True)
            r.plotly_chart(layout(f, 280, "Rusthartslag (bpm)"))
        if "avgSleepingHR" in w and w.avgSleepingHR.notna().any():
            f = go.Figure(go.Scatter(x=w.date, y=w.avgSleepingHR, mode="lines+markers", line=dict(color=ORANGE)))
            st.plotly_chart(layout(f, 240, "Hartslag tijdens slaap"))
        st.caption("Het normale bereik is je 7-daags gemiddelde ± de spreiding van de afgelopen 28 dagen. "
                   "Een waarde onder het bereik (HRV) of erboven (rust-HR) wijst op onvolledig herstel, stress of beginnende ziekte.")

    # ============================================================ CALORIEËN & ACTIVITEIT
    elif sub == "Calorieën en activiteit":
        a = acts_fn(date.today() - timedelta(days=days), date.today())
        if not a.empty:
            a = a.assign(fam=a.type.map(_fam), d=a.start.dt.normalize(), kcal=a.calories.fillna(0) if "calories" in a else 0)
        per_day = a.groupby("d").kcal.sum().reindex(pd.date_range(start, pd.Timestamp(date.today())), fill_value=0) if not a.empty else pd.Series(dtype=float)
        weight = float(S.get("gewicht_kg") or 75)
        b = bmr(S, weight)
        steps = w.get("steps", pd.Series(dtype=float))
        k = st.columns(6)
        kpi(k[0], "Trainingskcal vandaag", f"{per_day.iloc[-1]:.0f}" if len(per_day) else "–")
        kpi(k[1], "Gem. per dag (7d)", f"{per_day.iloc[-7:].mean():.0f} kcal" if len(per_day) else "–",
            f"30d: {per_day.iloc[-30:].mean():.0f} kcal" if len(per_day) >= 14 else "")
        kpi(k[2], "Gem. per training", f"{a.kcal[a.kcal > 0].mean():.0f} kcal" if not a.empty and (a.kcal > 0).any() else "–",
            f"{len(a)} trainingen")
        kpi(k[3], "Deze week", f"{per_day[per_day.index >= pd.Timestamp(date.today() - timedelta(days=date.today().weekday()))].sum():.0f} kcal" if len(per_day) else "–")
        kpi(k[4], "Gem. stappen", f"{stat(steps):,.0f}".replace(",", ".") if stat(steps) else "–", f"vandaag {steps.dropna().iloc[-1]:,.0f}".replace(",", ".") if steps.notna().any() else "")
        if b:
            tdee = b * 1.2 + per_day.iloc[-7:].mean() + max(0, (stat(steps.iloc[-7:]) or 0) - 3000) * 0.04 * weight / 70
            kpi(k[5], "Verbruik per dag", f"± {tdee:,.0f} kcal".replace(",", "."), f"schatting · voor -0,5 kg/week: ± {tdee - 550:,.0f}".replace(",", "."))
        else:
            kpi(k[5], "Totaal verbruik", "–", "vul leeftijd, lengte en geslacht in bij Instellingen")
        st.write("")
        if not a.empty:
            f = go.Figure()
            pd_f = a.groupby(["d", "fam"]).kcal.sum().reset_index()
            for fm, g in pd_f.groupby("fam"):
                f.add_bar(x=g.d, y=g.kcal, name=fm, marker_color=FAMC.get(fm, GREY))
            f.add_scatter(x=per_day.index, y=per_day.rolling(7, min_periods=1).mean(), name="7d gem.", line=dict(color="#444", dash="dot"))
            f.update_layout(barmode="stack")
            st.plotly_chart(layout(f, 300, "Trainingscalorieën per dag"))
            l, r = st.columns(2)
            wk = a.assign(week=a.start.dt.to_period("W").dt.start_time).groupby("week").kcal.sum()
            f = go.Figure(go.Bar(x=wk.index, y=wk.values, marker_color=BLUE, text=wk.round(0).astype(int), textposition="auto"))
            l.plotly_chart(layout(f, 260, "Per week"))
            t = a.groupby("fam").agg(trainingen=("id", "count"), totaal=("kcal", "sum"), uren=("moving_time", lambda x: x.sum() / 3600))
            t["gem. per training"] = (t.totaal / t.trainingen).round(0)
            t["per uur"] = (t.totaal / t.uren.replace(0, np.nan)).round(0)
            t = t.rename_axis("Sport").reset_index()
            t["totaal"] = t.totaal.round(0).astype(int)
            t["uren"] = t.uren.round(1)
            r.markdown("**Per sport**")
            r.dataframe(t, hide_index=True, width="stretch")
        if steps.notna().any():
            f = go.Figure()
            f.add_bar(x=w.date, y=steps, marker_color=[GREEN if v >= 8000 else ORANGE if v >= 5000 else RED for v in steps.fillna(0)], name="stappen")
            f.add_hline(y=8000, line=dict(color=GREY, dash="dash"), annotation_text="8.000")
            st.plotly_chart(layout(f, 240, "Stappen per dag"))
        if "weight" in w and w.weight.notna().any():
            f = go.Figure(go.Scatter(x=w.date, y=w.weight, mode="lines+markers", line=dict(color=BLUE), connectgaps=True))
            (f.add_hline(y=float(S["doelgewicht"]), line=dict(color=GREEN, dash="dash"), annotation_text=f"doel {S['doelgewicht']} kg") if S.get("doelgewicht") else None)
            st.plotly_chart(layout(f, 240, "Gewicht"))
        if "kcalConsumed" in w and w.kcalConsumed.notna().any():
            f = go.Figure()
            f.add_bar(x=w.date, y=w.kcalConsumed, name="gegeten", marker_color=ORANGE)
            st.plotly_chart(layout(f, 240, "Calorie-inname"))
        st.caption("Trainingscalorieën komen van je horloge/Zwift. Totaal verbruik per dag is een schatting (Mifflin-St Jeor + training + stappen). "
                   "Calorie-inname verschijnt hier als je die logt (bijv. MyFitnessPal gekoppeld aan intervals.icu). Gewicht: weegschaal of handmatig via Vandaag.")

    # ============================================================ RUWE DATA
    else:
        avail = [k_ for k_ in C.WELLNESS_FIELDS if k_ in w and w[k_].notna().any()]
        st.dataframe(w[["id"] + avail].sort_index(ascending=False).rename(columns={k_: C.WELLNESS_FIELDS[k_][0] for k_ in avail}),
                     hide_index=True, width="stretch")
        st.download_button("Download CSV", w[["id"] + avail].to_csv(index=False), "herstel.csv")
