import marimo._code_mode as cm

body = """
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
                '''
**Read the graphic:** taller bars = **less regular scheduled gaps** at the same stop.  
**Blue dashed line** = Blue Line yesterday — bars above it are **less regular than the tunnel baseline** on paper.
'''
            ),
        ]
    )

    return _chart_ui
"""

async with cm.get_context() as ctx:
    ctx.edit_cell("PKri", code=body)
    ctx.run_cell("PKri")
    print("PKri ok")
