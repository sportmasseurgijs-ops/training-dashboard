"""Detailvenster voor een agenda-item: gepland schema + uitgevoerde activiteit."""
from datetime import timedelta

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import coach as C

PZ = [(55, "#009e80", "Z1"), (75, "#009e00", "Z2"), (90, "#ffcb0e", "Z3"), (105, "#ff7f0e", "Z4"),
      (120, "#dd0447", "Z5"), (150, "#6633cc", "Z6"), (999, "#504861", "Z7")]
HZ = {1: "#009e80", 2: "#009e00", 3: "#ffcb0e", 4: "#ff7f0e", 5: "#dd0447", 6: "#6633cc", 7: "#504861"}


def _flat(steps):
    out = []
    for s in steps or []:
        if s.get("steps"):
            for _ in range(int(s.get("reps") or 1)):
                out += _flat(s["steps"])
        else:
            out.append(s)
    return out


def _target(s):
    for k in ("power", "hr", "pace", "cadence"):
        t = s.get(k)
        if t:
            a = t.get("start", t.get("value"))
            b = t.get("end", a)
            return k, t.get("units", ""), a, b
    return None, "", None, None


def _color(kind, units, v):
    if v is None:
        return "#8a8f98"
    if "zone" in (units or ""):
        return HZ.get(int(round(v)), "#8a8f98")
    return next(c for lim, c, _ in PZ if v <= lim)


def profile(wd, ftp=None):
    steps = _flat(wd.get("steps"))
    if not steps:
        return None
    f, t, units_seen = go.Figure(), 0, set()
    for s in steps:
        dur = s.get("duration") or 0
        kind, units, a, b = _target(s)
        if not dur or a is None:
            t += dur
            continue
        units_seen.add((kind, units))
        mid = (a + b) / 2
        hover = f"{dur // 60}:{dur % 60:02d} · {a:g}" + (f"-{b:g}" if b != a else "") + f" {units}"
        if kind == "power" and "%" in units and ftp:
            hover += f" ({a * ftp / 100:.0f}" + (f"-{b * ftp / 100:.0f}" if b != a else "") + " W)"
        f.add_scatter(x=[t / 60, t / 60, (t + dur) / 60, (t + dur) / 60], y=[0, a, b, 0], fill="toself", mode="lines",
                      line=dict(width=0.5, color=_color(kind, units, mid)), fillcolor=_color(kind, units, mid),
                      hoverinfo="text", text=hover, showlegend=False)
        t += dur
    kind, units = next(iter(units_seen)) if units_seen else ("", "")
    ylab = {"%ftp": "% FTP", "hr_zone": "hartslagzone", "%lthr": "% LTHR", "%hr": "% max HR", "pace_zone": "tempozone"}.get(units, units)
    f.update_layout(height=200, margin=dict(l=0, r=0, t=10, b=0), xaxis_title="minuten", yaxis_title=ylab,
                    plot_bgcolor="rgba(0,0,0,0)")
    return f


def zone_bars(zones, title):
    """zones: lijst (naam, seconden, kleur)."""
    zones = [z for z in zones if z[1]]
    if not zones:
        return None
    f = go.Figure(go.Bar(x=[z[1] / 60 for z in zones], y=[z[0] for z in zones], orientation="h",
                         marker_color=[z[2] for z in zones], text=[f"{z[1] // 60:.0f} min" for z in zones], textposition="auto"))
    f.update_layout(height=40 + 26 * len(zones), margin=dict(l=0, r=0, t=26, b=0), title=dict(text=title, font=dict(size=13)),
                    xaxis_title=None, yaxis=dict(autorange="reversed"))
    return f


def _m(cols, i, label, value):
    if value not in (None, "", "–"):
        cols[i[0] % len(cols)].metric(label, value)
        i[0] += 1


def _pace(sec, m):
    if not m or not sec:
        return None
    p = sec / (m / 1000)
    return f"{int(p // 60)}:{int(p % 60):02d} /km"


