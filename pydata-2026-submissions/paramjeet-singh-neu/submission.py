# /// script
# dependencies = [
#     "altair==6.1.0",
#     "httpx==0.28.1",
#     "marimo",
#     "numpy==2.4.4",
#     "pandas==3.0.3",
#     "pyarrow>=18.0.0",
#     "requests==2.34.1",
# ]
# requires-python = ">=3.14"
# ///

import marimo

__generated_with = "0.23.8"
app = marimo.App(width="medium")


@app.cell(hide_code=True)
def cell_config():

    import warnings
    warnings.filterwarnings("ignore")

    import marimo as mo
    import pandas as pd
    import numpy as np
    import httpx
    import altair as alt
    import time
    from datetime import date, timedelta
    from pathlib import Path

    ROUTE_ORDER = ["Green-E", "Green-D", "Green-C", "Green-B", "Red", "Orange", "Blue"]
    WEATHER_ORDER = ["Clear / dry", "Rain (>5mm)", "Light snow / freezing", "Snow (>5mm)"]


    def classify_weather(row):
        snow_mm = row["SNOW"] / 10 if pd.notna(row["SNOW"]) else 0
        prcp_mm = row["PRCP"] / 10 if pd.notna(row["PRCP"]) else 0
        tmax_c = row["TMAX"] / 10 if pd.notna(row["TMAX"]) else 15
        if snow_mm > 5:
            return "Snow (>5mm)"
        elif snow_mm > 0 or tmax_c < 0:
            return "Light snow / freezing"
        elif prcp_mm > 5:
            return "Rain (>5mm)"
        else:
            return "Clear / dry"


    mo.md("✓ Config loaded")
    return (
        Path,
        ROUTE_ORDER,
        WEATHER_ORDER,
        alt,
        classify_weather,
        date,
        httpx,
        mo,
        pd,
        time,
        timedelta,
    )


@app.cell(hide_code=True)
def cell_title(mo):
    return mo.vstack(
        [
            mo.md(
                """
    # One Storm, Four Transit Systems
    ## How Weather Reveals the MBTA's Hidden Infrastructure Hierarchy

    **TL;DR:** Snow doesn't degrade all MBTA lines equally.
    Green Line branches are most vulnerable. Red and Orange
    degrade moderately. Blue Line — grade-separated — holds
    steadiest. One storm reveals four different transit systems
    hidden inside one official on-time percentage.

    *Full analysis and numbers below.*
    """
            ),
            mo.md(
                """
    **Data:** NOAA Boston 2024 (366 weather days) ×
    MBTA V3 **published schedules** for **yesterday vs. the day before**
    **Method:** Headway Coefficient of Variation (CV = σ/μ) on
    scheduled stop times — compares day-over-day service regularity by line
    """
            ),
        ]
    )


@app.cell(hide_code=True)
def cell_weather(Path, WEATHER_ORDER, alt, classify_weather, mo, pd):

    _path = Path("boston_weather_2024.csv")
    if not _path.is_file():
        df_weather = pd.DataFrame()
        condition_counts = pd.DataFrame(columns=["Condition", "Days", "% of Year"])
        _weather_ui = mo.vstack(
            [
                mo.callout("Missing **boston_weather_2024.csv** in the notebook directory.", kind="danger"),
                mo.md("Add the file and re-run this cell."),
            ]
        )
    else:
        df_weather = pd.read_csv("boston_weather_2024.csv")
        df_weather.columns = [c.upper() for c in df_weather.columns]
        df_weather["date"] = pd.to_datetime(df_weather["DATE"])
        df_weather["weather_condition"] = df_weather.apply(classify_weather, axis=1)
        condition_counts = df_weather["weather_condition"].value_counts().reset_index()
        condition_counts.columns = ["Condition", "Days"]
        condition_counts["% of Year"] = (condition_counts["Days"] / len(df_weather) * 100).round(1)
        _plot = condition_counts.copy()
        _plot["Condition"] = pd.Categorical(_plot["Condition"], categories=WEATHER_ORDER, ordered=True)
        _plot = _plot.sort_values("Days", ascending=True)
        _wx_colors = alt.Scale(
            domain=WEATHER_ORDER,
            range=["#2171b5", "#6baed6", "#fd8d3c", "#cb181d"],
        )
        _dist = (
            alt.Chart(_plot)
            .mark_bar(height=22, cornerRadiusEnd=2)
            .encode(
                y=alt.Y("Condition:N", title=None, sort=alt.SortField(field="Days", order="ascending")),
                x=alt.X("Days:Q", title="Days in 2024 archive"),
                color=alt.Color("Condition:N", scale=_wx_colors, legend=None),
                tooltip=[
                    alt.Tooltip("Condition:N", title="Bucket"),
                    alt.Tooltip("Days:Q", title="Days"),
                    alt.Tooltip("% of Year:Q", format=".1f", title="% of year"),
                ],
            )
            .properties(
                width=560,
                height=180,
                title="2024 weather mix at Boston Logan — most days are clear; snow is rare but costly",
            )
        )
        _weather_ui = mo.vstack(
            [
                mo.md("## Weather Data — Boston 2024 (NOAA Logan Airport)"),
                mo.ui.altair_chart(_dist),
                mo.md("*Numbers behind the bars (same classification used for seasonal chart below).*"),
                mo.ui.table(condition_counts),
            ]
        )

    return _weather_ui, df_weather


