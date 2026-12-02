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
    page_title="Jimma Tree Seedling Demand Survey | One Acre Fund",
    page_icon="🌱",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Inject subtle One Acre Fund styling
st.markdown(
    f"""
    <style>
      .oaf-banner {{
        background: linear-gradient(135deg, {OAF_DARK_GREEN} 0%, {OAF_PRI_GREEN} 100%);
        color: #FFFFFF;
        padding: 1.15rem 1.4rem;
        border-radius: 10px;
        margin-bottom: 1rem;
      }}
      .oaf-banner h1 {{
        margin: 0;
        font-size: 1.45rem;
        font-weight: 700;
        color: #FFFFFF;
      }}
      .oaf-banner p {{
        margin: 0.3rem 0 0 0;
        font-size: 0.92rem;
        color: #E8F5E9;
      }}
      .oaf-audit-bar {{
        background-color: {OAF_LGT_GREEN};
        border-left: 5px solid {OAF_DARK_GREEN};
        padding: 0.75rem 1rem;
        border-radius: 6px;
        margin-bottom: 1rem;
        color: #1B5E20;
        font-size: 0.92rem;
      }}
      .oaf-section-hdr {{
        background-color: {OAF_LGT_GREEN};
        border-left: 4px solid {OAF_PRI_GREEN};
        padding: 0.65rem 1rem;
        border-radius: 6px;
        margin-bottom: 0.9rem;
      }}
      .oaf-section-hdr h3 {{
        margin: 0;
        color: {OAF_DARK_GREEN};
        font-size: 1.12rem;
      }}
      .oaf-section-hdr small {{
        color: #2E7D32;
      }}
    </style>
    """,
    unsafe_allow_html=True,
)


def _format_table_for_display(df: pd.DataFrame, has_total: bool = False):
    """Format numeric, decimal, and percentage columns cleanly for Streamlit tables."""
    if len(df) == 0:
        return df

    formatters = {}
    for col in df.columns:
        c = str(col)
        if not pd.api.types.is_numeric_dtype(df[col]):
            continue
        if re.search(r"(%|\bPct\b|\bRate\b|\bShare\b|Retention)", c):
            formatters[col] = lambda v: "" if pd.isna(v) else f"{v * 100:.1f}%"
        elif (
            re.search(
                r"(\(N\)|\(Sum\)|Total Seedlings|Total Trees|Total Qty|Total Planned|Total 3-Yr|Capacity \(Sum\))",
                c,
            )
            or c in {"Interviews", "Eligible", "Ranked (N)", "Top-1 (N)", "Top-3 (N)", "Top-5 (N)", "Borda Score", "Overall Priority"}
        ):
            formatters[col] = lambda v: "" if pd.isna(v) else f"{int(round(v)):,}"
        elif re.search(r"(Mean|Avg|Median|Min|Max|Price|ETB|Elasticity|Duration|Precision|Drift|\(ha\))", c):
            formatters[col] = lambda v: "" if pd.isna(v) else f"{v:,.2f}"
        elif pd.api.types.is_integer_dtype(df[col]):
            formatters[col] = lambda v: "" if pd.isna(v) else f"{int(v):,}"

    styler = df.style.format(formatters, na_rep="")
    if has_total and len(df) > 0:
        last_idx = df.index[-1]

        def _highlight_total(row):
            if row.name == last_idx:
                return ["background-color: #E8F5E9; font-weight: 700; color: #1B5E20"] * len(row)
            return [""] * len(row)

        styler = styler.apply(_highlight_total, axis=1)
    return styler


