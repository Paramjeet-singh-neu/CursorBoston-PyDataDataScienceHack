# MBTA × Weather

Marimo notebook comparing **2024 Boston weather** (NOAA Logan) with **MBTA schedule headway regularity** (CV = σ/μ) across rapid-transit lines.

## Run locally

```bash
uvx marimo edit --sandbox --no-token hackathon-notebook.py
```

Open the URL printed in the terminal (usually `http://localhost:2718`). The first MBTA fetch can take 1–2 minutes; later runs use marimo’s persistent cache.

## What’s inside

- `hackathon-notebook.py` — main portfolio notebook
- `boston_weather_2024.csv` — daily weather at Boston Logan (2024)
- `pydata-2026-submissions/paramjeet-singh-neu/` — hackathon submission copy

## Data sources

- NOAA Boston Logan daily weather (local CSV)
- [MBTA V3 API](https://api-v3.mbta.com/) `/schedules` (no API key)

## Note on marimo session errors

If you see **invalid server token (skew protection)** in the terminal, restart marimo and hard-refresh the browser (`Cmd+Shift+R`) so the client matches the new server.