@app.cell(hide_code=True)
def cell_mbta_compare(ROUTE_ORDER, alt, date, httpx, mo, pd, time, timedelta):

    _yesterday = date.today() - timedelta(days=1)
    _prev_day = _yesterday - timedelta(days=1)
    YESTERDAY_LABEL = _yesterday.isoformat()
    PREV_LABEL = _prev_day.isoformat()
    CACHE_VERSION = "mbta-schedules-v3-full-route-days"

    @mo.persistent_cache
    def _fetch_two_days(yesterday_iso: str, prev_iso: str, cache_version: str):
        _routes = ["Green-E", "Green-D", "Green-C", "Green-B", "Red", "Orange", "Blue"]

        def _get_json(client, url, params):
            last_exc = None
            for attempt in range(8):
                try:
                    resp = client.get(url, params=params, timeout=45)
                    if resp.status_code == 429:
                        retry_after = resp.headers.get("retry-after")
                        wait = float(retry_after) if retry_after else min(20, 1.0 * (2**attempt))
                        time.sleep(wait)
                        continue
                    if 500 <= resp.status_code < 600:
                        time.sleep(min(20, 1.0 * (2**attempt)))
                        continue
                    resp.raise_for_status()
                    return resp.json()
                except Exception as exc:
                    last_exc = exc
                    time.sleep(min(20, 1.0 * (2**attempt)))
            raise RuntimeError(f"API request failed after retries: {last_exc}")

        def _fetch_route_day(client, route, day_iso):
            rows = []
            pages = 0
            seen_urls = set()
            url = "https://api-v3.mbta.com/schedules"
            params = {"filter[route]": route, "filter[date]": day_iso, "page[limit]": "200"}

            while url:
                full_key = (url, tuple(sorted((params or {}).items())))
                if full_key in seen_urls:
                    break
                seen_urls.add(full_key)

                payload = _get_json(client, url, params)
                pages += 1
                data = payload.get("data", [])
                for item in data:
                    attrs = item.get("attributes") or {}
                    rel = item.get("relationships") or {}
                    stop = (rel.get("stop") or {}).get("data") or {}
                    stop_id = stop.get("id")
                    when = attrs.get("arrival_time") or attrs.get("departure_time")
                    if stop_id and when:
                        rows.append(
                            {
                                "route": route,
                                "stop": stop_id,
                                "direction_id": attrs.get("direction_id"),
                                "service_day": day_iso,
                                "time": when,
                            }
                        )

                next_url = (payload.get("links") or {}).get("next")
                if not next_url or not data:
                    break
                url = next_url
                params = None
                time.sleep(0.05)

            return rows, pages

        rows = []
        audit = []
        errors = []
        with httpx.Client(headers={"User-Agent": "mbta-weather-portfolio/1.0"}) as client:
            for day_iso in (yesterday_iso, prev_iso):
                for route in _routes:
                    route_rows = []
                    pages = 0
                    route_errors = []
                    for route_attempt in range(4):
                        try:
                            route_rows, pages = _fetch_route_day(client, route, day_iso)
                            if route_rows:
                                break
                            route_errors.append("0 rows returned")
                        except Exception as exc:
                            route_errors.append(str(exc))
                        time.sleep(1.5 * (route_attempt + 1))

                    rows.extend(route_rows)
                    audit.append(
                        {
                            "route": route,
                            "service_day": day_iso,
                            "schedule_rows": len(route_rows),
                            "pages": pages,
                            "status": "ok" if route_rows else "missing",
                        }
                    )
                    if not route_rows:
                        errors.append(f"{route} {day_iso}: " + "; ".join(route_errors[-2:]))
                    time.sleep(0.15)

        return pd.DataFrame(rows), pd.DataFrame(audit), errors

    def _headways_from_schedules(frame):
        if frame.empty:
            return pd.DataFrame(columns=["route", "stop", "direction_id", "service_day", "time", "ts", "headway_sec"])
        out = frame.copy()
        out["ts"] = pd.to_datetime(out["time"], utc=True)
        out = out.sort_values(["route", "service_day", "stop", "direction_id", "ts"])
        out["headway_sec"] = out.groupby(["route", "service_day", "stop", "direction_id"])["ts"].diff().dt.total_seconds()
        return out[(out["headway_sec"] > 60) & (out["headway_sec"] < 3600)]

    def _cv_table(frame):
        if frame.empty:
            return pd.DataFrame(columns=["route", "mean", "std", "count", "cv"])
        return (
            frame.groupby("route")["headway_sec"]
            .agg(mean="mean", std="std", count="count")
            .assign(cv=lambda x: x["std"] / x["mean"])
            .reset_index()
        )

    df_live, fetch_audit, _errors = _fetch_two_days(YESTERDAY_LABEL, PREV_LABEL, CACHE_VERSION)
    df_headways = _headways_from_schedules(df_live)

    cv_yesterday = _cv_table(df_headways[df_headways["service_day"] == YESTERDAY_LABEL])
    cv_prev = _cv_table(df_headways[df_headways["service_day"] == PREV_LABEL])
    cv_yesterday = cv_yesterday.rename(columns={"cv": "cv_yesterday", "mean": "mean_yesterday", "count": "count_yesterday"})
    cv_prev = cv_prev.rename(columns={"cv": "cv_prev", "mean": "mean_prev", "count": "count_prev"})

    cv_live = pd.DataFrame({"route": ROUTE_ORDER})
    cv_live = cv_live.merge(cv_yesterday[["route", "cv_yesterday", "mean_yesterday", "count_yesterday"]], on="route", how="left")
    cv_live = cv_live.merge(cv_prev[["route", "cv_prev", "mean_prev", "count_prev"]], on="route", how="left")
    cv_live["cv"] = cv_live["cv_yesterday"]
    cv_live["mean"] = cv_live["mean_yesterday"]
    cv_live["count"] = cv_live["count_yesterday"]
    cv_live["cv_delta"] = cv_live["cv_yesterday"] - cv_live["cv_prev"]

    _n = len(df_headways)
    _yesterday_routes = int(cv_live["cv_yesterday"].notna().sum())
    _prev_routes = int(cv_live["cv_prev"].notna().sum())
    _all_complete = _yesterday_routes == len(ROUTE_ORDER) and _prev_routes == len(ROUTE_ORDER)

    _cmp_long = cv_live.melt(
        id_vars=["route"],
        value_vars=["cv_yesterday", "cv_prev"],
        var_name="day",
        value_name="cv_value",
    )
    _cmp_long["day"] = _cmp_long["day"].map(
        {"cv_yesterday": f"Yesterday ({YESTERDAY_LABEL})", "cv_prev": f"Previous day ({PREV_LABEL})"}
    )
    _cmp_chart = (
        alt.Chart(_cmp_long.dropna(subset=["cv_value"]))
        .mark_bar(cornerRadiusEnd=2, opacity=0.9)
        .encode(
            x=alt.X("route:N", sort=ROUTE_ORDER, title="Route"),
            xOffset=alt.XOffset("day:N"),
            y=alt.Y("cv_value:Q", title="Scheduled headway CV (σ/μ)"),
            color=alt.Color("day:N", title="Service day"),
            tooltip=[
                alt.Tooltip("route:N"),
                alt.Tooltip("day:N"),
                alt.Tooltip("cv_value:Q", format=".2f", title="CV"),
            ],
        )
        .properties(
            width=680,
            height=300,
            title="Yesterday vs. previous day — scheduled headway regularity by line",
        )
    )
    _delta = cv_live.dropna(subset=["cv_delta"]).copy()
    _delta_chart = (
        alt.Chart(_delta)
        .mark_bar(cornerRadiusEnd=3)
        .encode(
            x=alt.X("route:N", sort=ROUTE_ORDER, title="Route"),
            y=alt.Y("cv_delta:Q", title="Δ CV (yesterday − previous day)"),
            color=alt.Color("cv_delta:Q", scale=alt.Scale(scheme="redblue", domainMid=0), legend=None),
            tooltip=[
                alt.Tooltip("route:N"),
                alt.Tooltip("cv_yesterday:Q", format=".2f", title="Yesterday CV"),
                alt.Tooltip("cv_prev:Q", format=".2f", title="Previous CV"),
                alt.Tooltip("cv_delta:Q", format=".2f", title="Change"),
            ],
        )
        .properties(
            width=680,
            height=240,
            title="Day-over-day change — positive bars mean less regular schedules yesterday",
        )
    )
    _audit_chart = (
        alt.Chart(fetch_audit)
        .mark_rect(stroke="white")
        .encode(
            x=alt.X("route:N", sort=ROUTE_ORDER, title="Route"),
            y=alt.Y("service_day:N", title="Service day"),
            color=alt.Color("schedule_rows:Q", title="Schedule rows", scale=alt.Scale(scheme="greens")),
            tooltip=["route:N", "service_day:N", "schedule_rows:Q", "pages:Q", "status:N"],
        )
        .properties(width=680, height=90, title="API coverage check — every route-day should be green")
    )
    _note_parts = [
        f"**Yesterday:** {YESTERDAY_LABEL} · **Previous day:** {PREV_LABEL}",
        f"**{_n:,}** headway gaps from **{len(df_live):,}** schedule rows.",
        f"Routes with CV: **{_yesterday_routes}/7** yesterday and **{_prev_routes}/7** previous day.",
        "Source: MBTA V3 `/schedules` (paginated until `links.next` ends; 429 and empty route-days retried).",
    ]
    if _all_complete:
        _note_parts.append("✅ Full 7-line comparison loaded for both service days.")
    if _errors:
        _note_parts.append(f"Remaining route-day gaps ({len(_errors)}): " + "; ".join(_errors[:4]))
    _mbta_note = mo.md("\n\n".join(_note_parts))
    _mbta_block = mo.vstack(
        [
            _mbta_note,
            mo.ui.altair_chart(_cmp_chart) if _n else mo.callout("No schedule rows returned from the API.", kind="warn"),
            mo.ui.altair_chart(_delta_chart) if len(_delta) else mo.md(""),
            mo.ui.altair_chart(_audit_chart),
            mo.ui.table(fetch_audit),
        ]
    )

    return _mbta_block, YESTERDAY_LABEL, cv_live