def _render_table(spec: TableSpec) -> None:
    st.markdown(f"**{spec.title}**")
    if len(spec.data) == 0:
        st.info("No records available for this table under the current filter.")
        return
    st.dataframe(
        _format_table_for_display(spec.data, has_total=spec.has_total),
        width="stretch",
        hide_index=True,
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
          <h1>One Acre Fund — Ethiopia Tree Seedling Demand Study</h1>
          <p>Jimma Expansion Survey Analytics Dashboard &bull; Secure Access Portal</p>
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
          <h1>One Acre Fund — Ethiopia Tree Seedling Demand Study (Jimma Expansion Survey)</h1>
          <p>Live KoboToolbox Pipeline &bull; Mandatory Training Exclusion &bull; Section-by-Section Analytics</p>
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
                "KoboToolbox. All training/practice submissions (`enumerator = test`, `survey_mode = training`, "
                "or `is_training = 1`) will be automatically excluded before any analysis runs."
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

    # Mandatory Training Exclusion & Funnel Banner
    st.markdown(
        f"""
        <div class="oaf-audit-bar">
          <strong>Training Exclusion Verified:</strong>
          Raw Submissions: <strong>{proc.n_raw_total:,}</strong> &rarr;
          Training Excluded: <strong>{proc.n_training_excl:,}</strong> &rarr;
          Pre-Start Excluded: <strong>{proc.n_pre_date_excl:,}</strong> &rarr;
          Duplicates Removed: <strong>{proc.n_duplicates_excl:,}</strong> &rarr;
          <strong>Unique Actual Interviews (Analysis Base): {proc.n_unique_actual:,}</strong>
          (<strong>Eligible: {proc.n_eligible:,}</strong>)
        </div>
        """,
        unsafe_allow_html=True,
    )

    if proc.n_unique_actual == 0:
        st.warning(
            "0 non-training interviews match the current date/Woreda filters. "
            "Check your Analysis Start Date or Woreda selection in the sidebar."
        )
        if proc.n_training_excl > 0:
            with st.expander(f"Inspect {proc.n_training_excl} excluded training submission(s)"):
                cols = [c for c in ["resp_id_clean", "survey_date", "enumerator_clean", "survey_mode_clean", "woreda_label"] if c in proc.excluded_training_df.columns]
                st.dataframe(proc.excluded_training_df[cols], width="stretch", hide_index=True)
        return

    sections = build_all_sections(proc)

    # Top Executive KPI Strip (strictly from post-training-exclusion data)
    elig_df = proc.elig_df
    n_elig = len(elig_df)
    n_buyers = int(elig_df["is_cash_buyer"].sum()) if n_elig else 0
    yr1_buy = int(round(elig_df["eff_buy_yr1"].sum())) if n_elig else 0
    inc_3yr = int(round(elig_df["net_inc_3yr"].sum())) if n_elig else 0

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Unique Actual Interviews", f"{proc.n_unique_actual:,}", f"-{proc.n_training_excl:,} training excl.", delta_color="off")
    k2.metric("Eligible Households", f"{n_elig:,}", f"{(n_elig / proc.n_unique_actual * 100):.1f}% conversion")
    k3.metric("Cash WTP Buyers", f"{n_buyers:,}", f"{(n_buyers / max(1, n_elig) * 100):.1f}% of eligible")
    k4.metric("Yr-1 Realistic Buy", f"{yr1_buy:,}", "seedlings")
    k5.metric("3-Yr Net Incremental", f"{inc_3yr:,}", "seedlings")

    # Download bar
    with st.expander("📥 Export Results (Training Excluded) & Audit Excluded Records", expanded=False):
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

        if proc.n_training_excl > 0:
            st.caption(f"Excluded training/test records ({proc.n_training_excl} rows — excluded from all calculations above):")
            audit_cols = [c for c in ["resp_id_clean", "survey_date", "enumerator_clean", "survey_mode_clean", "woreda_label", "kebele_label"] if c in proc.excluded_training_df.columns]
            st.dataframe(proc.excluded_training_df[audit_cols], width="stretch", hide_index=True)

    # 9 Section Tabs matching the QMD
    tab_names = [sec.sheet_name for sec in sections]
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
        for tbl in sec.tables:
            _render_table(tbl)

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
        for tbl in sec.tables:
            _render_table(tbl)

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
        for tbl in sec.tables:
            _render_table(tbl)

    # Tab 4: Sec 5 Current Trees
    with tabs[3]:
        sec = sections[3]
        _render_section_header(sec)
        fig_sp = chart_species_inventory(sec.tables[1].data)
        if fig_sp is not None:
            st.plotly_chart(fig_sp, width="stretch")
        for tbl in sec.tables:
            _render_table(tbl)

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
        for tbl in sec.tables:
            _render_table(tbl)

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
        for tbl in sec.tables:
            _render_table(tbl)

    # Tab 7: Sec 8 Preference Ranking
    with tabs[6]:
        sec = sections[6]
        _render_section_header(sec)
        fig_borda = chart_preference_borda(sec.tables[0].data)
        if fig_borda is not None:
            st.plotly_chart(fig_borda, width="stretch")
        for tbl in sec.tables:
            _render_table(tbl)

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
        for tbl in sec.tables:
            _render_table(tbl)

    # Tab 9: Sec 10 Verification & Notes
    with tabs[8]:
        sec = sections[8]
        _render_section_header(sec)
        fig_map = chart_gps_map(proc.df)
        if fig_map is not None:
            st.plotly_chart(fig_map, width="stretch")
        for tbl in sec.tables:
            _render_table(tbl)


def main() -> None:
    init_auth_state()
    if not st.session_state.get("authenticated", False):
        render_login_screen()
    else:
        render_dashboard()


if __name__ == "__main__":
    main()