@st.dialog("Training", width="large")
def show(it, fam_color, on_change):
    e, a = it.get("ev"), it.get("act")
    status = {"done": "Gedaan", "missed": "Gemist", "planned": "Gepland", "extra": "Extra (niet gepland)", "note": ""}.get(it["status"], "")
    st.markdown(f"<div style='border-left:5px solid {fam_color};padding-left:10px'>"
                f"<div style='font-size:1.25rem;font-weight:650'>{it['name']}</div>"
                f"<div style='opacity:.7'>{it['fam']} · {C.DAG_LANG[it['day'].weekday()]} {it['day']:%d-%m-%Y}"
                f"{' · ' + status if status else ''}</div></div>", unsafe_allow_html=True)
    st.write("")

    # ---------------- gepland
    if e is not None:
        wd = e.get("workout_doc") or {}
        if e.get("category") == "WORKOUT":
            st.markdown("##### Schema")
            cols, i = st.columns(4), [0]
            _m(cols, i, "Duur", f"{round((e.get('moving_time') or wd.get('duration') or 0) / 60)} min")
            _m(cols, i, "Load", f"{e['icu_training_load']:.0f}" if e.get("icu_training_load") else None)
            _m(cols, i, "Intensiteit", f"{e['icu_intensity']:.0f}%" if e.get("icu_intensity") else None)
            _m(cols, i, "FTP gebruikt", f"{e['icu_ftp']} W" if e.get("icu_ftp") and "Ride" in (e.get("type") or "") else None)
            fig = profile(wd, e.get("icu_ftp"))
            if fig:
                st.plotly_chart(fig, key=f"prof{e['id']}")
            zt = wd.get("zoneTimes") or []
            zb = zone_bars([(z.get("name"), z.get("secs") or 0, z.get("color") or "#888") for z in zt], "Geplande tijd per zone")
            if zb:
                st.plotly_chart(zb, key=f"zt{e['id']}")
        if it["desc"]:
            st.markdown("##### Inhoud")
            lines = [l for l in it["desc"].splitlines()]
            st.markdown("  \n".join(l if l.strip() else "" for l in lines))

    # ---------------- uitgevoerd
    if a is not None:
        st.divider()
        st.markdown("##### Uitgevoerd")
        cols, i = st.columns(4), [0]
        def g(k):
            v = a.get(k) if k in a else None
            if isinstance(v, (list, dict)):
                return v
            return None if v is None or pd.isna(v) else v
        _m(cols, i, "Duur", f"{round(a.moving_time / 60)} min")
        _m(cols, i, "Afstand", f"{a.distance / 1000:.2f} km" if g("distance") else None)
        _m(cols, i, "Tempo", _pace(a.moving_time, g("distance")) if "Run" in (a.type or "") or a.type == "Walk" else None)
        _m(cols, i, "Snelheid", f"{g('average_speed') * 3.6:.1f} km/u" if g("average_speed") and "Ride" in (a.type or "") else None)
        _m(cols, i, "Gem. hartslag", f"{g('average_heartrate'):.0f} bpm" if g("average_heartrate") else None)
        _m(cols, i, "Max. hartslag", f"{g('max_heartrate'):.0f} bpm" if g("max_heartrate") else None)
        _m(cols, i, "Gem. vermogen", f"{g('icu_average_watts'):.0f} W" if g("icu_average_watts") else None)
        _m(cols, i, "Gewogen vermogen", f"{g('icu_weighted_avg_watts'):.0f} W" if g("icu_weighted_avg_watts") else None)
        _m(cols, i, "Load", f"{a.icu_training_load:.0f}")
        _m(cols, i, "Intensiteit", f"{g('icu_intensity'):.0f}%" if g("icu_intensity") else None)
        _m(cols, i, "Cadans", f"{g('average_cadence'):.0f}" if g("average_cadence") else None)
        _m(cols, i, "Hoogtemeters", f"{g('total_elevation_gain'):.0f} m" if g("total_elevation_gain") else None)
        _m(cols, i, "Kcal", f"{g('calories'):.0f}" if g("calories") else None)
        _m(cols, i, "Decoupling", f"{g('decoupling'):.1f}%" if g("decoupling") is not None else None)
        _m(cols, i, "Efficiency factor", f"{g('icu_efficiency_factor'):.2f}" if g("icu_efficiency_factor") else None)
        _m(cols, i, "Trimp", f"{g('trimp'):.0f}" if g("trimp") else None)
        hz = g("icu_hr_zone_times")
        if isinstance(hz, list) and any(hz):
            zb = zone_bars([(f"Z{j + 1}", s_, HZ.get(j + 1, "#888")) for j, s_ in enumerate(hz)], "Tijd per hartslagzone")
            if zb:
                st.plotly_chart(zb, key=f"hz{a['id']}")
        pz = g("icu_zone_times")
        if isinstance(pz, list) and pz and isinstance(pz[0], dict) and any(z.get("secs") for z in pz):
            cmap = {z[2]: z[1] for z in PZ}
            zb = zone_bars([(z.get("id"), z.get("secs") or 0, cmap.get(z.get("id"), "#888")) for z in pz if str(z.get("id", "")).startswith("Z")],
                           "Tijd per vermogenszone")
            if zb:
                st.plotly_chart(zb, key=f"pz{a['id']}")
        iv = g("interval_summary")
        if isinstance(iv, list) and iv:
            st.markdown("**Intervallen:** " + " · ".join(map(str, iv)))
        st.link_button("Openen in intervals.icu", f"https://intervals.icu/activities/{a['id']}")

    # ---------------- naar horloge / Zwift
    if e is not None and e.get("category") == "WORKOUT":
        st.divider()
        st.markdown("##### Naar horloge")
        typ = e.get("type") or ""
        c1, c2, c3 = st.columns([2, 1, 1])
        if c1.button("Nu naar Garmin sturen" + (" en Zwift" if "Ride" in typ else ""), type="primary", width="stretch", key=f"push{e['id']}"):
            with st.spinner("Versturen via intervals.icu…"):
                ok, last, errs = C.push_to_devices([e["id"]])
            if errs:
                st.error(f"Garmin meldt een fout: {errs[e['id']]}")
            elif ok:
                st.success(f"Verstuurd om {C.fmt_utc(last)}. Open de Garmin Connect-app of sync je horloge; "
                           "de workout staat dan in je agenda op het horloge en onder Training, Workouts.")
            else:
                st.info("Opgeslagen; intervals.icu verstuurt hem bij de volgende sync-ronde (meestal binnen een paar minuten).")
        try:
            c2.download_button("FIT-bestand", C.download_workout(e["id"], ".fit"), f"{it['name']}.fit", width="stretch",
                               key=f"fit{e['id']}", help="Handmatig: kopieer naar GARMIN/NewFiles op je horloge via USB.")
            if "Ride" in typ:
                c3.download_button("Zwift (.zwo)", C.download_workout(e["id"], ".zwo"), f"{it['name']}.zwo", width="stretch",
                                   key=f"zwo{e['id']}", help="Handmatig: zet in Documenten/Zwift/Workouts/<id>.")
        except Exception:  # noqa: BLE001
            c2.caption("Download niet beschikbaar.")
        if e.get("push_errors"):
            st.warning(f"Laatste verzendfout: {e['push_errors']}")
        if typ == "WeightTraining" or typ == "Workout":
            st.caption("Garmin neemt vooral loop- en fietsworkouts met stappen over; of kracht en mobiliteit op je horloge verschijnen hangt van Garmin af. De oefeningen staan hierboven.")

    # ---------------- acties
    if it.get("id"):
        st.divider()
        c1, c2, c3 = st.columns([2, 1, 1])
        nd = c1.date_input("Verplaatsen naar", it["day"], format="DD-MM-YYYY", key=f"dmv{it['id']}")
        if c2.button("Verplaatsen", disabled=nd == it["day"], width="stretch", key=f"dmvb{it['id']}"):
            C.api("PUT", f"/events/{it['id']}", json={"start_date_local": f"{nd}T00:00:00"})
            on_change()
            st.rerun()
        if c3.button("Verwijderen", width="stretch", key=f"ddel{it['id']}"):
            C.api("DELETE", f"/events/{it['id']}")
            on_change()
            st.rerun()