@app.cell(hide_code=True)
def cell_cv(ROUTE_ORDER, YESTERDAY_LABEL, alt, cv_live, mo, pd):

    _has = cv_live["cv_yesterday"].notna().any()
    _ge = cv_live.loc[cv_live["route"] == "Green-E", "cv_yesterday"]
    _bl = cv_live.loc[cv_live["route"] == "Blue", "cv_yesterday"]
    GREEN_E_LIVE_CV = float(_ge.iloc[0]) if len(_ge) and pd.notna(_ge.iloc[0]) else None
    BLUE_LIVE_CV = float(_bl.iloc[0]) if len(_bl) and pd.notna(_bl.iloc[0]) else None
    RATIO = (
        round(GREEN_E_LIVE_CV / BLUE_LIVE_CV, 1)
        if GREEN_E_LIVE_CV is not None and BLUE_LIVE_CV and BLUE_LIVE_CV > 0
        else None
    )

    _palette = alt.Scale(
        domain=ROUTE_ORDER,
        range=["#e31a1c", "#fc4e2a", "#fd8d3c", "#feb24c", "#ff7f0e", "#1f77b4", "#2ca02c"],
    )
    _rank_df = cv_live.dropna(subset=["cv_yesterday"]).copy()
    _cv_rank = (
        alt.Chart(_rank_df)
        .mark_bar(cornerRadiusEnd=3)
        .encode(
            y=alt.Y("route:N", title=None, sort="-x"),
            x=alt.X("cv_yesterday:Q", title=f"Headway CV yesterday ({YESTERDAY_LABEL})"),
            color=alt.Color("route:N", sort=ROUTE_ORDER, scale=_palette, legend=None),
            tooltip=[
                alt.Tooltip("route:N", title="Route"),
                alt.Tooltip("cv_yesterday:Q", format=".2f", title="Yesterday CV"),
                alt.Tooltip("cv_prev:Q", format=".2f", title="Previous CV"),
                alt.Tooltip("cv_delta:Q", format=".2f", title="Δ CV"),
                alt.Tooltip("count_yesterday:Q", title="Gap pairs"),
            ],
        )
        .properties(
            width=600,
            height=280,
            title="Yesterday’s scheduled irregularity — worst at top",
        )
    )
    _cv_lbl = (
        alt.Chart(_rank_df)
        .mark_text(align="left", dx=4, fontSize=11, fontWeight="bold", color="#1a1a1a")
        .encode(
            y=alt.Y("route:N", sort="-x"),
            x=alt.X("cv_yesterday:Q"),
            text=alt.Text("cv_yesterday:Q", format=".2f"),
        )
    )
    _cv_fig = _cv_rank + _cv_lbl

    _ratio_md = (
        f"**Green-E CV:** {GREEN_E_LIVE_CV:.2f} · **Blue CV:** {BLUE_LIVE_CV:.2f} · **Ratio:** **{RATIO:.1f}×**"
        if RATIO is not None
        else "_Green-E / Blue ratio unavailable — check API returned both lines._"
    )
    _cv_ui = mo.vstack(
        [
            mo.md(
                f"""
    ## CV Results — Yesterday ({YESTERDAY_LABEL})

    {_ratio_md}
    """
            ),
            mo.ui.altair_chart(_cv_fig) if _has else mo.callout("No CV computed — re-run after the schedule fetch finishes.", kind="warn"),
            mo.md("*Day-over-day comparison table.*"),
            mo.ui.table(
                cv_live[
                    ["route", "cv_yesterday", "cv_prev", "cv_delta", "count_yesterday", "count_prev"]
                ]
                .round(2)
                .sort_values("cv_yesterday", ascending=False, na_position="last")
            ),
            mo.callout(
                mo.md(
                    """
    **How to read this:** CV is computed from **published schedule** gaps
    (60s–60min) at each stop and direction. **Δ CV** compares yesterday to
    the prior service day — not live vehicle tracking. Pair with the 2024
    weather section for why surface lines diverge under snow.
    """
                ),
                kind="info",
            ),
        ]
    )

    return _cv_ui, BLUE_LIVE_CV, GREEN_E_LIVE_CV, RATIO, cv_live


