"""Plotly visualizations styled in One Acre Fund brand palette."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from src.dictionaries import (
    OAF_ACCENT_AMBER,
    OAF_ACCENT_TEAL,
    OAF_CHART_PALETTE,
    OAF_DARK_GREEN,
    OAF_MID_GREEN,
    OAF_PRI_GREEN,
)


def _apply_theme(fig: go.Figure, title: str, height: int = 360) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, font=dict(size=14, color=OAF_DARK_GREEN)),
        height=height,
        margin=dict(l=16, r=16, t=48, b=24),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(family="sans-serif", size=12, color="#212121"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor="#EAEAEA")
    return fig


def chart_woreda_progress(t2_woreda_prog: pd.DataFrame) -> go.Figure | None:
    df = t2_woreda_prog[t2_woreda_prog["Woreda"] != "Overall Total"].copy()
    if len(df) == 0:
        return None
    df = df.sort_values("Actual Interviews (N)", ascending=True)
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            y=df["Woreda"],
            x=df["Eligible (N)"],
            name="Eligible",
            orientation="h",
            marker_color=OAF_PRI_GREEN,
        )
    )
    fig.add_trace(
        go.Bar(
            y=df["Woreda"],
            x=df["Ineligible / Refused (N)"],
            name="Ineligible / Refused",
            orientation="h",
            marker_color="#B0BEC5",
        )
    )
    fig.update_layout(barmode="stack")
    return _apply_theme(fig, "Actual Interviews by Woreda (Training Excluded)", height=max(320, 26 * len(df) + 90))


def chart_daily_trend(df_actual: pd.DataFrame) -> go.Figure | None:
    dated = df_actual[df_actual["survey_date"].notna()].copy()
    if len(dated) == 0:
        return None
    daily = (
        dated.assign(Date=dated["survey_date"].dt.strftime("%Y-%m-%d"))
        .groupby("Date", as_index=False)
        .agg(Actual=("resp_id_clean", "count"), Eligible=("is_eligible", "sum"))
        .sort_values("Date")
    )
    fig = go.Figure()
    fig.add_trace(
        go.Bar(x=daily["Date"], y=daily["Actual"], name="Actual Interviews", marker_color=OAF_MID_GREEN)
    )
    fig.add_trace(
        go.Scatter(
            x=daily["Date"],
            y=daily["Eligible"],
            name="Eligible",
            mode="lines+markers",
            line=dict(color=OAF_DARK_GREEN, width=2.5),
        )
    )
    return _apply_theme(fig, "Daily Field Interview Volume")


def chart_horizontal_share(
    df: pd.DataFrame, label_col: str, value_col: str, title: str, top_n: int = 12, color: str = OAF_PRI_GREEN
) -> go.Figure | None:
    if len(df) == 0 or value_col not in df.columns or label_col not in df.columns:
        return None
    sub = df.head(top_n).copy()
    sub = sub[sub[value_col].fillna(0) > 0]
    if len(sub) == 0:
        return None
    sub = sub.sort_values(value_col, ascending=True)
    fig = px.bar(
        sub,
        x=value_col,
        y=label_col,
        orientation="h",
        color_discrete_sequence=[color],
        text=value_col,
    )
    fig.update_traces(textposition="outside")
    fig.update_yaxes(title="")
    fig.update_xaxes(title=value_col)
    return _apply_theme(fig, title, height=max(320, 28 * len(sub) + 90))


def chart_demographics_age_edu(t3_age: pd.DataFrame, t4_edu: pd.DataFrame) -> tuple[go.Figure | None, go.Figure | None]:
    fig_age = None
    if len(t3_age) > 0 and t3_age["Households (N)"].sum() > 0:
        fig_age = px.bar(
            t3_age,
            x="Age Bracket",
            y="Households (N)",
            text="Households (N)",
            color_discrete_sequence=[OAF_PRI_GREEN],
        )
        fig_age.update_traces(textposition="outside")
        fig_age = _apply_theme(fig_age, "Respondent Age Distribution")

    fig_edu = None
    if len(t4_edu) > 0 and t4_edu["Households (N)"].sum() > 0:
        sub = t4_edu.sort_values("Households (N)", ascending=True)
        fig_edu = px.bar(
            sub,
            x="Households (N)",
            y="Education Level",
            orientation="h",
            text="Households (N)",
            color_discrete_sequence=[OAF_ACCENT_TEAL],
        )
        fig_edu.update_traces(textposition="outside")
        fig_edu.update_yaxes(title="")
        fig_edu = _apply_theme(fig_edu, "Educational Attainment")

    return fig_age, fig_edu


def chart_species_inventory(t2_cur_species: pd.DataFrame) -> go.Figure | None:
    df = t2_cur_species[t2_cur_species["Tree Species"] != "ALL 16 SPECIES COMBINED"].copy()
    df = df[df["Owning HHs (N)"] > 0]
    if len(df) == 0:
        return None
    df = df.sort_values("Owning HHs (N)", ascending=True)
    fig = px.bar(
        df,
        x="Owning HHs (N)",
        y="Tree Species",
        orientation="h",
        text="Owning HHs (N)",
        color="Total Trees (Sum)",
        color_continuous_scale=["#A5D6A7", "#1B5E20"],
    )
    fig.update_traces(textposition="outside")
    fig.update_yaxes(title="")
    return _apply_theme(fig, "Existing Tree Species Ownership (16 Species)", height=max(340, 26 * len(df) + 90))


def chart_preference_borda(t1_lb: pd.DataFrame) -> go.Figure | None:
    df = t1_lb[t1_lb["Ranked (N)"].fillna(0) > 0].copy()
    if len(df) == 0:
        return None
    df = df.sort_values("Borda Score", ascending=True)
    fig = px.bar(
        df,
        x="Borda Score",
        y="Tree Species",
        orientation="h",
        text="Borda Score",
        color="Mean Rank (1=Best)",
        color_continuous_scale=["#1B5E20", "#C8E6C9"],
    )
    fig.update_traces(textposition="outside")
    fig.update_yaxes(title="")
    return _apply_theme(fig, "Species Preference Leaderboard (Borda Score)", height=max(340, 26 * len(df) + 90))


def chart_wtp_donut(t4a_wtp: pd.DataFrame) -> go.Figure | None:
    df = t4a_wtp[t4a_wtp["Households (N)"] > 0].copy()
    if len(df) == 0:
        return None
    fig = px.pie(
        df,
        names="WTP Response",
        values="Households (N)",
        hole=0.48,
        color_discrete_sequence=[OAF_DARK_GREEN, OAF_ACCENT_AMBER, "#90A4AE"],
    )
    fig.update_traces(textposition="inside", textinfo="percent+value")
    return _apply_theme(fig, "Willingness to Pay (WTP) Breakdown")


def chart_demand_price_sensitivity(t2_demand: pd.DataFrame) -> go.Figure | None:
    df = t2_demand[t2_demand["Tree Species"] != "ALL SPECIES COMBINED"].copy()
    df = df[df["Mean Qty per Buyer"].fillna(0) > 0]
    if len(df) == 0:
        return None
    df = df.sort_values("Mean Qty per Buyer", ascending=True)
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            y=df["Tree Species"],
            x=df["Mean Qty per Buyer"],
            name="Mean Qty at Base Price",
            orientation="h",
            marker_color=OAF_PRI_GREEN,
        )
    )
    fig.add_trace(
        go.Bar(
            y=df["Tree Species"],
            x=df["Mean Qty at +20%"],
            name="Mean Qty at +20% Price",
            orientation="h",
            marker_color=OAF_ACCENT_AMBER,
        )
    )
    fig.update_layout(barmode="group")
    return _apply_theme(
        fig,
        "Mean Year-1 Demand per Buyer: Base Price vs. +20% Price",
        height=max(340, 28 * len(df) + 100),
    )


def chart_demand_curve(t2_demand: pd.DataFrame, scope: str = "Fruit & Agroforestry (Zoomed)") -> go.Figure | None:
    """Plot empirical demand curve (Price ETB vs. Mean Quantity per Buyer) across Base and +20% scenarios."""
    df = t2_demand[t2_demand["Tree Species"] != "ALL SPECIES COMBINED"].copy()
    df = df[df["Mean Qty per Buyer"].fillna(0) > 0]
    if len(df) == 0:
        return None

    if scope == "Fruit & Agroforestry (Zoomed)":
        sub = df[df["Tree Species"] != "Arabica Coffee"]
        if len(sub) > 0:
            df = sub
    elif scope not in ("All Active Species", "Fruit & Agroforestry (Zoomed)"):
        sub = df[df["Tree Species"] == scope]
        if len(sub) > 0:
            df = sub

    fig = go.Figure()
    for idx, (_, row) in enumerate(df.iterrows()):
        sp = str(row["Tree Species"])
        p0 = float(row["Base Price (ETB)"])
        p1 = float(row["+20% Price (ETB)"])
        q0 = float(row["Mean Qty per Buyer"])
        q1 = float(row["Mean Qty at +20%"]) if pd.notna(row["Mean Qty at +20%"]) else q0
        max_wtp = row["Mean Max WTP (ETB)"]
        color = OAF_CHART_PALETTE[idx % len(OAF_CHART_PALETTE)]

        fig.add_trace(
            go.Scatter(
                x=[q0, q1],
                y=[p0, p1],
                mode="lines+markers",
                name=sp,
                line=dict(color=color, width=2.8),
                marker=dict(size=10, color=color),
                hovertemplate=(
                    f"<b>{sp}</b><br>"
                    "Mean Qty: %{x:.1f} seedlings<br>"
                    "Price: %{y:.1f} ETB<extra></extra>"
                ),
            )
        )
        if pd.notna(max_wtp):
            fig.add_trace(
                go.Scatter(
                    x=[min(q0, q1)],
                    y=[float(max_wtp)],
                    mode="markers",
                    name=f"{sp} (Mean Max WTP)",
                    showlegend=False,
                    marker=dict(symbol="diamond", size=9, color=color, line=dict(width=1, color="#FFFFFF")),
                    hovertemplate=(
                        f"<b>{sp} — Mean Max WTP</b><br>"
                        "Mean Max WTP: %{y:.1f} ETB<br>"
                        "Ref Qty: %{x:.1f} seedlings<extra></extra>"
                    ),
                )
            )

    fig.update_xaxes(title="Mean Quantity per Buyer (Seedlings)")
    fig.update_yaxes(title="Price per Seedling (ETB)")
    return _apply_theme(
        fig,
        f"Demand Curve: Mean Quantity vs. Price (ETB) — {scope}",
        height=400,
    )


def chart_gps_map(df_actual: pd.DataFrame) -> go.Figure | None:
    geo = df_actual[df_actual["start_lat"].notna() & df_actual["start_lon"].notna()].copy()
    if len(geo) == 0:
        return None
    geo["Status"] = geo["is_eligible"].map({True: "Eligible", False: "Ineligible / Refused"})
    fig = px.scatter_map(
        geo,
        lat="start_lat",
        lon="start_lon",
        color="Status",
        hover_name="resp_id_clean",
        hover_data={
            "woreda_label": True,
            "kebele_label": True,
            "enumerator_clean": True,
            "start_lat": ":.4f",
            "start_lon": ":.4f",
        },
        color_discrete_map={"Eligible": OAF_PRI_GREEN, "Ineligible / Refused": "#E65100"},
        center=dict(lat=9.145, lon=40.4897),
        zoom=5.2,
        height=480,
    )
    fig.update_traces(marker=dict(size=16, opacity=0.9))
    fig.update_layout(
        map_style="open-street-map",
        margin=dict(l=0, r=0, t=40, b=0),
        title=dict(text="Interview GPS Locations — Ethiopia Overview", font=dict(size=14, color=OAF_DARK_GREEN)),
    )
    return fig
