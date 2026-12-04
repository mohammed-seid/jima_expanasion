"""One Acre Fund — Jimma Expansion Tree Seedling Demand Survey Dashboard."""

from __future__ import annotations

from datetime import datetime
import re

import numpy as np
import pandas as pd
import streamlit as st

from src.auth import (
    has_configured_app_users,
    init_auth_state,
    logout_user,
    verify_app_credentials,
    verify_kobo_token,
)
from src.charts import (
    chart_daily_trend,
    chart_demand_price_sensitivity,
    chart_demographics_age_edu,
    chart_gps_map,
    chart_horizontal_share,
    chart_preference_borda,
    chart_species_inventory,
    chart_woreda_progress,
    chart_wtp_donut,
)
from src.dictionaries import (
    DEFAULT_ANALYSIS_START_DATE,
    OAF_DARK_GREEN,
    OAF_LGT_GREEN,
    OAF_PRI_GREEN,
)
from src.exports import build_styled_excel_bytes
from src.kobo_client import fetch_kobo_submissions, load_uploaded_survey_file
from src.pipeline import ProcessedSurveyData, process_survey_data
from src.sections import SectionReport, TableSpec, build_all_sections

st.set_page_config(
    page_title="One Acre Fund — Jimma Expansion Survey",
    page_icon="🌱",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Inject One Acre Fund styling (compact banner, colorful visible tabs, metric cards)
st.markdown(
    f"""
    <style>
      .oaf-banner {{
        background: linear-gradient(135deg, {OAF_DARK_GREEN} 0%, {OAF_PRI_GREEN} 100%);
        color: #FFFFFF;
        padding: 0.95rem 1.35rem;
        border-radius: 10px;
        margin-bottom: 0.85rem;
        box-shadow: 0 2px 8px rgba(27, 94, 32, 0.18);
      }}
      .oaf-banner h1 {{
        margin: 0;
        font-size: 1.45rem;
        font-weight: 700;
        color: #FFFFFF;
        letter-spacing: 0.2px;
      }}
      .oaf-section-hdr {{
        background: linear-gradient(90deg, {OAF_LGT_GREEN} 0%, #F4FAF4 100%);
        border-left: 5px solid {OAF_PRI_GREEN};
        padding: 0.65rem 1rem;
        border-radius: 6px;
        margin-top: 0.35rem;
        margin-bottom: 0.9rem;
      }}
      .oaf-section-hdr h3 {{
        margin: 0;
        color: {OAF_DARK_GREEN};
        font-size: 1.1rem;
      }}
      .oaf-section-hdr small {{
        color: #2E7D32;
        font-weight: 500;
      }}
      /* Colorful, high-visibility section tabs */
      div[data-testid="stTabs"] div[data-baseweb="tab-list"] {{
        gap: 6px;
        flex-wrap: wrap;
        background-color: #F4F8F4;
        padding: 8px;
        border-radius: 10px;
        border: 1px solid #C8E6C9;
        margin-bottom: 0.75rem;
      }}
      div[data-testid="stTabs"] button[data-baseweb="tab"] {{
        background-color: #E8F5E9;
        color: #1B5E20;
        border: 1.5px solid #81C784;
        border-radius: 8px;
        padding: 0.45rem 0.85rem;
        font-weight: 600;
        font-size: 0.88rem;
        transition: all 0.15s ease;
        height: auto;
      }}
      div[data-testid="stTabs"] button[data-baseweb="tab"]:hover {{
        background-color: #C8E6C9;
        border-color: #2E7D32;
        color: #1B5E20;
      }}
      div[data-testid="stTabs"] button[data-baseweb="tab"][aria-selected="true"] {{
        background: linear-gradient(135deg, {OAF_DARK_GREEN} 0%, {OAF_PRI_GREEN} 100%);
        color: #FFFFFF;
        border-color: {OAF_DARK_GREEN};
        box-shadow: 0 2px 6px rgba(27, 94, 32, 0.28);
      }}
      div[data-testid="stTabs"] button[data-baseweb="tab"][aria-selected="true"] p {{
        color: #FFFFFF !important;
        font-weight: 700;
      }}
      div[data-testid="stTabs"] div[data-baseweb="tab-highlight"] {{
        display: none;
      }}
      /* Dynamic metric cards for KPI summaries */
      div[data-testid="stMetric"] {{
        background-color: #F7FBF7;
        border: 1px solid #D5E8D6;
        border-left: 4px solid {OAF_PRI_GREEN};
        border-radius: 8px;
        padding: 0.55rem 0.75rem;
      }}
      div[data-testid="stMetric"] label {{
        color: #2E7D32;
        font-weight: 600;
      }}
      .oaf-total-strip {{
        background-color: #E8F5E9;
        border: 1px solid #A5D6A7;
        border-left: 4px solid {OAF_DARK_GREEN};
        border-radius: 6px;
        padding: 0.5rem 0.85rem;
        margin-top: -0.35rem;
        margin-bottom: 0.9rem;
        font-size: 0.86rem;
        color: #1B5E20;
      }}
      .oaf-tbl-title {{
        font-weight: 700;
        color: {OAF_DARK_GREEN};
        font-size: 0.95rem;
        margin-top: 0.55rem;
        margin-bottom: 0.25rem;
        border-bottom: 2px solid #E8F5E9;
        padding-bottom: 0.2rem;
      }}
    </style>
    """,
    unsafe_allow_html=True,
)


def _is_pct_col(col_name: str) -> bool:
    return bool(re.search(r"(%|\bPct\b|\bRate\b|\bShare\b|Retention)", col_name))


def _is_int_col(col_name: str) -> bool:
    return bool(
        re.search(
            r"(\(N\)|\(Sum\)|Total Seedlings|Total Trees|Total Qty|Total Planned|Total 3-Yr|Capacity \(Sum\))",
            col_name,
        )
        or col_name
        in {
            "Interviews",
            "Eligible",
            "Ranked (N)",
            "Top-1 (N)",
            "Top-3 (N)",
            "Top-5 (N)",
            "Borda Score",
            "Overall Priority",
        }
    )


def _is_dec_col(col_name: str) -> bool:
    return bool(re.search(r"(Mean|Avg|Median|Min|Max|Price|ETB|Elasticity|Duration|Precision|Drift|\(ha\))", col_name))


def _format_scalar_for_strip(col_name: str, val) -> str:
    if val is None or pd.isna(val):
        return "—"
    if isinstance(val, (int, float, np.number)):
        if _is_pct_col(col_name):
            return f"{float(val) * 100:.1f}%"
        if _is_int_col(col_name):
            return f"{int(round(float(val))):,}"
        if _is_dec_col(col_name):
            return f"{float(val):,.2f}"
        return f"{val:,}" if isinstance(val, (int, np.integer)) else f"{val}"
    return str(val)


def _build_dynamic_table_config(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Scale 0-1 rates to 0-100 for interactive ProgressColumn bars and configure NumberColumns."""
    disp = df.copy()
    col_cfg: dict = {}

    for col in disp.columns:
        c = str(col)
        if not pd.api.types.is_numeric_dtype(disp[col]):
            continue
        if _is_pct_col(c):
            disp[col] = disp[col].astype(float) * 100.0
            col_cfg[col] = st.column_config.ProgressColumn(
                c,
                min_value=0.0,
                max_value=100.0,
                format="%.1f%%",
            )
        elif _is_int_col(c) or pd.api.types.is_integer_dtype(disp[col]):
            col_cfg[col] = st.column_config.NumberColumn(c, format="localized")
        elif _is_dec_col(c):
            col_cfg[col] = st.column_config.NumberColumn(c, format="%.2f")

    return disp, col_cfg


def _render_kpi_cards(df: pd.DataFrame) -> None:
    """Render 2-column KPI summary tables as responsive 4-column metric cards."""
    label_col, val_col = df.columns[0], df.columns[1]
    rows = df[[label_col, val_col]].to_dict("records")
    for start_idx in range(0, len(rows), 4):
        chunk = rows[start_idx : start_idx + 4]
        cols = st.columns(4)
        for col_widget, row in zip(cols, chunk):
            lbl = str(row[label_col])
            val = str(row[val_col])
            col_widget.metric(label=lbl, value=val)


def _render_table(spec: TableSpec, key_prefix: str = "tbl") -> None:
    st.markdown(f'<div class="oaf-tbl-title">{spec.title}</div>', unsafe_allow_html=True)
    if len(spec.data) == 0:
        st.info("No records available for this table under the current filter.")
        return

    # 2-column Indicator/Value tables -> dynamic KPI card grid
    if len(spec.data.columns) == 2 and str(spec.data.columns[1]) == "Value" and not spec.has_total:
        _render_kpi_cards(spec.data)
        return

    df_full = spec.data.copy()
    total_row_series = None
    if spec.has_total and len(df_full) > 1:
        total_row_series = df_full.iloc[-1]
        body_df = df_full.iloc[:-1].copy().reset_index(drop=True)
    else:
        body_df = df_full

    # Inline live search for larger analytical tables & audit rosters
    if len(body_df) >= 8:
        c_search, c_count = st.columns([3, 1])
        with c_search:
            query = st.text_input(
                "Filter table",
                key=f"search_{key_prefix}",
                placeholder="🔍 Search rows...",
                label_visibility="collapsed",
            )
        if query and query.strip():
            q = query.strip().lower()
            mask = body_df.astype(str).apply(lambda col: col.str.lower().str.contains(q, regex=False)).any(axis=1)
            body_df = body_df[mask].reset_index(drop=True)
        with c_count:
            st.caption(f"Showing **{len(body_df):,}** row(s)")

    if len(body_df) == 0:
        st.info("No matching rows for your search filter.")
    else:
        disp_df, col_cfg = _build_dynamic_table_config(body_df)
        row_height = min(460, max(165, 38 * len(disp_df) + 46))
        st.dataframe(
            disp_df,
            column_config=col_cfg,
            width="stretch",
            hide_index=True,
            height=row_height,
        )

    if total_row_series is not None:
        parts = []
        for col in df_full.columns:
            val_fmt = _format_scalar_for_strip(str(col), total_row_series[col])
            if val_fmt != "—":
                parts.append(f"<span><strong>{col}:</strong> {val_fmt}</span>")
        st.markdown(
            f'<div class="oaf-total-strip">{" &nbsp;|&nbsp; ".join(parts)}</div>',
            unsafe_allow_html=True,
        )


def _render_section_header(report: SectionReport) -> None:
    st.markdown(
        f"""
        <div class="oaf-section-hdr">
          <h3>{report.banner_title}</h3>
          <small>{report.banner_sub}</small>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_login_screen() -> None:
    """Render authentication gate before user can fetch Kobo data or view analytics."""
    st.markdown(
        """
        <div class="oaf-banner">
          <h1>One Acre Fund — Jimma Expansion Survey</h1>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_left, col_center, col_right = st.columns([1, 1.4, 1])
    with col_center:
        st.subheader("Sign In to Continue")
        st.caption(
            "Authenticate first to connect to KoboToolbox, exclude training submissions, "
            "and generate live section-by-section survey analytics."
        )

        app_users_configured = has_configured_app_users()

        if app_users_configured:
            tab_acct, tab_kobo = st.tabs(["App Account Login", "KoboToolbox Token Login"])
        else:
            tab_kobo, tab_acct = st.tabs(["KoboToolbox Token Login", "App Account Login (Setup Info)"])

        with tab_acct:
            if app_users_configured:
                with st.form("app_login_form", clear_on_submit=False):
                    username = st.text_input("Username", placeholder="Enter your username")
                    password = st.text_input("Password", type="password", placeholder="Enter your password")
                    submitted = st.form_submit_button("Sign In", type="primary", width="stretch")
                if submitted:
                    ok, result = verify_app_credentials(username, password)
                    if ok:
                        st.session_state["authenticated"] = True
                        st.session_state["auth_user"] = result
                        st.session_state["auth_method"] = "App Credentials"
                        st.rerun()
                    else:
                        st.error(result)
            else:
                st.info(
                    "App username/password credentials are not configured yet in `.streamlit/secrets.toml` "
                    "(or `APP_USERNAME` / `APP_PASSWORD` environment variables). "
                    "Use the **KoboToolbox Token Login** tab with your Kobo API token, "
                    "or add `[auth]` to `.streamlit/secrets.toml`."
                )

        with tab_kobo:
            with st.form("kobo_login_form", clear_on_submit=False):
                k_url = st.text_input("KoboToolbox Server URL", value=st.session_state.get("kobo_url", ""))
                k_uid = st.text_input("Survey Asset UID", value=st.session_state.get("survey_uid", ""))
                k_tok = st.text_input(
                    "KoboToolbox API Token",
                    value=st.session_state.get("kobo_token", ""),
                    type="password",
                    help="Verified directly against KoboToolbox /api/v2/assets/{uid}/.",
                )
                kobo_submitted = st.form_submit_button("Verify Kobo Token & Sign In", type="primary", width="stretch")

            if kobo_submitted:
                with st.spinner("Verifying credentials with KoboToolbox..."):
                    ok, msg, owner = verify_kobo_token(k_url, k_tok, k_uid)
                if ok:
                    st.session_state["authenticated"] = True
                    st.session_state["auth_user"] = owner
                    st.session_state["auth_method"] = "KoboToolbox API Token"
                    st.session_state["kobo_url"] = k_url.strip().rstrip("/")
                    st.session_state["survey_uid"] = k_uid.strip()
                    st.session_state["kobo_token"] = k_tok.strip()
                    st.rerun()
                else:
                    st.error(msg)


def _trigger_kobo_fetch() -> None:
    """Fetch raw submissions from KoboToolbox and store in session_state."""
    try:
        with st.spinner("Fetching live submissions from KoboToolbox and excluding training data..."):
            raw_df, origin_note = fetch_kobo_submissions(
                kobo_url=st.session_state["kobo_url"],
                kobo_token=st.session_state["kobo_token"],
                survey_uid=st.session_state["survey_uid"],
            )
        st.session_state["raw_df"] = raw_df
        st.session_state["data_origin_note"] = origin_note
        st.session_state["fetch_timestamp"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        st.session_state["fetch_error"] = None
    except Exception as exc:
        st.session_state["fetch_error"] = str(exc)


def render_sidebar() -> tuple[object, list[str]]:
    """Render authenticated sidebar controls and return active start date and selected woredas."""
    with st.sidebar:
        st.markdown(f"### 🌱 Jimma Survey Portal")
        st.success(f"Signed in as **{st.session_state['auth_user']}** ({st.session_state['auth_method']})")

        if st.button("Sign Out", width="stretch"):
            logout_user()
            st.rerun()

        st.divider()
        st.subheader("1. KoboToolbox Connection")
        st.session_state["kobo_url"] = st.text_input("Server URL", value=st.session_state.get("kobo_url", ""))
        st.session_state["survey_uid"] = st.text_input("Survey UID", value=st.session_state.get("survey_uid", ""))
        st.session_state["kobo_token"] = st.text_input(
            "API Token",
            value=st.session_state.get("kobo_token", ""),
            type="password",
        )

        if st.button("🔄 Fetch / Refresh Kobo Data", type="primary", width="stretch"):
            _trigger_kobo_fetch()

        if st.session_state.get("fetch_timestamp"):
            st.caption(f"Last fetched: `{st.session_state['fetch_timestamp']}`")

        st.divider()
        st.subheader("2. Training Exclusion & Filters")
        st.info(
            "**Training data is ALWAYS excluded** (`is_training = 1`, `survey_mode = training`, "
            "or `enumerator = test`). All KPIs, tables, charts, and exports exclude training records."
        )

        use_start_date = st.checkbox("Filter by analysis start date", value=True)
        start_date_val = None
        if use_start_date:
            start_date_val = st.date_input(
                "Analysis Start Date",
                value=DEFAULT_ANALYSIS_START_DATE,
                help="Matches ANALYSIS_START_DATE in the QMD template (2026-12-02).",
            )

        selected_woredas: list[str] = []
        raw_df = st.session_state.get("raw_df")
        if raw_df is not None and len(raw_df) > 0:
            base_proc = process_survey_data(
                raw_df,
                data_origin_note=st.session_state.get("data_origin_note", "Live KoboToolbox API"),
                analysis_start_date=start_date_val,
            )
            w_opts = sorted(base_proc.df["woreda_label"].dropna().astype(str).unique().tolist())
            selected_woredas = st.multiselect(
                "Filter Woredas (optional)",
                options=w_opts,
                default=[],
                help="Leave empty to include all Woredas.",
            )

        st.divider()
        with st.expander("Offline Fallback: Upload Excel / CSV"):
            uploaded = st.file_uploader("Upload Kobo export (.xlsx / .csv)", type=["xlsx", "xls", "csv"])
            if uploaded is not None:
                if st.button("Load Uploaded File", width="stretch"):
                    try:
                        raw_df_up, note_up = load_uploaded_survey_file(uploaded.getvalue(), uploaded.name)
                        st.session_state["raw_df"] = raw_df_up
                        st.session_state["data_origin_note"] = note_up
                        st.session_state["fetch_timestamp"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                        st.session_state["fetch_error"] = None
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Could not read file: {exc}")

    return start_date_val, selected_woredas


def _slice_woredas(proc: ProcessedSurveyData, selected_woredas: list[str]) -> ProcessedSurveyData:
    """Apply optional Woreda slice on top of the already training-excluded dataset."""
    if not selected_woredas or len(proc.df) == 0:
        return proc
    df_sub = proc.df[proc.df["woreda_label"].isin(selected_woredas)].copy().reset_index(drop=True)
    elig_sub = df_sub[df_sub["is_eligible"]].copy().reset_index(drop=True)
    return ProcessedSurveyData(
        df=df_sub,
        elig_df=elig_sub,
        excluded_training_df=proc.excluded_training_df,
        data_origin_note=f"{proc.data_origin_note} | Woreda Filter: {', '.join(selected_woredas)}",
        analysis_start_date=proc.analysis_start_date,
        n_raw_total=proc.n_raw_total,
        n_training_excl=proc.n_training_excl,
        n_pre_date_excl=proc.n_pre_date_excl,
        n_actual_pre_dedup=proc.n_actual_pre_dedup,
        n_duplicates_excl=proc.n_duplicates_excl,
        n_unique_actual=len(df_sub),
        n_consented=int(df_sub["has_consent"].sum()) if len(df_sub) else 0,
        n_eligible=len(elig_sub),
    )


def render_dashboard() -> None:
    start_date_val, selected_woredas = render_sidebar()

    st.markdown(
        """
        <div class="oaf-banner">
          <h1>One Acre Fund — Jimma Expansion Survey</h1>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if st.session_state.get("fetch_error"):
        st.error(f"KoboToolbox fetch failed: {st.session_state['fetch_error']}")

    raw_df = st.session_state.get("raw_df")
    if raw_df is None:
        col1, col2, col3 = st.columns([1, 2, 1])
        with col2:
            st.info(
                "You are logged in. Click the button below to fetch live survey submissions from "
                "KoboToolbox."
            )
            if st.button("🚀 Click to Fetch Live Data from KoboToolbox", type="primary", width="stretch"):
                _trigger_kobo_fetch()
                st.rerun()
        return

    base_proc = process_survey_data(
        raw_df,
        data_origin_note=st.session_state.get("data_origin_note", "Live KoboToolbox API"),
        analysis_start_date=start_date_val,
    )
    proc = _slice_woredas(base_proc, selected_woredas)

    if proc.n_unique_actual == 0:
        st.warning(
            "0 non-training interviews match the current date/Woreda filters. "
            "Check your Analysis Start Date or Woreda selection in the sidebar."
        )
        return

    sections = build_all_sections(proc)

    # 9 Colorful Section Tabs directly below the title
    tab_icons = ["📊", "👥", "🌾", "🌳", "🌱", "🚧", "🏆", "💰", "📍"]
    tab_names = [f"{icon} {sec.sheet_name}" for icon, sec in zip(tab_icons, sections)]
    tabs = st.tabs(tab_names)

    # Tab 1: Survey Progress
    with tabs[0]:
        sec = sections[0]
        _render_section_header(sec)
        c1, c2 = st.columns(2)
        with c1:
            fig_w = chart_woreda_progress(sec.tables[1].data)
            if fig_w is not None:
                st.plotly_chart(fig_w, width="stretch")
        with c2:
            fig_d = chart_daily_trend(proc.df)
            if fig_d is not None:
                st.plotly_chart(fig_d, width="stretch")
        for idx, tbl in enumerate(sec.tables):
            _render_table(tbl, key_prefix=f"t0_{idx}")

    # Tab 2: Sec 3 Socioeconomic
    with tabs[1]:
        sec = sections[1]
        _render_section_header(sec)
        fig_age, fig_edu = chart_demographics_age_edu(sec.tables[2].data, sec.tables[3].data)
        c1, c2 = st.columns(2)
        with c1:
            if fig_age is not None:
                st.plotly_chart(fig_age, width="stretch")
        with c2:
            if fig_edu is not None:
                st.plotly_chart(fig_edu, width="stretch")
        for idx, tbl in enumerate(sec.tables):
            _render_table(tbl, key_prefix=f"t1_{idx}")

    # Tab 3: Sec 4 Land & Livelihood
    with tabs[2]:
        sec = sections[2]
        _render_section_header(sec)
        c1, c2 = st.columns(2)
        with c1:
            fig_inc = chart_horizontal_share(sec.tables[3].data, "Income Source", "Households (N)", "Main Household Income Sources")
            if fig_inc is not None:
                st.plotly_chart(fig_inc, width="stretch")
        with c2:
            fig_crop = chart_horizontal_share(sec.tables[4].data, "Major Crop", "Households (N)", "Top Major Crops Grown", color="#00796B")
            if fig_crop is not None:
                st.plotly_chart(fig_crop, width="stretch")
        for idx, tbl in enumerate(sec.tables):
            _render_table(tbl, key_prefix=f"t2_{idx}")

    # Tab 4: Sec 5 Current Trees
    with tabs[3]:
        sec = sections[3]
        _render_section_header(sec)
        fig_sp = chart_species_inventory(sec.tables[1].data)
        if fig_sp is not None:
            st.plotly_chart(fig_sp, width="stretch")
        for idx, tbl in enumerate(sec.tables):
            _render_table(tbl, key_prefix=f"t3_{idx}")

    # Tab 5: Sec 6 Past Planting
    with tabs[4]:
        sec = sections[4]
        _render_section_header(sec)
        c1, c2 = st.columns(2)
        with c1:
            fig_src = chart_horizontal_share(
                sec.tables[2].data,
                "Seedling Source",
                "Unique Planter HHs Using (N)",
                "Seedling Sources Used Last Rainy Season",
            )
            if fig_src is not None:
                st.plotly_chart(fig_src, width="stretch")
        with c2:
            fig_lim = chart_horizontal_share(
                sec.tables[5].data,
                "Limitation Faced Last Year",
                "Households (N)",
                "Supply & Demand Limitations Faced Last Year",
                color="#EF6C00",
            )
            if fig_lim is not None:
                st.plotly_chart(fig_lim, width="stretch")
        for idx, tbl in enumerate(sec.tables):
            _render_table(tbl, key_prefix=f"t4_{idx}")

    # Tab 6: Sec 7 Constraints & Ext
    with tabs[5]:
        sec = sections[5]
        _render_section_header(sec)
        c1, c2 = st.columns(2)
        with c1:
            fig_con = chart_horizontal_share(
                sec.tables[1].data,
                "Tree-Planting Constraint",
                "Households (N)",
                "Main Tree-Planting Constraints",
                color="#EF6C00",
            )
            if fig_con is not None:
                st.plotly_chart(fig_con, width="stretch")
        with c2:
            fig_sup = chart_horizontal_share(
                sec.tables[2].data,
                "Priority Support Need",
                "Households (N)",
                "Priority Farmer Support Needs",
                color="#00796B",
            )
            if fig_sup is not None:
                st.plotly_chart(fig_sup, width="stretch")
        for idx, tbl in enumerate(sec.tables):
            _render_table(tbl, key_prefix=f"t5_{idx}")

    # Tab 7: Sec 8 Preference Ranking
    with tabs[6]:
        sec = sections[6]
        _render_section_header(sec)
        fig_borda = chart_preference_borda(sec.tables[0].data)
        if fig_borda is not None:
            st.plotly_chart(fig_borda, width="stretch")
        for idx, tbl in enumerate(sec.tables):
            _render_table(tbl, key_prefix=f"t6_{idx}")

    # Tab 8: Sec 9 Future Demand & WTP
    with tabs[7]:
        sec = sections[7]
        _render_section_header(sec)
        c1, c2 = st.columns([1, 1.5])
        with c1:
            fig_wtp = chart_wtp_donut(sec.tables[3].data)
            if fig_wtp is not None:
                st.plotly_chart(fig_wtp, width="stretch")
        with c2:
            fig_dem = chart_demand_price_sensitivity(sec.tables[1].data)
            if fig_dem is not None:
                st.plotly_chart(fig_dem, width="stretch")
        for idx, tbl in enumerate(sec.tables):
            _render_table(tbl, key_prefix=f"t7_{idx}")

    # Tab 9: Sec 10 Verification & Notes
    with tabs[8]:
        sec = sections[8]
        _render_section_header(sec)
        fig_map = chart_gps_map(proc.df)
        if fig_map is not None:
            st.plotly_chart(fig_map, width="stretch")
        for idx, tbl in enumerate(sec.tables):
            _render_table(tbl, key_prefix=f"t8_{idx}")

    # Export controls placed cleanly below section tabs
    with st.expander("📥 Export Results (Excel & CSV)", expanded=False):
        dl1, dl2, dl3 = st.columns(3)
        with dl1:
            excel_bytes = build_styled_excel_bytes(sections)
            st.download_button(
                label="Download 9-Tab Styled Excel Report (.xlsx)",
                data=excel_bytes,
                file_name=f"jimma_seedling_demand_report_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                width="stretch",
            )
        with dl2:
            csv_clean = proc.df.to_csv(index=False).encode("utf-8")
            st.download_button(
                label="Download Cleaned Actual Interviews (.csv)",
                data=csv_clean,
                file_name=f"jimma_cleaned_actual_interviews_{datetime.now().strftime('%Y%m%d_%H%M')}.csv",
                mime="text/csv",
                width="stretch",
            )
        with dl3:
            csv_elig = proc.elig_df.to_csv(index=False).encode("utf-8")
            st.download_button(
                label="Download Eligible Households Only (.csv)",
                data=csv_elig,
                file_name=f"jimma_eligible_households_{datetime.now().strftime('%Y%m%d_%H%M')}.csv",
                mime="text/csv",
                width="stretch",
            )


def main() -> None:
    init_auth_state()
    if not st.session_state.get("authenticated", False):
        render_login_screen()
    else:
        render_dashboard()


if __name__ == "__main__":
    main()