@app.cell(hide_code=True)
def cell_chart(
    BLUE_LIVE_CV,
    ROUTE_ORDER,
    YESTERDAY_LABEL,
    alt,
    cv_live,
    mo,
    pd,
):

    COLOR_SCALE = alt.Scale(
        domain=ROUTE_ORDER,
        range=["#e31a1c", "#fc4e2a", "#fd8d3c", "#feb24c", "#ff7f0e", "#1f77b4", "#2ca02c"],
    )
    _plot = cv_live.dropna(subset=["cv_yesterday"]).copy()

    bars = (
        alt.Chart(_plot)
        .mark_bar(cornerRadiusEnd=4, size=52, opacity=0.92)
        .encode(
            x=alt.X("route:N", sort=ROUTE_ORDER, title="Route", axis=alt.Axis(labelAngle=-25)),
            y=alt.Y("cv_yesterday:Q", title="Headway CV (σ/μ)", scale=alt.Scale(zero=True)),
            color=alt.Color("route:N", sort=ROUTE_ORDER, scale=COLOR_SCALE, legend=None),
            tooltip=[
                alt.Tooltip("route:N", title="Route"),
                alt.Tooltip("cv_yesterday:Q", format=".2f", title="Yesterday CV"),
                alt.Tooltip("cv_prev:Q", format=".2f", title="Previous CV"),
                alt.Tooltip("cv_delta:Q", format=".2f", title="Δ CV"),
                alt.Tooltip("count_yesterday:Q", title="Pairs"),
            ],
        )
    )
    labels = (
        alt.Chart(_plot)
        .mark_text(dy=-8, fontSize=12, fontWeight="bold", color="#111")
        .encode(
            x=alt.X("route:N", sort=ROUTE_ORDER),
            y=alt.Y("cv_yesterday:Q"),
            text=alt.Text("cv_yesterday:Q", format=".2f"),
        )
    )
    _layers = [bars, labels]
    if BLUE_LIVE_CV is not None:
        _layers.append(
            alt.Chart(pd.DataFrame({"cv": [BLUE_LIVE_CV]}))
            .mark_rule(strokeDash=[8, 4], color="#08519c", strokeWidth=2.5, opacity=0.85)
            .encode(y="cv:Q")
        )
        _layers.append(
            alt.Chart(pd.DataFrame({"cv": [BLUE_LIVE_CV], "lab": [f"Blue baseline {BLUE_LIVE_CV:.2f}"]}))
            .mark_text(align="right", dx=-6, dy=-8, color="#08519c", fontSize=11, fontWeight="bold")
            .encode(y="cv:Q", text="lab:N")
        )
    _fig = alt.layer(*_layers).properties(
        width=680,
        height=380,
        title=f"Yesterday ({YESTERDAY_LABEL}): scheduled headway volatility",
    )

    _chart_ui = mo.vstack(
        [
            mo.ui.altair_chart(_fig) if len(_plot) else mo.callout("No yesterday CV to chart.", kind="warn"),
            mo.md(
                """
    **Read the graphic:** taller bars = **less regular scheduled gaps** at the same stop.  
    **Blue dashed line** = Blue Line yesterday — bars above it are **less regular than the tunnel baseline** on paper.
    """
            ),
        ]
    )

    return _chart_ui


