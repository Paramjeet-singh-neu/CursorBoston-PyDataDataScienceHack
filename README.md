# MBTA × Weather

A portfolio marimo notebook exploring how Boston weather and MBTA rapid-transit schedules reveal different levels of service regularity across lines.

The project combines **NOAA Boston Logan 2024 daily weather** with the **MBTA V3 `/schedules` API** and measures scheduled headway regularity using **Coefficient of Variation**:

```text
CV = standard deviation of headways / mean headway
```

Higher CV means less regular gaps between trains.

## Results at a Glance

![API coverage for all 7 routes on both service days](docs/images/api-coverage.png)

*Full 7-line, 2-day schedule pull — every route-day loaded successfully (green heatmap).*

| Weather bucket (2024) | Days | Share |
| --- | ---: | ---: |
| Clear / dry | 344 | 94.0% |
| Light snow / freezing | 17 | 4.6% |
| Snow (>5mm) | 3 | 0.8% |
| Rain (>5mm) | 2 | 0.5% |

### Headway CV — yesterday vs. previous day (2026-05-23 vs. 2026-05-22)

| Route | CV yesterday | CV previous | Δ CV |
| --- | ---: | ---: | ---: |
| Red | 0.41 | 0.46 | −0.05 |
| Green-D | 0.27 | 0.30 | −0.03 |
| Green-C | 0.27 | 0.31 | −0.04 |
| Green-B | 0.26 | 0.28 | −0.02 |
| Green-E | 0.25 | 0.28 | −0.03 |
| Blue | 0.19 | 0.40 | −0.21 |
| Orange | 0.18 | 0.28 | −0.10 |

**Takeaway:** Red had the highest scheduled irregularity yesterday; Blue and Orange were most regular. Blue improved the most day-over-day (Δ CV −0.21).

![Day-over-day CV comparison table and ranking chart](docs/images/mbta-cv-results.png)

![Yesterday headway volatility by line with Blue baseline](docs/images/headway-volatility.png)

![What MBTA reports vs. what this analysis measures](docs/images/metacritique.png)

## Live Demo

```bash
uvx marimo edit --sandbox --no-token hackathon-notebook.py
```

Open `http://localhost:2718`. First MBTA fetch takes ~1–2 minutes; later runs use marimo's persistent cache.

## What the Notebook Shows

1. **2024 weather mix** — distribution and monthly stacked chart (snow concentrated in winter).
2. **MBTA schedule CV** — grouped bars (yesterday vs. previous day), delta chart, and API coverage audit.
3. **Metacritique** — why system-wide on-time % hides line-level and weather-driven differences.

## Project Files

| File | Purpose |
| --- | --- |
| `hackathon-notebook.py` | Main marimo notebook |
| `boston_weather_2024.csv` | NOAA Boston Logan daily weather |
| `docs/images/` | README screenshots |
| `pydata-2026-submissions/paramjeet-singh-neu/` | Hackathon submission copy |

## Data Sources

- NOAA Boston Logan daily weather, 2024 (local CSV)
- [MBTA V3 API](https://api-v3.mbta.com/) `/schedules` (no API key)

## Notes

This measures **published schedule regularity**, not live vehicle delays. Correlation with weather is contextual (2024 archive + recent schedule days), not causal proof.

If marimo shows **invalid server token / skew protection**, restart marimo and hard-refresh the browser (`Cmd+Shift+R`).
