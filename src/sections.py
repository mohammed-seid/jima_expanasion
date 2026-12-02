"""Section-by-section analytics replicating all 9 tabs of analyze_and_upload_jimma_survey.qmd."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from src.dictionaries import (
    CONSTRAINTS_LABELS,
    CROP_LABELS,
    DA_FREQ_LABELS,
    EDU_LABELS,
    FRUIT_COFFEE_CODES,
    FUTURE_PLAN_LABELS,
    IMPACT_PATHWAY_LABELS,
    INCOME_LABELS,
    INCREMENTAL_LABELS,
    KNOWLEDGE_SRC_LABELS,
    LAND_UNIT_LABELS,
    LIMITATIONS_LABELS,
    MARITAL_LABELS,
    MORTALITY_LABELS,
    NGO_LABELS,
    PLANTING_LOC_LABELS,
    PREF_VARIETY_LABELS,
    RANK_SPECIES_CODES,
    RANK_SPECIES_LABELS,
    REPLACED_SOURCE_LABELS,
    SEED_SOURCE_LABELS,
    SPACE_AVAIL_LABELS,
    SPECIES_16_CODES,
    SPECIES_16_LABELS,
    SPECIES_16_SHORT,
    SPECIES_BASE_PRICES,
    SUPPORT_NEED_LABELS,
    USES_LABELS,
    WHY_HELPFUL_LABELS,
    WTP_LABELS,
    WTP_NO_REASON_LABELS,
)
from src.pipeline import (
    ProcessedSurveyData,
    coalesce_series,
    count_multiselect,
    get_col_chr,
    get_col_num_na,
    has_token,
    safe_chr_series,
    safe_max,
    safe_mean,
    safe_median,
    safe_min,
    safe_rate,
    safe_sum,
)


@dataclass
class TableSpec:
    title: str
    data: pd.DataFrame
    has_total: bool = False


@dataclass
class SectionReport:
    sheet_name: str
    banner_title: str
    banner_sub: str
    tables: list[TableSpec]


def _append_total_row(body: pd.DataFrame, tot: pd.DataFrame) -> pd.DataFrame:
    """Concatenate summary total row onto body without empty-DataFrame dtype warnings."""
    if len(body) == 0:
        return tot.reset_index(drop=True)
    return pd.concat([body, tot], ignore_index=True)


def _fmt_int(val: float | int) -> str:
    if val is None or pd.isna(val):
        return "0"
    return f"{int(round(float(val))):,}"


def _fmt_pct(num: float, den: float, digits: int = 1) -> str:
    r = safe_rate(num, den, digits=4)
    if pd.isna(r):
        return "N/A"
    return f"{round(r * 100, digits):.{digits}f}%"


def _fmt_val(val: float, digits: int = 1) -> str:
    if val is None or pd.isna(val):
        return "N/A"
    return f"{round(float(val), digits)}"


def _fmt_range(min_v: float, max_v: float, digits: int = 0) -> str:
    if pd.isna(min_v) or pd.isna(max_v):
        return "N/A"
    if digits == 0:
        return f"{int(round(min_v))} – {int(round(max_v))}"
    return f"{round(min_v, digits):.{digits}f} – {round(max_v, digits):.{digits}f}"


def _date_str(s: pd.Series, fn: str) -> str:
    v = s.dropna()
    if len(v) == 0:
        return "N/A"
    dt = v.min() if fn == "min" else v.max()
    return dt.strftime("%Y-%m-%d")


# ---------------------------------------------------------------------------
# TAB 1: Survey Progress, Screening & Field Performance (Sections 1 & 2)
# ---------------------------------------------------------------------------
def build_tab1_survey_progress(data: ProcessedSurveyData) -> SectionReport:
    df = data.df
    elig_df = data.elig_df
    n_unique_actual = len(df)
    n_eligible = len(elig_df)

    t1_progress_kpi = pd.DataFrame(
        {
            "Operational Metric / Screening Indicator": [
                "Data Source",
                "Total Raw Submissions Received",
                "Training / Practice Submissions Excluded (enumerator = test / is_training)",
                "Pre-Start Date Submissions Excluded",
                "Duplicate Respondent IDs Removed",
                "Total Unique Actual Interviews (Analysis Base)",
                "Consented to Interview (consent = Yes)",
                "Primary / Joint Tree Decision-Maker (deci_maker = Yes)",
                "Informed on HH Tree Planting & Demand (knows_info = Yes)",
                "Fully Eligible Interviews (Sections 3–9 Completed)",
                "Ineligible / Refused Interviews",
                "Eligibility Conversion Rate (% of Actual Interviews)",
                "Earliest Actual Interview Date",
                "Latest Actual Interview Date",
                "Active Field Enumerators (N)",
                "Woredas Covered (N)",
                "Kebeles Covered (N)",
            ],
            "Value": [
                data.data_origin_note,
                _fmt_int(data.n_raw_total),
                _fmt_int(data.n_training_excl),
                _fmt_int(data.n_pre_date_excl),
                _fmt_int(data.n_duplicates_excl),
                _fmt_int(n_unique_actual),
                _fmt_int(data.n_consented),
                _fmt_int(df["is_deci_maker"].sum() if n_unique_actual else 0),
                _fmt_int(df["has_knows_info"].sum() if n_unique_actual else 0),
                _fmt_int(n_eligible),
                _fmt_int(n_unique_actual - n_eligible),
                _fmt_pct(n_eligible, n_unique_actual, 1),
                _date_str(df["survey_date"], "min") if n_unique_actual else "N/A",
                _date_str(df["survey_date"], "max") if n_unique_actual else "N/A",
                _fmt_int(df["enumerator_clean"].nunique() if n_unique_actual else 0),
                _fmt_int(df["woreda_label"].nunique() if n_unique_actual else 0),
                _fmt_int(
                    (df["woreda_label"].astype(str) + "||" + df["kebele_label"].astype(str)).nunique()
                    if n_unique_actual
                    else 0
                ),
            ],
        }
    )

    # Table 2: Progress & Eligibility Breakdown by Woreda
    if n_unique_actual > 0:
        rows = []
        for w, grp in df.groupby("woreda_label", dropna=False):
            n_g = len(grp)
            n_el = int(grp["is_eligible"].sum())
            rows.append(
                {
                    "Woreda": w,
                    "Unique Kebeles (N)": int(grp["kebele_label"].nunique()),
                    "Actual Interviews (N)": n_g,
                    "Consented (N)": int(grp["has_consent"].sum()),
                    "Eligible (N)": n_el,
                    "Ineligible / Refused (N)": n_g - n_el,
                    "Eligibility Rate (%)": safe_rate(n_el, n_g),
                    "Share of Sample (%)": safe_rate(n_g, n_unique_actual),
                    "Mean Duration (min)": safe_mean(grp["duration_min"], 1),
                }
            )
        t2_body = pd.DataFrame(rows).sort_values(
            by=["Actual Interviews (N)", "Woreda"], ascending=[False, True]
        )
    else:
        t2_body = pd.DataFrame(
            columns=[
                "Woreda",
                "Unique Kebeles (N)",
                "Actual Interviews (N)",
                "Consented (N)",
                "Eligible (N)",
                "Ineligible / Refused (N)",
                "Eligibility Rate (%)",
                "Share of Sample (%)",
                "Mean Duration (min)",
            ]
        )

    t2_tot = pd.DataFrame(
        [
            {
                "Woreda": "Overall Total",
                "Unique Kebeles (N)": int(
                    (df["woreda_label"].astype(str) + "||" + df["kebele_label"].astype(str)).nunique()
                )
                if n_unique_actual
                else 0,
                "Actual Interviews (N)": n_unique_actual,
                "Consented (N)": int(df["has_consent"].sum()) if n_unique_actual else 0,
                "Eligible (N)": n_eligible,
                "Ineligible / Refused (N)": n_unique_actual - n_eligible,
                "Eligibility Rate (%)": safe_rate(n_eligible, n_unique_actual),
                "Share of Sample (%)": 1.0 if n_unique_actual else np.nan,
                "Mean Duration (min)": safe_mean(df["duration_min"], 1) if n_unique_actual else np.nan,
            }
        ]
    )
    t2_woreda_prog = _append_total_row(t2_body, t2_tot)

    # Table 3: Progress Breakdown by Woreda & Kebele
    if n_unique_actual > 0:
        k_rows = []
        for (w, k), grp in df.groupby(["woreda_label", "kebele_label"], dropna=False):
            n_g = len(grp)
            el_mask = grp["is_eligible"]
            k_rows.append(
                {
                    "Woreda": w,
                    "Kebele": k,
                    "Actual Interviews (N)": n_g,
                    "Eligible (N)": int(el_mask.sum()),
                    "Eligibility Rate (%)": safe_rate(int(el_mask.sum()), n_g),
                    "Mean Land (ha)": safe_mean(grp.loc[el_mask, "land_ha_num"], 2),
                    "Cash WTP Buyers (N)": int((el_mask & grp["is_cash_buyer"]).sum()),
                }
            )
        t3_body = pd.DataFrame(k_rows).sort_values(
            by=["Woreda", "Actual Interviews (N)", "Kebele"], ascending=[True, False, True]
        )
    else:
        t3_body = pd.DataFrame(
            columns=[
                "Woreda",
                "Kebele",
                "Actual Interviews (N)",
                "Eligible (N)",
                "Eligibility Rate (%)",
                "Mean Land (ha)",
                "Cash WTP Buyers (N)",
            ]
        )

    t3_tot = pd.DataFrame(
        [
            {
                "Woreda": "Overall Total",
                "Kebele": f"{len(t3_body)} Kebeles",
                "Actual Interviews (N)": n_unique_actual,
                "Eligible (N)": n_eligible,
                "Eligibility Rate (%)": safe_rate(n_eligible, n_unique_actual),
                "Mean Land (ha)": safe_mean(elig_df["land_ha_num"], 2) if n_eligible else np.nan,
                "Cash WTP Buyers (N)": int(elig_df["is_cash_buyer"].sum()) if n_eligible else 0,
            }
        ]
    )
    t3_kebele_prog = _append_total_row(t3_body, t3_tot)

    # Table 4: Enumerator Daily Productivity Matrix
    if n_unique_actual > 0:
        e_rows = []
        for en, grp in df.groupby("enumerator_clean", dropna=False):
            e_rows.append(
                {
                    "Enumerator": en,
                    "Assigned Woredas": ", ".join(sorted(grp["woreda_label"].dropna().astype(str).unique())),
                    "Total Interviews (N)": len(grp),
                    "Eligible (N)": int(grp["is_eligible"].sum()),
                    "Eligibility Rate (%)": safe_rate(int(grp["is_eligible"].sum()), len(grp)),
                    "Mean Duration (min)": safe_mean(grp["duration_min"], 1),
                }
            )
        enum_stats = pd.DataFrame(e_rows)

        dated = df[df["survey_date"].notna()].copy()
        if len(dated) > 0:
            dated["date_str"] = dated["survey_date"].dt.strftime("%Y-%m-%d")
            daily = pd.crosstab(dated["enumerator_clean"], dated["date_str"])
            daily = daily.reindex(sorted(daily.columns), axis=1)
            daily.index.name = "Enumerator"
            daily = daily.reset_index()
            t4_matrix = enum_stats.merge(daily, on="Enumerator", how="left").fillna(0)
            date_cols = [c for c in daily.columns if c != "Enumerator"]
            for dc in date_cols:
                t4_matrix[dc] = t4_matrix[dc].astype(int)
        else:
            date_cols = []
            t4_matrix = enum_stats

        t4_matrix = t4_matrix.sort_values(
            by=["Total Interviews (N)", "Enumerator"], ascending=[False, True]
        ).reset_index(drop=True)

        tot_row = {
            "Enumerator": "OVERALL TOTAL",
            "Assigned Woredas": f"{df['woreda_label'].nunique()} Woredas",
            "Total Interviews (N)": n_unique_actual,
            "Eligible (N)": n_eligible,
            "Eligibility Rate (%)": safe_rate(n_eligible, n_unique_actual),
            "Mean Duration (min)": safe_mean(df["duration_min"], 1),
        }
        for dc in date_cols:
            tot_row[dc] = int(t4_matrix[dc].sum())
        t4_enum_matrix = pd.concat([t4_matrix, pd.DataFrame([tot_row])], ignore_index=True)
    else:
        t4_enum_matrix = pd.DataFrame(
            columns=["Enumerator", "Assigned Woredas", "Total Interviews (N)", "Eligible (N)", "Eligibility Rate (%)", "Mean Duration (min)"]
        )

    return SectionReport(
        sheet_name="Survey Progress",
        banner_title="Sections 1–2: Survey Progress, Screening Eligibility & Enumerator Performance",
        banner_sub=(
            f"Unique Actual Interviews: N = {n_unique_actual} | Eligible Households: n = {n_eligible} "
            f"| Training Excluded: {data.n_training_excl}"
        ),
        tables=[
            TableSpec("TABLE 1: JIMMA SURVEY PROGRESS, SCREENING FUNNEL & KPI OVERVIEW", t1_progress_kpi, False),
            TableSpec("TABLE 2: SURVEY PROGRESS & ELIGIBILITY BY WOREDA", t2_woreda_prog, True),
            TableSpec("TABLE 3: SURVEY PROGRESS BY WOREDA & KEBELE", t3_kebele_prog, True),
            TableSpec("TABLE 4: ENUMERATOR PRODUCTIVITY & DAILY INTERVIEW MATRIX", t4_enum_matrix, True),
        ],
    )


# ---------------------------------------------------------------------------
# TAB 2: Section 3 — Household Socio-Economic Profile
# ---------------------------------------------------------------------------
def build_tab2_socioeconomic(data: ProcessedSurveyData) -> SectionReport:
    elig_df = data.elig_df
    n_elig = len(elig_df)

    resp_gender = get_col_chr(elig_df, "resp_gender")
    marital = get_col_chr(elig_df, "marital_status")
    edu = get_col_chr(elig_df, "resp_education_level")

    n_female = int((resp_gender == "female").sum())
    n_male = int((resp_gender == "male").sum())
    n_married = int((marital == "married").sum())
    n_prim_plus = int(edu.isin(["complete_primary", "some_secondary", "complete_secondary", "college_univ"]).sum())

    t1_socio_kpi = pd.DataFrame(
        {
            "Socio-Economic Indicator": [
                "Eligible Households Analyzed (N)",
                "Female Respondents (N)",
                "Female Share (%)",
                "Male Respondents (N)",
                "Male Share (%)",
                "Mean Respondent Age (Years)",
                "Median Respondent Age (Years)",
                "Age Range (Min – Max Years)",
                "Mean Household Size (Members)",
                "Median Household Size (Members)",
                "Household Size Range (Min – Max)",
                "Currently Married (%)",
                "Completed Primary or Higher Education (%)",
            ],
            "Value": [
                _fmt_int(n_elig),
                _fmt_int(n_female),
                _fmt_pct(n_female, n_elig, 1),
                _fmt_int(n_male),
                _fmt_pct(n_male, n_elig, 1),
                _fmt_val(safe_mean(elig_df["age_num"], 1), 1) if n_elig else "N/A",
                _fmt_val(safe_median(elig_df["age_num"], 1), 1) if n_elig else "N/A",
                _fmt_range(safe_min(elig_df["age_num"], 0), safe_max(elig_df["age_num"], 0), 0) if n_elig else "N/A",
                _fmt_val(safe_mean(elig_df["hh_size_num"], 1), 1) if n_elig else "N/A",
                _fmt_val(safe_median(elig_df["hh_size_num"], 1), 1) if n_elig else "N/A",
                _fmt_range(safe_min(elig_df["hh_size_num"], 0), safe_max(elig_df["hh_size_num"], 0), 0) if n_elig else "N/A",
                _fmt_pct(n_married, n_elig, 1),
                _fmt_pct(n_prim_plus, n_elig, 1),
            ],
        }
    )

    # Table 2: Gender Breakdown
    if n_elig > 0:
        g_series = resp_gender.fillna("Missing").map(lambda x: str(x).title())
        t2_rows = []
        for g, grp in elig_df.assign(_g=g_series).groupby("_g"):
            t2_rows.append(
                {
                    "Gender": g,
                    "Households (N)": len(grp),
                    "Share (%)": safe_rate(len(grp), n_elig),
                    "Mean Age": safe_mean(grp["age_num"], 1),
                    "Mean HH Size": safe_mean(grp["hh_size_num"], 1),
                    "Mean Land (ha)": safe_mean(grp["land_ha_num"], 2),
                }
            )
        t2_gender = pd.DataFrame(t2_rows).sort_values("Households (N)", ascending=False).reset_index(drop=True)
    else:
        t2_gender = pd.DataFrame(columns=["Gender", "Households (N)", "Share (%)", "Mean Age", "Mean HH Size", "Mean Land (ha)"])

    # Table 3: Age Group Breakdown
    age_levels = ["18–29 years", "30–39 years", "40–49 years", "50–59 years", "60+ years", "Missing"]

    def _age_bin(v):
        if pd.isna(v):
            return "Missing"
        if v < 30:
            return "18–29 years"
        if v < 40:
            return "30–39 years"
        if v < 50:
            return "40–49 years"
        if v < 60:
            return "50–59 years"
        return "60+ years"

    if n_elig > 0:
        bins = elig_df["age_num"].map(_age_bin)
        t3_rows = []
        for b in age_levels:
            sub = elig_df[bins == b]
            if len(sub) > 0:
                t3_rows.append(
                    {
                        "Age Bracket": b,
                        "Households (N)": len(sub),
                        "Share (%)": safe_rate(len(sub), n_elig),
                        "Mean HH Size": safe_mean(sub["hh_size_num"], 1),
                        "Mean Land (ha)": safe_mean(sub["land_ha_num"], 2),
                    }
                )
        t3_age_groups = pd.DataFrame(t3_rows)
    else:
        t3_age_groups = pd.DataFrame(columns=["Age Bracket", "Households (N)", "Share (%)", "Mean HH Size", "Mean Land (ha)"])

    # Table 4: Education Level Breakdown
    t4_rows = []
    for code, lbl in EDU_LABELS.items():
        sub = elig_df[edu == code]
        n_c = len(sub)
        t4_rows.append(
            {
                "Education Level": lbl,
                "Households (N)": n_c,
                "Share (%)": safe_rate(n_c, n_elig),
                "Mean Age": safe_mean(sub["age_num"], 1) if n_c else np.nan,
                "Mean Land (ha)": safe_mean(sub["land_ha_num"], 2) if n_c else np.nan,
            }
        )
    t4_education = pd.DataFrame(t4_rows)

    # Table 5: Marital Status Breakdown
    t5_rows = []
    for code, lbl in MARITAL_LABELS.items():
        sub = elig_df[marital == code]
        n_c = len(sub)
        t5_rows.append(
            {
                "Marital Status": lbl,
                "Households (N)": n_c,
                "Share (%)": safe_rate(n_c, n_elig),
                "Mean Age": safe_mean(sub["age_num"], 1) if n_c else np.nan,
                "Mean HH Size": safe_mean(sub["hh_size_num"], 1) if n_c else np.nan,
            }
        )
    t5_marital = pd.DataFrame(t5_rows)

    # Table 6: Socio-Economic Profile by Woreda
    if n_elig > 0:
        w_rows = []
        for w, grp in elig_df.groupby("woreda_label", dropna=False):
            g_col = get_col_chr(grp, "resp_gender")
            m_col = get_col_chr(grp, "marital_status")
            e_col = get_col_chr(grp, "resp_education_level")
            n_g = len(grp)
            w_rows.append(
                {
                    "Woreda": w,
                    "Households (N)": n_g,
                    "Female (%)": safe_rate(int((g_col == "female").sum()), n_g),
                    "Mean Age": safe_mean(grp["age_num"], 1),
                    "Median Age": safe_median(grp["age_num"], 1),
                    "Mean HH Size": safe_mean(grp["hh_size_num"], 1),
                    "Married (%)": safe_rate(int((m_col == "married").sum()), n_g),
                    "No Formal Edu (%)": safe_rate(int((e_col == "no_formal_edu").sum()), n_g),
                }
            )
        t6_body = pd.DataFrame(w_rows).sort_values(by=["Households (N)", "Woreda"], ascending=[False, True])
    else:
        t6_body = pd.DataFrame(
            columns=["Woreda", "Households (N)", "Female (%)", "Mean Age", "Median Age", "Mean HH Size", "Married (%)", "No Formal Edu (%)"]
        )

    t6_tot = pd.DataFrame(
        [
            {
                "Woreda": "Overall Total",
                "Households (N)": n_elig,
                "Female (%)": safe_rate(n_female, n_elig),
                "Mean Age": safe_mean(elig_df["age_num"], 1) if n_elig else np.nan,
                "Median Age": safe_median(elig_df["age_num"], 1) if n_elig else np.nan,
                "Mean HH Size": safe_mean(elig_df["hh_size_num"], 1) if n_elig else np.nan,
                "Married (%)": safe_rate(n_married, n_elig),
                "No Formal Edu (%)": safe_rate(int((edu == "no_formal_edu").sum()), n_elig),
            }
        ]
    )
    t6_socio_woreda = _append_total_row(t6_body, t6_tot)

    return SectionReport(
        sheet_name="Sec 3 Socioeconomic",
        banner_title="Section 3: Household Socio-Economic Profile",
        banner_sub=f"Eligible Households: N = {n_elig} | Demographics, Education & Household Composition",
        tables=[
            TableSpec("TABLE 1: SECTION 3 SOCIO-ECONOMIC KPI SUMMARY", t1_socio_kpi, False),
            TableSpec("TABLE 2: RESPONDENT GENDER DISTRIBUTION", t2_gender, False),
            TableSpec("TABLE 3: RESPONDENT AGE GROUP DISTRIBUTION", t3_age_groups, False),
            TableSpec("TABLE 4: EDUCATIONAL ATTAINMENT BREAKDOWN", t4_education, False),
            TableSpec("TABLE 5: MARITAL STATUS BREAKDOWN", t5_marital, False),
            TableSpec("TABLE 6: SOCIO-ECONOMIC PROFILE BY WOREDA", t6_socio_woreda, True),
        ],
    )


# ---------------------------------------------------------------------------
# TAB 3: Section 4 — Land, Livelihood & Household Assets
# ---------------------------------------------------------------------------
def build_tab3_land_livelihood(data: ProcessedSurveyData) -> SectionReport:
    elig_df = data.elig_df
    n_elig = len(elig_df)

    main_income = get_col_chr(elig_df, "main_income")
    major_crops = get_col_chr(elig_df, "major_crops")
    land_unit = get_col_chr(elig_df, "land_unit")
    land_raw_inp = get_col_num_na(elig_df, "land_own_input")

    n_sm = int(elig_df["is_smallholder_flag"].sum()) if n_elig else 0
    n_crop_inc = int(has_token(main_income, "crop").sum()) if n_elig else 0
    n_tree_inc = int(has_token(main_income, "treesales").sum()) if n_elig else 0
    n_coffee = int(has_token(major_crops, "coffee").sum()) if n_elig else 0
    n_chat = int(has_token(major_crops, "chat").sum()) if n_elig else 0
    n_fruits = int(has_token(major_crops, "fruits").sum()) if n_elig else 0

    t1_land_kpi = pd.DataFrame(
        {
            "Land & Livelihood Indicator": [
                "Eligible Households (N)",
                "Mean Total Land Owned (ha)",
                "Median Total Land Owned (ha)",
                "Land Owned Range (Min – Max ha)",
                "Total Cumulative Land Across Sample (ha)",
                "Smallholder Farmers (< 3 ha) (N)",
                "Smallholder Share (%)",
                "Crop Farming as Main Income (%)",
                "Tree / Seedling / Firewood Sales as Income (%)",
                "Coffee Growers (%)",
                "Chat / Khat Growers (%)",
                "Fruit Growers (%)",
            ],
            "Value": [
                _fmt_int(n_elig),
                _fmt_val(safe_mean(elig_df["land_ha_num"], 2), 2) if n_elig else "N/A",
                _fmt_val(safe_median(elig_df["land_ha_num"], 2), 2) if n_elig else "N/A",
                _fmt_range(safe_min(elig_df["land_ha_num"], 2), safe_max(elig_df["land_ha_num"], 2), 2) if n_elig else "N/A",
                f"{round(safe_sum(elig_df['land_ha_num']), 2):,.2f}",
                _fmt_int(n_sm),
                _fmt_pct(n_sm, n_elig, 1),
                _fmt_pct(n_crop_inc, n_elig, 1),
                _fmt_pct(n_tree_inc, n_elig, 1),
                _fmt_pct(n_coffee, n_elig, 1),
                _fmt_pct(n_chat, n_elig, 1),
                _fmt_pct(n_fruits, n_elig, 1),
            ],
        }
    )

    # Table 2: Land Measurement Units
    t2_rows = []
    for code, lbl in LAND_UNIT_LABELS.items():
        mask = land_unit == code
        n_c = int(mask.sum())
        t2_rows.append(
            {
                "Measurement Unit": lbl,
                "Households (N)": n_c,
                "Share (%)": safe_rate(n_c, n_elig),
                "Mean Raw Input": safe_mean(land_raw_inp[mask], 2) if n_c else np.nan,
                "Mean Land (ha)": safe_mean(elig_df.loc[mask, "land_ha_num"], 2) if n_c else np.nan,
            }
        )
    t2_land_units = pd.DataFrame(t2_rows)

    # Table 3: Farm Size Tiers
    tier_levels = [
        "< 0.50 ha (Micro)",
        "0.50 – 0.99 ha (Small)",
        "1.00 – 1.99 ha (Medium-Small)",
        "2.00 – 2.99 ha (Medium)",
        ">= 3.00 ha (Large / Non-Smallholder)",
        "Missing",
    ]

    def _farm_tier(v):
        if pd.isna(v):
            return "Missing"
        if v < 0.5:
            return "< 0.50 ha (Micro)"
        if v < 1.0:
            return "0.50 – 0.99 ha (Small)"
        if v < 2.0:
            return "1.00 – 1.99 ha (Medium-Small)"
        if v < 3.0:
            return "2.00 – 2.99 ha (Medium)"
        return ">= 3.00 ha (Large / Non-Smallholder)"

    if n_elig > 0:
        tiers = elig_df["land_ha_num"].map(_farm_tier)
        t3_rows = []
        for t in tier_levels:
            sub = elig_df[tiers == t]
            if len(sub) > 0:
                t3_rows.append(
                    {
                        "Farm Size Tier (ha)": t,
                        "Households (N)": len(sub),
                        "Share (%)": safe_rate(len(sub), n_elig),
                        "Mean Land (ha)": safe_mean(sub["land_ha_num"], 2),
                        "Total Land (ha)": round(safe_sum(sub["land_ha_num"]), 2),
                    }
                )
        t3_farm_tiers = pd.DataFrame(t3_rows)
    else:
        t3_farm_tiers = pd.DataFrame(columns=["Farm Size Tier (ha)", "Households (N)", "Share (%)", "Mean Land (ha)", "Total Land (ha)"])

    # Table 4: Main Income Sources
    t4_income = count_multiselect(
        main_income, INCOME_LABELS, denom_n=n_elig, item_col="Income Source", sample_col="Share of Households (%)"
    )[["Income Source", "Households (N)", "Share of Households (%)", "Share of Total Mentions (%)"]]

    # Table 5: Major Crops Grown
    t5_crops = count_multiselect(
        major_crops, CROP_LABELS, denom_n=n_elig, item_col="Major Crop", sample_col="Share of Households (%)"
    )[["Major Crop", "Households (N)", "Share of Households (%)", "Share of Total Mentions (%)"]]

    # Table 6: Land & Livelihood Summary by Woreda
    if n_elig > 0:
        w_rows = []
        for w, grp in elig_df.groupby("woreda_label", dropna=False):
            crops_g = get_col_chr(grp, "major_crops")
            n_g = len(grp)
            w_rows.append(
                {
                    "Woreda": w,
                    "Households (N)": n_g,
                    "Mean Land (ha)": safe_mean(grp["land_ha_num"], 2),
                    "Median Land (ha)": safe_median(grp["land_ha_num"], 2),
                    "Smallholder <3ha (%)": safe_rate(int(grp["is_smallholder_flag"].sum()), n_g),
                    "Coffee Growers (%)": safe_rate(int(has_token(crops_g, "coffee").sum()), n_g),
                    "Maize Growers (%)": safe_rate(int(has_token(crops_g, "maize").sum()), n_g),
                    "Chat Growers (%)": safe_rate(int(has_token(crops_g, "chat").sum()), n_g),
                }
            )
        t6_body = pd.DataFrame(w_rows).sort_values(by=["Households (N)", "Woreda"], ascending=[False, True])
    else:
        t6_body = pd.DataFrame(
            columns=["Woreda", "Households (N)", "Mean Land (ha)", "Median Land (ha)", "Smallholder <3ha (%)", "Coffee Growers (%)", "Maize Growers (%)", "Chat Growers (%)"]
        )

    t6_tot = pd.DataFrame(
        [
            {
                "Woreda": "Overall Total",
                "Households (N)": n_elig,
                "Mean Land (ha)": safe_mean(elig_df["land_ha_num"], 2) if n_elig else np.nan,
                "Median Land (ha)": safe_median(elig_df["land_ha_num"], 2) if n_elig else np.nan,
                "Smallholder <3ha (%)": safe_rate(n_sm, n_elig),
                "Coffee Growers (%)": safe_rate(n_coffee, n_elig),
                "Maize Growers (%)": safe_rate(int(has_token(major_crops, "maize").sum()), n_elig),
                "Chat Growers (%)": safe_rate(n_chat, n_elig),
            }
        ]
    )
    t6_land_woreda = _append_total_row(t6_body, t6_tot)

    mean_land_txt = _fmt_val(safe_mean(elig_df["land_ha_num"], 2), 2) if n_elig else "N/A"
    return SectionReport(
        sheet_name="Sec 4 Land & Livelihood",
        banner_title="Section 4: Land Ownership, Livelihood & Major Crops",
        banner_sub=(
            f"Eligible Households: N = {n_elig} | Mean Land: {mean_land_txt} ha "
            f"| Smallholders (<3 ha): {_fmt_pct(n_sm, n_elig, 1)}"
        ),
        tables=[
            TableSpec("TABLE 1: SECTION 4 LANDHOLDING & LIVELIHOOD KPI OVERVIEW", t1_land_kpi, False),
            TableSpec("TABLE 2: LAND MEASUREMENT UNITS REPORTED BY FARMERS", t2_land_units, False),
            TableSpec("TABLE 3: FARM SIZE DISTRIBUTION (HECTARES)", t3_farm_tiers, False),
            TableSpec("TABLE 4: MAIN HOUSEHOLD INCOME SOURCES (MULTIPLE RESPONSE)", t4_income, False),
            TableSpec("TABLE 5: MAJOR CROPS GROWN BY HOUSEHOLDS (MULTIPLE RESPONSE)", t5_crops, False),
            TableSpec("TABLE 6: LANDHOLDING & CROP MIX BY WOREDA", t6_land_woreda, True),
        ],
    )


# ---------------------------------------------------------------------------
# TAB 4: Section 5 — Current Trees & Agroforestry Baseline
# ---------------------------------------------------------------------------
def build_tab4_current_trees(data: ProcessedSurveyData) -> SectionReport:
    elig_df = data.elig_df
    n_elig = len(elig_df)
    tree_owners_df = elig_df[elig_df["has_trees_flag"]] if n_elig else elig_df
    n_tree_owners = len(tree_owners_df)

    avail_space = get_col_chr(elig_df, "available_planting_space")
    n_with_space = int(avail_space.isin(["open_land", "niches_only", "replace_old"]).sum()) if n_elig else 0

    t1_cur_kpi = pd.DataFrame(
        {
            "Agroforestry Baseline Indicator": [
                "Eligible Households (N)",
                "Households Currently Having Trees on Farm (N)",
                "Tree Ownership Rate (%)",
                "Mean Species Richness per Eligible HH (Species)",
                "Mean Species Richness per Tree-Owning HH (Species)",
                "Total Existing Trees Counted Across Sample",
                "Mean Existing Trees per Tree-Owning HH",
                "Median Existing Trees per Tree-Owning HH",
                "Households with Available 3-Year Planting Space (%)",
                "Mean Max Additional 3-Year Tree Capacity (Trees/HH)",
                "Median Max Additional 3-Year Tree Capacity (Trees/HH)",
                "Total Aggregate 3-Year Planting Capacity (Trees)",
            ],
            "Value": [
                _fmt_int(n_elig),
                _fmt_int(n_tree_owners),
                _fmt_pct(n_tree_owners, n_elig, 1),
                _fmt_val(safe_mean(elig_df["cur_species_richness"], 2), 2) if n_elig else "N/A",
                _fmt_val(safe_mean(tree_owners_df["cur_species_richness"], 2), 2) if n_tree_owners else "N/A",
                _fmt_int(safe_sum(elig_df["cur_trees_total"])) if n_elig else "0",
                _fmt_val(safe_mean(tree_owners_df["cur_trees_total"], 1), 1) if n_tree_owners else "N/A",
                _fmt_val(safe_median(tree_owners_df["cur_trees_total"], 1), 1) if n_tree_owners else "N/A",
                _fmt_pct(n_with_space, n_elig, 1),
                _fmt_val(safe_mean(elig_df["max_add_cap_num"], 1), 1) if n_elig else "N/A",
                _fmt_val(safe_median(elig_df["max_add_cap_num"], 1), 1) if n_elig else "N/A",
                _fmt_int(safe_sum(elig_df["max_add_cap_num"])) if n_elig else "0",
            ],
        }
    )

    # Table 2: Existing Tree Inventory Across All 16 Species
    tot_stock = max(1.0, safe_sum(elig_df["cur_trees_total"])) if n_elig else 1.0
    sp_rows = []
    for sp in SPECIES_16_CODES:
        has_sp = elig_df[f"has_cur_{sp}"] if n_elig else pd.Series(dtype=bool)
        cnt_sp = elig_df[f"cnt_{sp}_num"] if n_elig else pd.Series(dtype=float)
        owners_cnt = cnt_sp[has_sp] if n_elig else pd.Series(dtype=float)
        n_own = int(has_sp.sum()) if n_elig else 0
        sum_cnt = safe_sum(owners_cnt)
        sp_rows.append(
            {
                "Tree Species": SPECIES_16_LABELS[sp],
                "Owning HHs (N)": n_own,
                "Ownership Rate (% Eligible HH)": safe_rate(n_own, n_elig),
                "Total Trees (Sum)": sum_cnt,
                "Share of Total Tree Stock (%)": safe_rate(sum_cnt, tot_stock),
                "Mean Trees per Owner": safe_mean(owners_cnt, 1),
                "Median Trees per Owner": safe_median(owners_cnt, 1),
                "Max Trees Reported": safe_max(owners_cnt, 0),
            }
        )
    t2_body = pd.DataFrame(sp_rows).sort_values(
        by=["Owning HHs (N)", "Total Trees (Sum)"], ascending=[False, False]
    )
    t2_tot = pd.DataFrame(
        [
            {
                "Tree Species": "ALL 16 SPECIES COMBINED",
                "Owning HHs (N)": n_tree_owners,
                "Ownership Rate (% Eligible HH)": safe_rate(n_tree_owners, n_elig),
                "Total Trees (Sum)": safe_sum(elig_df["cur_trees_total"]) if n_elig else 0.0,
                "Share of Total Tree Stock (%)": 1.0 if n_elig else np.nan,
                "Mean Trees per Owner": safe_mean(tree_owners_df["cur_trees_total"], 1) if n_tree_owners else np.nan,
                "Median Trees per Owner": safe_median(tree_owners_df["cur_trees_total"], 1) if n_tree_owners else np.nan,
                "Max Trees Reported": safe_max(tree_owners_df["cur_trees_total"], 0) if n_tree_owners else np.nan,
            }
        ]
    )
    t2_cur_species = pd.concat([t2_body, t2_tot], ignore_index=True)

    # Table 3: Variety Breakdown for Current Fruit & Coffee Trees
    v_rows = []
    for sp in FRUIT_COFFEE_CODES:
        v_col = get_col_chr(elig_df, f"var_{sp}").dropna()
        n_v = len(v_col)
        n_imp = int((v_col == "improved").sum())
        n_loc = int((v_col == "local").sum())
        n_both = int((v_col == "both").sum())
        v_rows.append(
            {
                "Tree Species": SPECIES_16_SHORT[sp],
                "Responding Owners (N)": n_v,
                "Improved / Grafted (N)": n_imp,
                "Improved / Grafted (%)": safe_rate(n_imp, n_v),
                "Local / Unimproved (N)": n_loc,
                "Local / Unimproved (%)": safe_rate(n_loc, n_v),
                "Both Varieties (N)": n_both,
                "Both Varieties (%)": safe_rate(n_both, n_v),
            }
        )
    t3_cur_varieties = pd.DataFrame(v_rows)

    # Table 4: Current Tree Uses by Species Cross-Tabulation
    u_rows = []
    for sp in SPECIES_16_CODES:
        u_vec = get_col_chr(elig_df, f"use_{sp}").dropna()
        n_u = len(u_vec)
        if n_u > 0:
            tokens_list = [set(str(s).split()) for s in u_vec]
            row = {"Tree Species": SPECIES_16_SHORT[sp], "Responding Owners (N)": n_u}
            for uc, ulbl in USES_LABELS.items():
                row[ulbl] = sum(1 for tk in tokens_list if uc in tk)
            u_rows.append(row)
    if u_rows:
        t4_cur_uses_crosstab = pd.DataFrame(u_rows).sort_values("Responding Owners (N)", ascending=False).reset_index(drop=True)
    else:
        t4_cur_uses_crosstab = pd.DataFrame(columns=["Tree Species", "Responding Owners (N)", *USES_LABELS.values()])

    # Table 5A: Most Helpful Species
    mh_sp = get_col_chr(elig_df, "most_helpful_species").dropna()
    if len(mh_sp) > 0:
        counts = mh_sp.value_counts()
        t5_most_helpful = pd.DataFrame(
            [
                {
                    "Most Helpful Species": SPECIES_16_LABELS.get(sp, sp),
                    "Households (N)": int(cnt),
                    "Share of Eligible HH (%)": safe_rate(int(cnt), n_elig),
                }
                for sp, cnt in counts.items()
            ]
        )
    else:
        t5_most_helpful = pd.DataFrame(columns=["Most Helpful Species", "Households (N)", "Share of Eligible HH (%)"])

    # Table 5B: Reasons Most Helpful
    t5_why_helpful = count_multiselect(
        get_col_chr(elig_df, "why_most_helpful"),
        WHY_HELPFUL_LABELS,
        denom_n=n_elig,
        item_col="Reason Most Helpful",
        sample_col="Share of Households (%)",
    )[["Reason Most Helpful", "Households (N)", "Share of Households (%)", "Share of Total Mentions (%)"]]

    # Table 6: Farm Planting Locations
    t6_planting_loc = count_multiselect(
        get_col_chr(elig_df, "planting_location"),
        PLANTING_LOC_LABELS,
        denom_n=n_elig,
        item_col="Planting Location",
        sample_col="Share of Households (%)",
    )[["Planting Location", "Households (N)", "Share of Households (%)", "Share of Total Mentions (%)"]]

    # Table 7: Available Planting Space & 3-Year Capacity
    t7_rows = []
    for code, lbl in SPACE_AVAIL_LABELS.items():
        sub = elig_df[avail_space == code]
        n_c = len(sub)
        t7_rows.append(
            {
                "Available Planting Space": lbl,
                "Households (N)": n_c,
                "Share (%)": safe_rate(n_c, n_elig),
                "Mean 3-Yr Capacity (Trees)": safe_mean(sub["max_add_cap_num"], 1) if n_c else np.nan,
                "Median 3-Yr Capacity (Trees)": safe_median(sub["max_add_cap_num"], 1) if n_c else np.nan,
                "Total 3-Yr Capacity (Sum)": safe_sum(sub["max_add_cap_num"]) if n_c else 0.0,
            }
        )
    t7_space_cap = pd.DataFrame(t7_rows)

    tot_stock_fmt = _fmt_int(safe_sum(elig_df["cur_trees_total"])) if n_elig else "0"
    return SectionReport(
        sheet_name="Sec 5 Current Trees",
        banner_title="Section 5: Current Trees, Varieties, Uses & 3-Year Planting Capacity",
        banner_sub=f"Eligible HHs: N = {n_elig} | Tree Owners: n = {n_tree_owners} | Total Existing Stock: {tot_stock_fmt} trees",
        tables=[
            TableSpec("TABLE 1: SECTION 5 CURRENT TREES & AGROFORESTRY BASELINE KPIs", t1_cur_kpi, False),
            TableSpec("TABLE 2: EXISTING TREE INVENTORY ACROSS ALL 16 SPECIES", t2_cur_species, True),
            TableSpec("TABLE 3: CURRENT VARIETY MIX (IMPROVED/GRAFTED VS LOCAL) FOR FRUIT & COFFEE", t3_cur_varieties, False),
            TableSpec("TABLE 4: CURRENT TREE USES & BENEFITS BY SPECIES (MENTION COUNTS)", t4_cur_uses_crosstab, False),
            TableSpec("TABLE 5A: MOST HELPFUL EXISTING TREE SPECIES", t5_most_helpful, False),
            TableSpec("TABLE 5B: REASONS WHY SPECIES WAS MOST HELPFUL", t5_why_helpful, False),
            TableSpec("TABLE 6: FARM PLANTING LOCATIONS / NICHES USED", t6_planting_loc, False),
            TableSpec("TABLE 7: AVAILABLE 3-YEAR PLANTING SPACE & REALISTIC FARM CAPACITY", t7_space_cap, False),
        ],
    )


# ---------------------------------------------------------------------------
# TAB 5: Section 6 — Past Seedling Planting, Sourcing, Prices & NGO Presence
# ---------------------------------------------------------------------------
def build_tab5_past_planting(data: ProcessedSurveyData) -> SectionReport:
    elig_df = data.elig_df
    n_elig = len(elig_df)
    planters_df = elig_df[elig_df["planted_ly_flag"]] if n_elig else elig_df
    n_planters = len(planters_df)
    non_planters_df = elig_df[~elig_df["planted_ly_flag"]] if n_elig else elig_df

    tot_planted = safe_sum(planters_df["tot_seedlings_ly"]) if n_planters else 0.0
    tot_surv = safe_sum(planters_df["past_survived_num"]) if n_planters else 0.0
    tot_paid = safe_sum(planters_df["tot_paid_ly"]) if n_planters else 0.0
    tot_spent = safe_sum(planters_df["tot_spent_ly_etb"]) if n_planters else 0.0
    n_unmet = int(elig_df["unmet_demand_flag"].sum()) if n_elig else 0

    t1_past_kpi = pd.DataFrame(
        {
            "Past Season Indicator (Last Rainy Season)": [
                "Eligible Households (N)",
                "Planted Any Seedlings Last Year (N)",
                "Past-Year Planting Rate (%)",
                "Did Not Plant, But Wanted to Plant (N)",
                "Had Unmet Seedling Demand Last Year (N)",
                "Unmet Demand Prevalence (% of Eligible HHs)",
                "Total Seedlings Obtained & Planted (Sum)",
                "Mean Seedlings Planted per Planter",
                "Median Seedlings Planted per Planter",
                "Total Seedlings Still Alive Today (Sum)",
                "Aggregate Weighted Survival Rate (%)",
                "Mean Household-Level Survival Rate (%)",
                "Planters Who Paid Cash for >= 1 Species (%)",
                "Planters Who Received Free Seedlings for >= 1 Species (%)",
                "Total Cash Seedlings Purchased (Sum)",
                "Total Cash Spent on Seedlings Last Year (ETB)",
                "Mean Cash Spent per Paying Household (ETB)",
            ],
            "Value": [
                _fmt_int(n_elig),
                _fmt_int(n_planters),
                _fmt_pct(n_planters, n_elig, 1),
                _fmt_int(non_planters_df["wanted_ly_flag"].sum() if len(non_planters_df) else 0),
                _fmt_int(n_unmet),
                _fmt_pct(n_unmet, n_elig, 1),
                _fmt_int(tot_planted),
                _fmt_val(safe_mean(planters_df["tot_seedlings_ly"], 1), 1) if n_planters else "N/A",
                _fmt_val(safe_median(planters_df["tot_seedlings_ly"], 1), 1) if n_planters else "N/A",
                _fmt_int(tot_surv),
                _fmt_pct(tot_surv, tot_planted, 1),
                _fmt_pct(safe_mean(planters_df["past_surv_rate"], 4), 1.0, 1) if n_planters else "N/A",
                _fmt_pct(planters_df["any_paid_ly_flag"].sum() if n_planters else 0, n_planters, 1),
                _fmt_pct(planters_df["any_free_ly_flag"].sum() if n_planters else 0, n_planters, 1),
                _fmt_int(tot_paid),
                _fmt_int(tot_spent),
                _fmt_val(safe_mean(planters_df.loc[planters_df["any_paid_ly_flag"], "tot_spent_ly_etb"], 1), 1)
                if n_planters
                else "N/A",
            ],
        }
    )

    # Table 2: Past Year Planting, Payment & Prices Paid by Species
    sp_planted_col = get_col_chr(planters_df, "species_planted_last_year")
    p_rows = []
    for sp in SPECIES_16_CODES:
        sel_sp = has_token(sp_planted_col, sp) if n_planters else pd.Series(dtype=bool)
        qty_sp = get_col_num_na(planters_df, f"past_qty_{sp}")
        pay_sp = get_col_chr(planters_df, f"past_pay_{sp}")
        paid_q = get_col_num_na(planters_df, f"past_paid_qty_{sp}")
        prc_sp = get_col_num_na(planters_df, f"price_{sp}")

        eff_paid_q = np.where(
            pay_sp == "all_paid",
            qty_sp.fillna(0.0),
            np.where(pay_sp == "some_paid", paid_q.fillna(0.0), 0.0),
        )
        eff_paid_q = np.where(sel_sp, eff_paid_q, 0.0)

        valid_qty = qty_sp[sel_sp & qty_sp.notna()]
        valid_prc = prc_sp[sel_sp & pay_sp.isin(["all_paid", "some_paid"]) & prc_sp.notna()]
        tot_q = safe_sum(valid_qty)
        tot_pq = float(np.nansum(eff_paid_q)) if n_planters else 0.0
        n_sel = int(sel_sp.sum()) if n_planters else 0

        p_rows.append(
            {
                "Tree Species": SPECIES_16_LABELS[sp],
                "Planters (N)": n_sel,
                "Share of Planters (%)": safe_rate(n_sel, max(1, n_planters)),
                "Total Planted (Sum)": tot_q,
                "Mean Qty per Planter": safe_mean(valid_qty, 1),
                "Paid Qty (Sum)": tot_pq,
                "Paid Share of Qty (%)": safe_rate(tot_pq, tot_q),
                "Payers (N)": int(len(valid_prc)),
                "Mean Price Paid (ETB)": safe_mean(valid_prc, 2),
                "Median Price Paid (ETB)": safe_median(valid_prc, 2),
                "Min Price (ETB)": safe_min(valid_prc, 2),
                "Max Price (ETB)": safe_max(valid_prc, 2),
            }
        )
    t2_body = pd.DataFrame(p_rows).sort_values(
        by=["Planters (N)", "Total Planted (Sum)"], ascending=[False, False]
    )
    t2_tot = pd.DataFrame(
        [
            {
                "Tree Species": "ALL 16 SPECIES COMBINED",
                "Planters (N)": n_planters,
                "Share of Planters (%)": safe_rate(n_planters, n_elig),
                "Total Planted (Sum)": tot_planted,
                "Mean Qty per Planter": safe_mean(planters_df["tot_seedlings_ly"], 1) if n_planters else np.nan,
                "Paid Qty (Sum)": tot_paid,
                "Paid Share of Qty (%)": safe_rate(tot_paid, tot_planted),
                "Payers (N)": int(planters_df["any_paid_ly_flag"].sum()) if n_planters else 0,
                "Mean Price Paid (ETB)": round(tot_spent / tot_paid, 2) if tot_paid > 0 else np.nan,
                "Median Price Paid (ETB)": np.nan,
                "Min Price (ETB)": np.nan,
                "Max Price (ETB)": np.nan,
            }
        ]
    )
    t2_past_species = pd.concat([t2_body, t2_tot], ignore_index=True)

    # Table 3: Seedling Sources Used Last Year
    src_rows = []
    tot_src_mentions = 0
    for sc, slbl in SEED_SOURCE_LABELS.items():
        row_has = pd.Series(False, index=planters_df.index) if n_planters else pd.Series(dtype=bool)
        mentions = 0
        if n_planters:
            for sp in SPECIES_16_CODES:
                s_vec = get_col_chr(planters_df, f"past_src_{sp}")
                hit = has_token(s_vec, sc)
                row_has = row_has | hit
                mentions += int(hit.sum())
        tot_src_mentions += mentions
        src_rows.append(
            {
                "Seedling Source": slbl,
                "Unique Planter HHs Using (N)": int(row_has.sum()) if n_planters else 0,
                "Share of Planter HHs (%)": safe_rate(int(row_has.sum()), max(1, n_planters)) if n_planters else 0.0,
                "Species-Source Mentions (N)": mentions,
            }
        )
    denom_src_m = max(1, tot_src_mentions)
    for r in src_rows:
        r["Share of Source Mentions (%)"] = safe_rate(r["Species-Source Mentions (N)"], denom_src_m)
    t3_past_sources = pd.DataFrame(src_rows).sort_values(
        by=["Unique Planter HHs Using (N)", "Species-Source Mentions (N)"], ascending=[False, False]
    ).reset_index(drop=True)

    # Table 4: Mortality Reasons
    mort_col = get_col_chr(planters_df, "past_mortality_reasons")
    n_mort_resp = int(mort_col.notna().sum()) if n_planters else 0
    t4_past_mortality = count_multiselect(
        mort_col,
        MORTALITY_LABELS,
        denom_n=max(1, n_mort_resp),
        item_col="Mortality Reason",
        sample_col="Share of Reporting HHs (%)",
    )[["Mortality Reason", "Households (N)", "Share of Reporting HHs (%)", "Share of Total Mentions (%)"]]

    # Table 5A & 5B: Missing Species & Limitations
    missing_sp_ext = {**SPECIES_16_LABELS, "none": "None (general land/labor/other constraint)"}
    t5a_missing_species = count_multiselect(
        get_col_chr(elig_df, "missing_species"),
        missing_sp_ext,
        denom_n=max(1, n_unmet),
        item_col="Desired Species Unavailable / Insufficient",
        sample_col="Share of Unmet-Demand HHs (%)",
    )[["Desired Species Unavailable / Insufficient", "Households (N)", "Share of Unmet-Demand HHs (%)", "Share of Total Mentions (%)"]]

    t5b_limitations = count_multiselect(
        get_col_chr(elig_df, "limitations_faced_last_year"),
        LIMITATIONS_LABELS,
        denom_n=max(1, n_unmet),
        item_col="Limitation Faced Last Year",
        sample_col="Share of Unmet-Demand HHs (%)",
    )[["Limitation Faced Last Year", "Households (N)", "Share of Unmet-Demand HHs (%)", "Share of Total Mentions (%)"]]

    # Table 6A & 6B: NGO Presence
    ngo_keb = get_col_chr(elig_df, "ngo_present_kebele")
    rec_free = get_col_chr(elig_df, "received_free_ngo_last_year")
    exp_free = get_col_chr(elig_df, "expect_free_next_year")
    t6a_ngo_presence = pd.DataFrame(
        {
            "NGO / Gov Program Indicator": [
                "NGO / Gov / World Bank distributing free/subsidized seedlings in Kebele — Yes (%)",
                "NGO / Gov distributing in Kebele — No (%)",
                "NGO / Gov distributing in Kebele — Do Not Know (%)",
                "HH Personally Received Free NGO/Gov Seedlings Last Year (% of Eligible HHs)",
                "Expects Free NGO/Gov Seedlings Next Rainy Season — Yes (%)",
                "Expects Free NGO/Gov Seedlings Next Rainy Season — No (%)",
                "Expects Free NGO/Gov Seedlings Next Rainy Season — Do Not Know (%)",
                "Mean Additional Seedlings Wanted Last Year (among Unmet Demand HHs)",
            ],
            "Value": [
                _fmt_pct((ngo_keb == "1").sum(), n_elig, 1),
                _fmt_pct((ngo_keb == "0").sum(), n_elig, 1),
                _fmt_pct((ngo_keb == "dk").sum(), n_elig, 1),
                _fmt_pct((rec_free == "1").sum(), n_elig, 1),
                _fmt_pct((exp_free == "1").sum(), n_elig, 1),
                _fmt_pct((exp_free == "0").sum(), n_elig, 1),
                _fmt_pct((exp_free == "dk").sum(), n_elig, 1),
                _fmt_val(safe_mean(elig_df["add_seedlings_wanted_num"], 1), 1) if n_elig else "N/A",
            ],
        }
    )

    n_ngo_keb = int((ngo_keb == "1").sum())
    t6b_ngo_orgs = count_multiselect(
        get_col_chr(elig_df, "ngo_names"),
        NGO_LABELS,
        denom_n=max(1, n_ngo_keb),
        item_col="Organization / Program Active in Kebele",
        sample_col="Share Where NGO Present (%)",
    )[["Organization / Program Active in Kebele", "Households (N)", "Share Where NGO Present (%)", "Share of Total Mentions (%)"]]

    return SectionReport(
        sheet_name="Sec 6 Past Planting",
        banner_title="Section 6: Past Seedling Planting, Sourcing, Mortality, Unmet Demand & NGOs",
        banner_sub=(
            f"Eligible HHs: N = {n_elig} | Planters Last Year: n = {n_planters} "
            f"({_fmt_pct(n_planters, n_elig, 1)}) | Total Planted: {_fmt_int(tot_planted)}"
        ),
        tables=[
            TableSpec("TABLE 1: SECTION 6 PAST PLANTING, SURVIVAL & SPENDING KPI OVERVIEW", t1_past_kpi, False),
            TableSpec("TABLE 2: PAST-YEAR PLANTING VOLUME, PAYMENT SHARE & PRICES PAID BY SPECIES", t2_past_species, True),
            TableSpec("TABLE 3: SEEDLING SOURCES USED LAST RAINY SEASON", t3_past_sources, False),
            TableSpec("TABLE 4: MAIN REASONS FOR PAST-YEAR SEEDLING MORTALITY", t4_past_mortality, False),
            TableSpec("TABLE 5A: MISSING / INSUFFICIENT TREE SPECIES LAST YEAR (UNMET DEMAND)", t5a_missing_species, False),
            TableSpec("TABLE 5B: SUPPLY & DEMAND LIMITATIONS FACED LAST YEAR", t5b_limitations, False),
            TableSpec("TABLE 6A: NGO & GOVERNMENT FREE SEEDLING PRESENCE & EXPECTATIONS", t6a_ngo_presence, False),
            TableSpec("TABLE 6B: ORGANIZATIONS DISTRIBUTING SEEDLINGS IN KEBELE", t6b_ngo_orgs, False),
        ],
    )


# ---------------------------------------------------------------------------
# TAB 6: Section 7 — Tree-Planting Constraints, Extension & Support Needs
# ---------------------------------------------------------------------------
def build_tab6_constraints_ext(data: ProcessedSurveyData) -> SectionReport:
    elig_df = data.elig_df
    n_elig = len(elig_df)

    n_da = int(elig_df["has_da_flag"].sum()) if n_elig else 0
    da_freq = get_col_chr(elig_df, "da_freq")
    n_da_wk_biwk = int((elig_df["has_da_flag"] & da_freq.isin(["weekly", "biweekly"])).sum()) if n_elig else 0
    walk = elig_df["nursery_walk_num"] if n_elig else pd.Series(dtype=float)
    n_walk_valid = int(walk.notna().sum())

    t1_ext_kpi = pd.DataFrame(
        {
            "Extension & Access Indicator": [
                "Eligible Households (N)",
                "Development Agent (DA) Present in Kebele (N)",
                "DA Presence Rate (%)",
                "Visited Weekly or Bi-Weekly by DA (% of DA Present)",
                "Mean Walk Time to Nearest Nursery / Market (Minutes)",
                "Median Walk Time to Nearest Nursery / Market (Minutes)",
                "Walk Time Range (Min – Max Minutes)",
                "Nursery Within 30 Minutes Walk (%)",
                "Nursery > 60 Minutes Walk (%)",
            ],
            "Value": [
                _fmt_int(n_elig),
                _fmt_int(n_da),
                _fmt_pct(n_da, n_elig, 1),
                _fmt_pct(n_da_wk_biwk, max(1, n_da), 1) if n_da else "0.0%",
                _fmt_val(safe_mean(walk, 1), 1) if n_walk_valid else "N/A",
                _fmt_val(safe_median(walk, 1), 1) if n_walk_valid else "N/A",
                _fmt_range(safe_min(walk, 0), safe_max(walk, 0), 0) if n_walk_valid else "N/A",
                _fmt_pct((walk <= 30).sum(), n_walk_valid, 1) if n_walk_valid else "N/A",
                _fmt_pct((walk > 60).sum(), n_walk_valid, 1) if n_walk_valid else "N/A",
            ],
        }
    )

    t2_constraints = count_multiselect(
        get_col_chr(elig_df, "constraints"),
        CONSTRAINTS_LABELS,
        denom_n=n_elig,
        item_col="Tree-Planting Constraint",
        sample_col="Share of Households (%)",
    )[["Tree-Planting Constraint", "Households (N)", "Share of Households (%)", "Share of Total Mentions (%)"]]

    t3_support = count_multiselect(
        get_col_chr(elig_df, "support_need"),
        SUPPORT_NEED_LABELS,
        denom_n=n_elig,
        item_col="Priority Support Need",
        sample_col="Share of Households (%)",
    )[["Priority Support Need", "Households (N)", "Share of Households (%)", "Share of Total Mentions (%)"]]

    # Table 4: DA Visit Frequency
    da_sub_freq = da_freq[elig_df["has_da_flag"]] if n_elig else pd.Series(dtype=object)
    n_has_da = max(1, n_da)
    t4_da_freq = pd.DataFrame(
        [
            {
                "DA Visit Frequency": lbl,
                "Households (N)": int((da_sub_freq == code).sum()),
                "Share of DA-Served HHs (%)": safe_rate(int((da_sub_freq == code).sum()), n_has_da),
                "Share of All Eligible HHs (%)": safe_rate(int((da_sub_freq == code).sum()), n_elig),
            }
            for code, lbl in DA_FREQ_LABELS.items()
        ]
    )

    t5_knowledge = count_multiselect(
        get_col_chr(elig_df, "knowledge_src"),
        KNOWLEDGE_SRC_LABELS,
        denom_n=n_elig,
        item_col="Knowledge / Advice Source",
        sample_col="Share of Households (%)",
    )[["Knowledge / Advice Source", "Households (N)", "Share of Households (%)", "Share of Total Mentions (%)"]]

    # Table 6: Extension & Nursery Distance by Woreda
    if n_elig > 0:
        w_rows = []
        for w, grp in elig_df.groupby("woreda_label", dropna=False):
            n_g = len(grp)
            dfreq_g = get_col_chr(grp, "da_freq")
            w_rows.append(
                {
                    "Woreda": w,
                    "Households (N)": n_g,
                    "DA Present (%)": safe_rate(int(grp["has_da_flag"].sum()), n_g),
                    "Weekly/Biweekly DA (%)": safe_rate(int((grp["has_da_flag"] & dfreq_g.isin(["weekly", "biweekly"])).sum()), n_g),
                    "Mean Walk Time (min)": safe_mean(grp["nursery_walk_num"], 1),
                    "Median Walk Time (min)": safe_median(grp["nursery_walk_num"], 1),
                    "Max Walk Time (min)": safe_max(grp["nursery_walk_num"], 0),
                }
            )
        t6_body = pd.DataFrame(w_rows).sort_values(by=["Households (N)", "Woreda"], ascending=[False, True])
    else:
        t6_body = pd.DataFrame(
            columns=["Woreda", "Households (N)", "DA Present (%)", "Weekly/Biweekly DA (%)", "Mean Walk Time (min)", "Median Walk Time (min)", "Max Walk Time (min)"]
        )

    t6_tot = pd.DataFrame(
        [
            {
                "Woreda": "Overall Total",
                "Households (N)": n_elig,
                "DA Present (%)": safe_rate(n_da, n_elig),
                "Weekly/Biweekly DA (%)": safe_rate(n_da_wk_biwk, n_elig),
                "Mean Walk Time (min)": safe_mean(walk, 1) if n_walk_valid else np.nan,
                "Median Walk Time (min)": safe_median(walk, 1) if n_walk_valid else np.nan,
                "Max Walk Time (min)": safe_max(walk, 0) if n_walk_valid else np.nan,
            }
        ]
    )
    t6_ext_woreda = _append_total_row(t6_body, t6_tot)

    return SectionReport(
        sheet_name="Sec 7 Constraints & Ext",
        banner_title="Section 7: Tree-Planting Constraints, Extension & Support Needs",
        banner_sub=(
            f"Eligible HHs: N = {n_elig} | DA Present: {_fmt_pct(n_da, n_elig, 1)} "
            f"| Mean Nursery Walk: {_fmt_val(safe_mean(walk, 1), 1) if n_walk_valid else 'N/A'} min"
        ),
        tables=[
            TableSpec("TABLE 1: SECTION 7 EXTENSION & NURSERY ACCESS KPI SUMMARY", t1_ext_kpi, False),
            TableSpec("TABLE 2: MAIN TREE-PLANTING CONSTRAINTS (MULTIPLE RESPONSE)", t2_constraints, False),
            TableSpec("TABLE 3: PRIORITY FARMER SUPPORT NEEDS (MULTIPLE RESPONSE)", t3_support, False),
            TableSpec("TABLE 4: DEVELOPMENT AGENT (DA) VISIT FREQUENCY", t4_da_freq, False),
            TableSpec("TABLE 5: SOURCES OF TREE-PLANTING KNOWLEDGE & ADVICE", t5_knowledge, False),
            TableSpec("TABLE 6: NURSERY WALK DISTANCE & EXTENSION ACCESS BY WOREDA", t6_ext_woreda, True),
        ],
    )


# ---------------------------------------------------------------------------
# TAB 7: Section 8 — Species Preference Ranking & Intended Uses
# ---------------------------------------------------------------------------
def build_tab7_preference_ranking(data: ProcessedSurveyData) -> SectionReport:
    elig_df = data.elig_df
    n_elig = len(elig_df)

    lb_rows = []
    tier_rows = []
    for sp in RANK_SPECIES_CODES:
        rk_vec = get_col_num_na(elig_df, f"sp_{sp}_rank")
        valid = rk_vec[rk_vec.notna() & (rk_vec >= 1)]
        n_rk = len(valid)
        borda_pts = int(np.sum(17 - np.minimum(16, valid))) if n_rk > 0 else 0
        lb_rows.append(
            {
                "Tree Species": RANK_SPECIES_LABELS[sp],
                "Ranked (N)": n_rk,
                "Mean Rank (1=Best)": safe_mean(valid, 2),
                "Median Rank": safe_median(valid, 1),
                "Top-1 Choice (N)": int((valid == 1).sum()),
                "Top-1 Share (%)": safe_rate(int((valid == 1).sum()), n_elig),
                "Top-3 Choice (N)": int((valid <= 3).sum()),
                "Top-3 Share (%)": safe_rate(int((valid <= 3).sum()), n_elig),
                "Top-5 Choice (N)": int((valid <= 5).sum()),
                "Top-5 Share (%)": safe_rate(int((valid <= 5).sum()), n_elig),
                "Borda Score": borda_pts,
            }
        )
        tier_rows.append(
            {
                "Tree Species": RANK_SPECIES_LABELS[sp],
                "Ranked (N)": n_rk,
                "Rank 1 (N)": int((valid == 1).sum()),
                "Rank 2–3 (N)": int(((valid >= 2) & (valid <= 3)).sum()),
                "Rank 4–6 (N)": int(((valid >= 4) & (valid <= 6)).sum()),
                "Rank 7–10 (N)": int(((valid >= 7) & (valid <= 10)).sum()),
                "Rank 11–16 (N)": int((valid >= 11).sum()),
                "Mean Rank": safe_mean(valid, 2),
            }
        )

    t1_lb = pd.DataFrame(lb_rows).sort_values(
        by=["Mean Rank (1=Best)", "Top-3 Choice (N)"], ascending=[True, False], na_position="last"
    ).reset_index(drop=True)
    t1_lb.insert(
        0,
        "Overall Priority",
        [i + 1 if pd.notna(r) else pd.NA for i, r in enumerate(t1_lb["Mean Rank (1=Best)"])],
    )

    t2_rank_tiers = pd.DataFrame(tier_rows).sort_values(
        by=["Mean Rank"], ascending=[True], na_position="last"
    ).reset_index(drop=True)

    # Table 3: Intended Uses Cross-Tab
    u_rows = []
    for sp in RANK_SPECIES_CODES:
        u_vec = get_col_chr(elig_df, f"sp_{sp}_uses").dropna()
        n_u = len(u_vec)
        if n_u > 0:
            tokens_list = [set(str(s).split()) for s in u_vec]
            row = {"Tree Species": RANK_SPECIES_LABELS[sp], "Responses (N)": n_u}
            for uc, ulbl in USES_LABELS.items():
                row[ulbl] = sum(1 for tk in tokens_list if uc in tk)
            u_rows.append(row)
    t3_rank_uses = (
        pd.DataFrame(u_rows)
        if u_rows
        else pd.DataFrame(columns=["Tree Species", "Responses (N)", *USES_LABELS.values()])
    )

    # Table 4: Popular Local "Other" Species Nominated
    oth1_name = get_col_chr(elig_df, "rank_other1_name")
    oth1_rank = get_col_num_na(elig_df, "sp_other1_rank")
    oth2_name = get_col_chr(elig_df, "rank_other2_name")
    oth2_rank = get_col_num_na(elig_df, "sp_other2_rank")
    oth_df = pd.concat(
        [
            pd.DataFrame({"Name": oth1_name, "Rank": oth1_rank}).dropna(subset=["Name"]),
            pd.DataFrame({"Name": oth2_name, "Rank": oth2_rank}).dropna(subset=["Name"]),
        ],
        ignore_index=True,
    )
    if len(oth_df) > 0:
        oth_df["Name_Clean"] = oth_df["Name"].astype(str).str.strip().str.title()
        o_rows = []
        for nm, grp in oth_df.groupby("Name_Clean"):
            o_rows.append(
                {
                    "Nominated Local Species": nm,
                    "Nominations (N)": len(grp),
                    "Mean Assigned Rank": safe_mean(grp["Rank"], 2),
                    "Best Rank Given": safe_min(grp["Rank"], 0),
                }
            )
        t4_other_nominated = pd.DataFrame(o_rows).sort_values(
            by=["Nominations (N)", "Mean Assigned Rank"], ascending=[False, True], na_position="last"
        ).reset_index(drop=True)
    else:
        t4_other_nominated = pd.DataFrame(
            columns=["Nominated Local Species", "Nominations (N)", "Mean Assigned Rank", "Best Rank Given"]
        )

    # Table 5: Species Preference Summary by Woreda
    if n_elig > 0:
        w_rows = []
        for w, grp in elig_df.groupby("woreda_label", dropna=False):
            r1 = get_col_chr(grp, "rank_1_species").dropna()
            if len(r1) == 0:
                top_choice = "N/A"
            else:
                top_c = r1.value_counts().index[0]
                top_choice = RANK_SPECIES_LABELS.get(top_c, top_c)
            w_rows.append(
                {
                    "Woreda": w,
                    "Households (N)": len(grp),
                    "Most Frequent #1 Choice": top_choice,
                    "Mean Rank: Coffee": safe_mean(get_col_num_na(grp, "sp_coffee_rank"), 2),
                    "Mean Rank: Papaya": safe_mean(get_col_num_na(grp, "sp_papaya_rank"), 2),
                    "Mean Rank: Cypress": safe_mean(get_col_num_na(grp, "sp_cypress_rank"), 2),
                    "Mean Rank: Wanza": safe_mean(get_col_num_na(grp, "sp_wanza_rank"), 2),
                    "Mean Rank: Grevillea": safe_mean(get_col_num_na(grp, "sp_grevillea_rank"), 2),
                    "Mean Rank: Albizia": safe_mean(get_col_num_na(grp, "sp_albizia_rank"), 2),
                }
            )
        t5_rank_woreda = pd.DataFrame(w_rows).sort_values(
            by=["Households (N)", "Woreda"], ascending=[False, True]
        ).reset_index(drop=True)
    else:
        t5_rank_woreda = pd.DataFrame(
            columns=[
                "Woreda",
                "Households (N)",
                "Most Frequent #1 Choice",
                "Mean Rank: Coffee",
                "Mean Rank: Papaya",
                "Mean Rank: Cypress",
                "Mean Rank: Wanza",
                "Mean Rank: Grevillea",
                "Mean Rank: Albizia",
            ]
        )

    return SectionReport(
        sheet_name="Sec 8 Preference Ranking",
        banner_title="Section 8: Species Preference Ranking & Intended Uses",
        banner_sub=f"Eligible HHs: N = {n_elig} | 14 Standard Species + Local Other Nominations (Rank 1 = Highest Priority)",
        tables=[
            TableSpec("TABLE 1: SECTION 8 SPECIES PREFERENCE RANKING LEADERBOARD (1 = MOST PREFERRED)", t1_lb, False),
            TableSpec("TABLE 2: SPECIES RANK-TIER DISTRIBUTION MATRIX", t2_rank_tiers, False),
            TableSpec("TABLE 3: INTENDED USES & BENEFITS BY RANKED SPECIES (MENTION COUNTS)", t3_rank_uses, False),
            TableSpec("TABLE 4: POPULAR LOCAL 'OTHER' SPECIES NOMINATED BY FARMERS", t4_other_nominated, False),
            TableSpec("TABLE 5: SPECIES PREFERENCE & KEY MEAN RANKS BY WOREDA", t5_rank_woreda, False),
        ],
    )


# ---------------------------------------------------------------------------
# TAB 8: Section 9 — Future Demand, WTP, Price Sensitivity & Additionality
# ---------------------------------------------------------------------------
def build_tab8_future_demand(data: ProcessedSurveyData) -> SectionReport:
    elig_df = data.elig_df
    n_elig = len(elig_df)
    buyers_df = elig_df[elig_df["is_cash_buyer"]] if n_elig else elig_df
    n_buyers = len(buyers_df)

    tot_yr1_spec = safe_sum(elig_df["yr1_species_sum"]) if n_elig else 0.0
    tot_yr1_eff = safe_sum(elig_df["eff_buy_yr1"]) if n_elig else 0.0
    tot_yr1_free = safe_sum(elig_df["free_yr1_num"]) if n_elig else 0.0
    tot_yr1_inc = safe_sum(elig_df["net_inc_yr1"]) if n_elig else 0.0
    tot_y2_y3 = safe_sum(elig_df["y2_y3_total_num"]) if n_elig else 0.0
    tot_3yr_eff = safe_sum(elig_df["tot_3yr_buy"]) if n_elig else 0.0
    tot_3yr_inc = safe_sum(elig_df["net_inc_3yr"]) if n_elig else 0.0
    tot_budget = safe_sum(elig_df["eff_budget_yr1"]) if n_elig else 0.0

    t1_demand_kpi = pd.DataFrame(
        {
            "Commercial Demand & WTP Indicator": [
                "Eligible Households (N)",
                "Willing to Buy Seedlings with Cash Next Season (yes_pay) (N)",
                "Commercial Cash Participation Rate (%)",
                "Only Take Seedlings if Given for Free (only_free) (N)",
                "Would Not Buy / Not Interested (no) (N)",
                "Year-1 Total Planned Buy (Unadjusted Species Sum)",
                "Year-1 Realistic Effective Planned Buy (Post-Budget Check)",
                "Mean Year-1 Realistic Buy per Eligible HH",
                "Mean Year-1 Realistic Buy per Cash Buyer",
                "Year-1 Total Estimated Cash Budget (ETB)",
                "Mean Year-1 Budget per Cash Buyer (ETB)",
                "Year-1 Planned Free-Only Seedlings Requested (Sum)",
                "Year-1 Net Incremental Commercial Seedlings (Additionality)",
                "Year-1 Additionality Ratio (Net Incremental / Realistic Buy %)",
                "Years 2–3 Combined Planned Cash Buy (Sum)",
                "Cumulative 3-Year Realistic Cash Buy (Years 1–3 Sum)",
                "Cumulative 3-Year Net Incremental Seedlings (Years 1–3 Sum)",
            ],
            "Value": [
                _fmt_int(n_elig),
                _fmt_int(n_buyers),
                _fmt_pct(n_buyers, n_elig, 1),
                _fmt_int((elig_df["wtp_clean"] == "only_free").sum()) if n_elig else "0",
                _fmt_int((elig_df["wtp_clean"] == "no").sum()) if n_elig else "0",
                _fmt_int(tot_yr1_spec),
                _fmt_int(tot_yr1_eff),
                _fmt_val(safe_mean(elig_df["eff_buy_yr1"], 1), 1) if n_elig else "N/A",
                _fmt_val(safe_mean(buyers_df["eff_buy_yr1"], 1), 1) if n_buyers else "N/A",
                _fmt_int(tot_budget),
                _fmt_val(safe_mean(buyers_df["eff_budget_yr1"], 1), 1) if n_buyers else "N/A",
                _fmt_int(tot_yr1_free),
                _fmt_int(tot_yr1_inc),
                _fmt_pct(tot_yr1_inc, tot_yr1_eff, 1) if tot_yr1_eff > 0 else "N/A",
                _fmt_int(tot_y2_y3),
                _fmt_int(tot_3yr_eff),
                _fmt_int(tot_3yr_inc),
            ],
        }
    )

    # Table 2: Species-Level Commercial Demand, +20% Price Sensitivity & Max WTP
    demand_sp_list = [s for s in SPECIES_16_CODES if s != "other"] + ["other1", "other2"]
    demand_sp_labels = {
        **{s: SPECIES_16_SHORT[s] for s in SPECIES_16_CODES if s != "other"},
        "other1": "Other Species 1",
        "other2": "Other Species 2",
    }

    int_sp_col = get_col_chr(buyers_df, "interested_species") if n_buyers else pd.Series(dtype=object)
    d_rows = []
    for sp in demand_sp_list:
        base_p = SPECIES_BASE_PRICES[sp]
        p20_p = round(base_p * 1.2, 1)
        q_base = get_col_num_na(buyers_df, f"sp_{sp}_qty")
        q_p20 = get_col_num_na(buyers_df, f"sp_{sp}_qty_plus20")
        max_p = get_col_num_na(buyers_df, f"sp_{sp}_max_price")

        if n_buyers > 0:
            if sp in ("other1", "other2"):
                sel_flag = get_col_chr(buyers_df, f"sp_{sp}_name").notna() & q_base.notna() & (q_base > 0)
            else:
                sel_flag = has_token(int_sp_col, sp)
        else:
            sel_flag = pd.Series(dtype=bool)

        qb_valid = q_base[sel_flag & q_base.notna()] if n_buyers else pd.Series(dtype=float)
        qp_valid = q_p20[sel_flag & q_p20.notna()] if n_buyers else pd.Series(dtype=float)
        mp_valid = max_p[sel_flag & max_p.notna()] if n_buyers else pd.Series(dtype=float)

        sum_qb = safe_sum(qb_valid)
        sum_qp = safe_sum(qp_valid)
        retention = safe_rate(sum_qp, sum_qb)
        arc_elast = round(((sum_qp - sum_qb) / sum_qb) / 0.20, 2) if sum_qb > 0 else np.nan
        n_int = int(sel_flag.sum()) if n_buyers else 0

        d_rows.append(
            {
                "Tree Species": demand_sp_labels[sp],
                "Base Price (ETB)": base_p,
                "+20% Price (ETB)": p20_p,
                "Interested Buyers (N)": n_int,
                "Share of Cash Buyers (%)": safe_rate(n_int, max(1, n_buyers)),
                "Total Qty at Base (Sum)": sum_qb,
                "Mean Qty per Buyer": safe_mean(qb_valid, 1),
                "Total Qty at +20% (Sum)": sum_qp,
                "Qty Retention at +20% (%)": retention,
                "Implied Price Elasticity": arc_elast,
                "Mean Max WTP (ETB)": safe_mean(mp_valid, 2),
                "Median Max WTP (ETB)": safe_median(mp_valid, 2),
                "Max WTP Range High (ETB)": safe_max(mp_valid, 2),
                "Revenue Potential Base (ETB)": round(sum_qb * base_p, 0),
            }
        )

    t2_body = pd.DataFrame(d_rows).sort_values(
        by=["Total Qty at Base (Sum)", "Interested Buyers (N)"], ascending=[False, False]
    )
    tot_qb_all = float(t2_body["Total Qty at Base (Sum)"].sum())
    tot_qp_all = float(t2_body["Total Qty at +20% (Sum)"].sum())
    tot_rev_all = float(t2_body["Revenue Potential Base (ETB)"].sum())

    t2_tot = pd.DataFrame(
        [
            {
                "Tree Species": "ALL SPECIES COMBINED (UNADJUSTED SUM)",
                "Base Price (ETB)": np.nan,
                "+20% Price (ETB)": np.nan,
                "Interested Buyers (N)": n_buyers,
                "Share of Cash Buyers (%)": safe_rate(n_buyers, n_elig),
                "Total Qty at Base (Sum)": tot_qb_all,
                "Mean Qty per Buyer": safe_mean(buyers_df["yr1_species_sum"], 1) if n_buyers else np.nan,
                "Total Qty at +20% (Sum)": tot_qp_all,
                "Qty Retention at +20% (%)": safe_rate(tot_qp_all, tot_qb_all),
                "Implied Price Elasticity": round(((tot_qp_all - tot_qb_all) / tot_qb_all) / 0.20, 2)
                if tot_qb_all > 0
                else np.nan,
                "Mean Max WTP (ETB)": np.nan,
                "Median Max WTP (ETB)": np.nan,
                "Max WTP Range High (ETB)": np.nan,
                "Revenue Potential Base (ETB)": tot_rev_all,
            }
        ]
    )
    t2_species_demand = pd.concat([t2_body, t2_tot], ignore_index=True)

    # Table 3: Preferred Variety Type for Fruit & Coffee Buyers
    t3_rows = []
    for sp in FRUIT_COFFEE_CODES:
        pv = get_col_chr(buyers_df, f"sp_{sp}_pref_var").dropna()
        n_v = len(pv)
        t3_rows.append(
            {
                "Tree Species": SPECIES_16_SHORT[sp],
                "Buyers Answering (N)": n_v,
                "Grafted / Improved (N)": int((pv == "grafted_improved").sum()),
                "Grafted / Improved (%)": safe_rate(int((pv == "grafted_improved").sum()), n_v),
                "Local Seedling (N)": int((pv == "local_seedling").sum()),
                "Local Seedling (%)": safe_rate(int((pv == "local_seedling").sum()), n_v),
                "Either / No Strict Pref (N)": int((pv == "either").sum()),
                "Either / No Strict Pref (%)": safe_rate(int((pv == "either").sum()), n_v),
            }
        )
    t3_pref_variety = pd.DataFrame(t3_rows)

    # Table 4A: WTP Distribution
    t4a_rows = []
    for code, lbl in WTP_LABELS.items():
        sub = elig_df[elig_df["wtp_clean"] == code] if n_elig else elig_df
        n_c = len(sub)
        t4a_rows.append(
            {
                "WTP Response": lbl,
                "Households (N)": n_c,
                "Share (%)": safe_rate(n_c, n_elig),
                "Mean Land (ha)": safe_mean(sub["land_ha_num"], 2) if n_c else np.nan,
                "Mean Free-Only Yr1 Qty": safe_mean(sub["free_yr1_num"], 1) if n_c else np.nan,
            }
        )
    t4a_wtp_dist = pd.DataFrame(t4a_rows)

    # Table 4B: Free-Only Species
    free_ext = {**SPECIES_16_LABELS, "none": "None / Not planning any"}
    t4b_free_species = count_multiselect(
        get_col_chr(elig_df, "free_only_species"),
        free_ext,
        denom_n=n_elig,
        item_col="Species Wanted Only If Free",
        sample_col="Share of Eligible HHs (%)",
    )[["Species Wanted Only If Free", "Households (N)", "Share of Eligible HHs (%)", "Share of Total Mentions (%)"]]

    # Table 4C: Reasons Not Buying with Cash
    no_reasons_comb = coalesce_series(
        get_col_chr(elig_df, "wtp_no_reason"),
        get_col_chr(elig_df, "wtp_no_reason_after_species"),
    )
    n_no_reasons = int(no_reasons_comb.notna().sum())
    t4c_no_reasons = count_multiselect(
        no_reasons_comb,
        WTP_NO_REASON_LABELS,
        denom_n=max(1, n_no_reasons),
        item_col="Reason Not Buying with Cash",
        sample_col="Share of Non-Buyers (%)",
    )[["Reason Not Buying with Cash", "Households (N)", "Share of Non-Buyers (%)", "Share of Total Mentions (%)"]]

    # Table 5A: Additionality
    eff_buyers = elig_df[elig_df["eff_buy_yr1"] > 0] if n_elig else elig_df
    n_eff_b = len(eff_buyers)
    inc_col = get_col_chr(eff_buyers, "incremental_or_replace")
    t5a_rows = []
    for code, lbl in INCREMENTAL_LABELS.items():
        sub = eff_buyers[inc_col == code] if n_eff_b else eff_buyers
        n_c = len(sub)
        t5a_rows.append(
            {
                "Additionality Category": lbl,
                "Buyers (N)": n_c,
                "Share of Buyers (%)": safe_rate(n_c, max(1, n_eff_b)) if n_eff_b else 0.0,
                "Yr1 Realistic Buy (Sum)": safe_sum(sub["eff_buy_yr1"]) if n_c else 0.0,
                "Yr1 Net Incremental (Sum)": safe_sum(sub["net_inc_yr1"]) if n_c else 0.0,
                "3-Yr Realistic Buy (Sum)": safe_sum(sub["tot_3yr_buy"]) if n_c else 0.0,
                "3-Yr Net Incremental (Sum)": safe_sum(sub["net_inc_3yr"]) if n_c else 0.0,
            }
        )
    t5a_additionality = pd.DataFrame(t5a_rows)

    # Table 5B: Replaced Sources
    what_rep = get_col_chr(elig_df, "what_is_replaced")
    t5b_replaced_sources = count_multiselect(
        what_rep,
        REPLACED_SOURCE_LABELS,
        denom_n=max(1, int(what_rep.notna().sum())),
        item_col="Existing Source / Tree Replaced",
        sample_col="Share of Replacing HHs (%)",
    )[["Existing Source / Tree Replaced", "Households (N)", "Share of Replacing HHs (%)", "Share of Total Mentions (%)"]]

    # Table 5C: Years 2-3 Purchase Plan
    y23_plan = get_col_chr(elig_df, "future_y2_y3_plan")
    t5c_rows = []
    for code, lbl in FUTURE_PLAN_LABELS.items():
        sub = elig_df[y23_plan == code] if n_elig else elig_df
        n_c = len(sub)
        t5c_rows.append(
            {
                "Years 2–3 Purchase Plan": lbl,
                "Households (N)": n_c,
                "Share (%)": safe_rate(n_c, n_elig),
                "Mean Annual Buy Qty (Y2-Y3)": safe_mean(sub["y2_y3_annual_num"], 1) if n_c else np.nan,
                "Total Y2-Y3 Combined Buy (Sum)": safe_sum(sub["y2_y3_total_num"]) if n_c else 0.0,
            }
        )
    t5c_y2_y3_plan = pd.DataFrame(t5c_rows)

    # Table 6: Impact Pathways
    t6_impact_pathways = count_multiselect(
        get_col_chr(elig_df, "project_impact_pathways"),
        IMPACT_PATHWAY_LABELS,
        denom_n=n_elig,
        item_col="Expected Project Impact Pathway",
        sample_col="Share of Eligible HHs (%)",
    )[["Expected Project Impact Pathway", "Households (N)", "Share of Eligible HHs (%)", "Share of Total Mentions (%)"]]

    # Table 7: Commercial Demand by Woreda
    if n_elig > 0:
        w_rows = []
        for w, grp in elig_df.groupby("woreda_label", dropna=False):
            n_g = len(grp)
            n_cb = int(grp["is_cash_buyer"].sum())
            w_rows.append(
                {
                    "Woreda": w,
                    "Eligible HHs (N)": n_g,
                    "Cash Buyers (N)": n_cb,
                    "Cash WTP Rate (%)": safe_rate(n_cb, n_g),
                    "Yr1 Realistic Buy (Sum)": safe_sum(grp["eff_buy_yr1"]),
                    "Mean Yr1 Buy per HH": safe_mean(grp["eff_buy_yr1"], 1),
                    "Yr1 Net Incremental (Sum)": safe_sum(grp["net_inc_yr1"]),
                    "Yr1 Budget (Sum ETB)": round(safe_sum(grp["eff_budget_yr1"]), 0),
                    "3-Yr Realistic Buy (Sum)": safe_sum(grp["tot_3yr_buy"]),
                    "3-Yr Net Incremental (Sum)": safe_sum(grp["net_inc_3yr"]),
                }
            )
        t7_body = pd.DataFrame(w_rows).sort_values(
            by=["Yr1 Realistic Buy (Sum)", "Eligible HHs (N)"], ascending=[False, False]
        )
    else:
        t7_body = pd.DataFrame(
            columns=[
                "Woreda",
                "Eligible HHs (N)",
                "Cash Buyers (N)",
                "Cash WTP Rate (%)",
                "Yr1 Realistic Buy (Sum)",
                "Mean Yr1 Buy per HH",
                "Yr1 Net Incremental (Sum)",
                "Yr1 Budget (Sum ETB)",
                "3-Yr Realistic Buy (Sum)",
                "3-Yr Net Incremental (Sum)",
            ]
        )

    t7_tot = pd.DataFrame(
        [
            {
                "Woreda": "Overall Total",
                "Eligible HHs (N)": n_elig,
                "Cash Buyers (N)": n_buyers,
                "Cash WTP Rate (%)": safe_rate(n_buyers, n_elig),
                "Yr1 Realistic Buy (Sum)": tot_yr1_eff,
                "Mean Yr1 Buy per HH": safe_mean(elig_df["eff_buy_yr1"], 1) if n_elig else np.nan,
                "Yr1 Net Incremental (Sum)": tot_yr1_inc,
                "Yr1 Budget (Sum ETB)": round(tot_budget, 0),
                "3-Yr Realistic Buy (Sum)": tot_3yr_eff,
                "3-Yr Net Incremental (Sum)": tot_3yr_inc,
            }
        ]
    )
    t7_demand_woreda = _append_total_row(t7_body, t7_tot)

    return SectionReport(
        sheet_name="Sec 9 Future Demand & WTP",
        banner_title="Section 9: Future Demand, Willingness to Pay, Price Sensitivity & Additionality",
        banner_sub=(
            f"Cash Buyers: n = {n_buyers}/{n_elig} ({_fmt_pct(n_buyers, n_elig, 1)}) "
            f"| Yr1 Realistic Buy: {_fmt_int(tot_yr1_eff)} | 3-Yr Net Incremental: {_fmt_int(tot_3yr_inc)}"
        ),
        tables=[
            TableSpec("TABLE 1: SECTION 9 COMMERCIAL DEMAND, WTP & ADDITIONALITY KPI SUMMARY", t1_demand_kpi, False),
            TableSpec("TABLE 2: SPECIES-LEVEL COMMERCIAL DEMAND, +20% PRICE SENSITIVITY & MAX WTP", t2_species_demand, True),
            TableSpec("TABLE 3: PREFERRED VARIETY TYPE AMONG FRUIT & COFFEE CASH BUYERS", t3_pref_variety, False),
            TableSpec("TABLE 4A: OVERALL WILLINGNESS TO PAY (WTP) BREAKDOWN", t4a_wtp_dist, False),
            TableSpec("TABLE 4B: TREE SPECIES WANTED ONLY IF GIVEN FOR FREE", t4b_free_species, False),
            TableSpec("TABLE 4C: REASONS FOR NOT BUYING SEEDLINGS WITH CASH", t4c_no_reasons, False),
            TableSpec("TABLE 5A: COMMERCIAL ADDITIONALITY VS. SOURCE REPLACEMENT (YEAR 1 & 3-YR)", t5a_additionality, False),
            TableSpec("TABLE 5B: EXISTING SOURCES OR TREES REPLACED BY COMMERCIAL SEEDLINGS", t5b_replaced_sources, False),
            TableSpec("TABLE 5C: MULTI-YEAR DEMAND OUTLOOK (YEARS 2 & 3: 2028–2029)", t5c_y2_y3_plan, False),
            TableSpec("TABLE 6: EXPECTED PROJECT IMPACT PATHWAYS", t6_impact_pathways, False),
            TableSpec("TABLE 7: COMMERCIAL DEMAND & ADDITIONALITY BY WOREDA", t7_demand_woreda, True),
        ],
    )


# ---------------------------------------------------------------------------
# TAB 9: Section 10 — Verification, Data Quality & Field Notes
# ---------------------------------------------------------------------------
def build_tab9_verification(data: ProcessedSurveyData) -> SectionReport:
    df = data.df
    elig_df = data.elig_df
    n_actual = len(df)
    n_elig = len(elig_df)

    enum_notes_elig = get_col_chr(elig_df, "enumerator_notes")
    enum_notes_all = get_col_chr(df, "enumerator_notes")
    farmer_names = get_col_chr(df, "farmer_name")

    t1_verif_kpi = pd.DataFrame(
        {
            "Verification & Data Quality Metric": [
                "Total Unique Actual Interviews",
                "Eligible Interviews Completed Through Closing",
                "Mean Interview Duration (Minutes)",
                "Median Interview Duration (Minutes)",
                "Min – Max Interview Duration (Minutes)",
                "Fast Interviews (< 10 Minutes) (N)",
                "Photo Consent Granted (photo_consent = Yes) (N)",
                "Photo Consent Rate (% of Eligible)",
                "Farmer Photo Captured (N)",
                "Start GPS Captured (%)",
                "End GPS Captured (%)",
                "Mean Start GPS Precision (Meters)",
                "Mean End GPS Precision (Meters)",
                "Mean Start-to-End GPS Drift Distance (Meters)",
                "Interviews with Enumerator Observations / Notes (N)",
            ],
            "Value": [
                _fmt_int(n_actual),
                _fmt_int(n_elig),
                _fmt_val(safe_mean(elig_df["duration_min"], 1), 1) if n_elig else "N/A",
                _fmt_val(safe_median(elig_df["duration_min"], 1), 1) if n_elig else "N/A",
                _fmt_range(safe_min(elig_df["duration_min"], 1), safe_max(elig_df["duration_min"], 1), 1) if n_elig else "N/A",
                _fmt_int((elig_df["duration_min"] < 10).sum()) if n_elig else "0",
                _fmt_int(elig_df["has_photo_consent"].sum()) if n_elig else "0",
                _fmt_pct(elig_df["has_photo_consent"].sum() if n_elig else 0, n_elig, 1),
                _fmt_int(elig_df["has_photo_file"].sum()) if n_elig else "0",
                _fmt_pct(df["start_lat"].notna().sum() if n_actual else 0, n_actual, 1),
                _fmt_pct(elig_df["end_lat"].notna().sum() if n_elig else 0, n_elig, 1),
                _fmt_val(safe_mean(df["start_acc"], 1), 1) if n_actual else "N/A",
                _fmt_val(safe_mean(elig_df["end_acc"], 1), 1) if n_elig else "N/A",
                _fmt_val(safe_mean(elig_df["gps_drift_m"], 1), 1) if n_elig else "N/A",
                _fmt_int(enum_notes_elig.notna().sum()) if n_elig else "0",
            ],
        }
    )

    # Table 2: Enumerator Data Quality Scorecard
    if n_actual > 0:
        e_rows = []
        for en, grp in df.groupby("enumerator_clean", dropna=False):
            n_el_g = int(grp["is_eligible"].sum())
            e_rows.append(
                {
                    "Enumerator": en,
                    "Interviews (N)": len(grp),
                    "Eligible (N)": n_el_g,
                    "Mean Duration (min)": safe_mean(grp["duration_min"], 1),
                    "Median Duration (min)": safe_median(grp["duration_min"], 1),
                    "Photo Consent (%)": safe_rate(int(grp["has_photo_consent"].sum()), n_el_g),
                    "End GPS Captured (%)": safe_rate(int(grp["end_lat"].notna().sum()), n_el_g),
                    "Mean Start GPS Precision (m)": safe_mean(grp["start_acc"], 1),
                    "Mean End GPS Precision (m)": safe_mean(grp["end_acc"], 1),
                    "Mean GPS Drift (m)": safe_mean(grp["gps_drift_m"], 1),
                }
            )
        t2_body = pd.DataFrame(e_rows).sort_values(by=["Interviews (N)", "Enumerator"], ascending=[False, True])
    else:
        t2_body = pd.DataFrame(
            columns=[
                "Enumerator",
                "Interviews (N)",
                "Eligible (N)",
                "Mean Duration (min)",
                "Median Duration (min)",
                "Photo Consent (%)",
                "End GPS Captured (%)",
                "Mean Start GPS Precision (m)",
                "Mean End GPS Precision (m)",
                "Mean GPS Drift (m)",
            ]
        )

    t2_tot = pd.DataFrame(
        [
            {
                "Enumerator": "Overall Total",
                "Interviews (N)": n_actual,
                "Eligible (N)": n_elig,
                "Mean Duration (min)": safe_mean(df["duration_min"], 1) if n_actual else np.nan,
                "Median Duration (min)": safe_median(df["duration_min"], 1) if n_actual else np.nan,
                "Photo Consent (%)": safe_rate(int(elig_df["has_photo_consent"].sum()) if n_elig else 0, n_elig),
                "End GPS Captured (%)": safe_rate(int(elig_df["end_lat"].notna().sum()) if n_elig else 0, n_elig),
                "Mean Start GPS Precision (m)": safe_mean(df["start_acc"], 1) if n_actual else np.nan,
                "Mean End GPS Precision (m)": safe_mean(elig_df["end_acc"], 1) if n_elig else np.nan,
                "Mean GPS Drift (m)": safe_mean(elig_df["gps_drift_m"], 1) if n_elig else np.nan,
            }
        ]
    )
    t2_enum_quality = _append_total_row(t2_body, t2_tot)

    # Table 3: Submission Audit Roster
    if n_actual > 0:
        t3_audit_roster = pd.DataFrame(
            {
                "Resp ID": df["resp_id_clean"],
                "Survey Date": df["survey_date"].dt.strftime("%Y-%m-%d").fillna(""),
                "Enumerator": df["enumerator_clean"],
                "Woreda": df["woreda_label"],
                "Kebele": df["kebele_label"],
                "Farmer Name": farmer_names.fillna("N/A"),
                "Eligible": np.where(df["is_eligible"], "Yes", "No"),
                "Duration (min)": df["duration_min"],
                "Photo Consent": np.where(df["has_photo_consent"], "Yes", "No"),
                "End GPS Precision (m)": df["end_acc"],
                "GPS Drift (m)": df["gps_drift_m"],
                "Yr1 Realistic Buy": df["eff_buy_yr1"],
                "Enumerator Notes": enum_notes_all.fillna(""),
            }
        ).sort_values(by=["Survey Date", "Enumerator", "Resp ID"], ascending=[False, True, True]).reset_index(drop=True)
    else:
        t3_audit_roster = pd.DataFrame(
            columns=[
                "Resp ID",
                "Survey Date",
                "Enumerator",
                "Woreda",
                "Kebele",
                "Farmer Name",
                "Eligible",
                "Duration (min)",
                "Photo Consent",
                "End GPS Precision (m)",
                "GPS Drift (m)",
                "Yr1 Realistic Buy",
                "Enumerator Notes",
            ]
        )

    return SectionReport(
        sheet_name="Sec 10 Verification & Notes",
        banner_title="Section 10: Survey Verification, GPS Quality & Enumerator Observations",
        banner_sub=(
            f"Unique Actual Interviews: N = {n_actual} | Mean Duration: "
            f"{_fmt_val(safe_mean(elig_df['duration_min'], 1), 1) if n_elig else 'N/A'} min "
            f"| Photo Consent: {_fmt_pct(elig_df['has_photo_consent'].sum() if n_elig else 0, n_elig, 1)}"
        ),
        tables=[
            TableSpec("TABLE 1: SECTION 10 VERIFICATION & DATA QUALITY KPI OVERVIEW", t1_verif_kpi, False),
            TableSpec("TABLE 2: ENUMERATOR DATA QUALITY & GPS SCORECARD", t2_enum_quality, True),
            TableSpec("TABLE 3: SUBMISSION VERIFICATION & ENUMERATOR FIELD NOTES ROSTER", t3_audit_roster, False),
        ],
    )


def build_all_sections(data: ProcessedSurveyData) -> list[SectionReport]:
    """Compute all 9 questionnaire section reports strictly from cleaned non-training data."""
    return [
        build_tab1_survey_progress(data),
        build_tab2_socioeconomic(data),
        build_tab3_land_livelihood(data),
        build_tab4_current_trees(data),
        build_tab5_past_planting(data),
        build_tab6_constraints_ext(data),
        build_tab7_preference_ranking(data),
        build_tab8_future_demand(data),
        build_tab9_verification(data),
    ]