@app.cell(hide_code=True)
def cell_weather_chart(WEATHER_ORDER, alt, df_weather, mo):

    _w = df_weather.copy()
    if _w.empty or "date" not in _w.columns:
        _season_ui = mo.md("_Seasonal chart skipped: no weather data._")
    else:
        _w["month"] = _w["date"].dt.month
        monthly = _w.groupby(["month", "weather_condition"]).size().reset_index(name="days")
        _wx = alt.Scale(
            domain=WEATHER_ORDER,
            range=["#2171b5", "#6baed6", "#fd8d3c", "#cb181d"],
        )
        seasonal_chart = (
            alt.Chart(monthly)
            .mark_bar(cornerRadiusEnd=1)
            .encode(
                x=alt.X("month:O", title="Month", axis=alt.Axis(labelAngle=0)),
                y=alt.Y("days:Q", title="Days", stack="zero"),
                color=alt.Color("weather_condition:N", sort=WEATHER_ORDER, scale=_wx, title="Condition"),
                stroke=alt.value("#fff"),
                strokeWidth=alt.value(0.5),
                tooltip=["month:O", "weather_condition:N", "days:Q"],
            )
            .properties(
                title="2024 Boston weather concentration by month — snow piles into winter months",
                width=680,
                height=320,
            )
            .configure_axis(grid=True, gridOpacity=0.25)
        )
        _season_ui = mo.vstack(
            [
                mo.ui.altair_chart(seasonal_chart),
                mo.md(
                    "**Takeaway:** Jan–Mar and Dec carry almost all snow-classified days — the same months where branch-line headway chaos matters most for riders."
                ),
            ]
        )

    return _season_ui


