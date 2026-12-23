# Training dashboard

Persoonlijk dashboard op basis van intervals.icu: agenda, dagadvies, herstel, voortgang en een halve-marathonplan.

- `app.py` – Streamlit-app (lokaal: `./start.command`)
- `coach.py` – data, herstelscore, dag-/weekberichten, voorspelling
- `plan_bruggenloop.py` – trainingsplan genereren
- `.github/workflows/berichten.yml` – vangnet voor de berichten als de Mac uit staat

Geheimen (`INTERVALS_ATHLETE_ID`, `INTERVALS_API_KEY`, `DASHBOARD_PIN`) staan niet in de repo, maar in `.env` (lokaal),
Streamlit Secrets (cloud) en GitHub Secrets (Actions).