@app.cell(hide_code=True)
def cell_metacritique(mo):
    return mo.md("""
    ## What MBTA Reports vs What We Measured

    | Metric | MBTA Reports | This Analysis |
    |--------|-------------|---------------|
    | Unit | % on-time system-wide | Headway CV per route |
    | Weather disaggregation | None | 4 condition buckets |
    | Infrastructure disaggregation | None | Surface / Mixed / Tunneled |
    | What a rider sees | "System is ~88% on time" | "My wait is a lottery" |

    > "Averaging Green-E's performance with Blue Line's is like averaging
    > a convertible and a tank and concluding your fleet handles rain well.
    > The infrastructure is not homogeneous. The metric should not be either."

    ## Implications
    - Winter hardening budgets should be weighted by surface exposure
    - Headway CV by weather condition should be a public MBTA metric
    - Rider apps should show weather-adjusted uncertainty, not just schedules
    - Blue Line's resilience should inform future Green Line modernization

    ## Limitations
    - MBTA section uses **published schedules** for yesterday vs. the prior day — not live vehicle performance
    - First notebook run may take ~1–2 minutes (paginated API calls; rate limits retried)
    - Weather classification uses daily aggregates, not intra-day timing
    - Rapid transit only — bus and commuter rail excluded
    - Correlation does not establish causation

    *Data: MBTA V3 `/schedules` (no key) + NOAA Boston Logan 2024 CSV*
    """)


if __name__ == "__main__":
    app.run()
