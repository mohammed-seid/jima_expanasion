"""End-to-end unit tests for Kobo normalization, training exclusion, sections, charts, and Excel export."""

from __future__ import annotations

from datetime import date
from io import BytesIO
import unittest
from unittest.mock import patch

import openpyxl
import numpy as np
import pandas as pd
from streamlit.testing.v1 import AppTest

from src.charts import (
    chart_daily_trend,
    chart_demand_curve,
    chart_demand_price_sensitivity,
    chart_demographics_age_edu,
    chart_gps_map,
    chart_preference_borda,
    chart_species_inventory,
    chart_woreda_progress,
    chart_wtp_donut,
)
from src.dictionaries import WHY_HELPFUL_LABELS
from src.exports import build_styled_excel_bytes
from src.kobo_client import normalize_kobo_records
from src.pipeline import count_multiselect, process_survey_data
from src.sections import build_all_sections


def _sample_kobo_records() -> list[dict]:
    return [
        # 1. Training record via is_training = "1" -> MUST be excluded
        {
            "sec_login/enumerator": "abebe",
            "sec_login/is_training": "1",
            "sec_login/survey_mode": "training",
            "sec0/int_date": "2026-12-03",
            "sec0/woreda": "w040407",
            "sec0/keb_name": "TestKeb",
            "intro/resp_id": "TRN-001",
            "intro/consent": "1",
            "intro/deci_maker": "1",
            "intro/knows_info": "1",
            "sec3/wtp": "yes_pay",
            "sec3/effective_planned_buy_yr1": "9999",
        },
        # 2. Training record via enumerator = "test" -> MUST be excluded
        {
            "sec_login/enumerator": "test",
            "sec_login/is_training": "0",
            "sec0/int_date": "2026-12-03",
            "sec0/woreda": "w040405",
            "sec0/keb_name": "KersaKeb",
            "intro/resp_id": "TRN-002",
            "intro/consent": "1",
            "intro/deci_maker": "1",
            "intro/knows_info": "1",
            "sec3/wtp": "yes_pay",
            "sec3/effective_planned_buy_yr1": "5000",
        },
        # 3. Pre-start date record -> excluded when start_date = 2026-12-02
        {
            "sec_login/enumerator": "chala",
            "sec_login/is_training": "0",
            "sec_login/survey_mode": "actual",
            "sec0/int_date": "2026-11-30",
            "sec0/woreda": "w040405",
            "sec0/keb_name": "KersaKeb",
            "intro/resp_id": "PRE-001",
            "intro/consent": "1",
        },
        # 4. Duplicate of R-101 (ineligible earlier version) -> replaced by #5
        {
            "sec_login/enumerator": "chala",
            "sec_login/survey_mode": "actual",
            "sec0/int_date": "2026-12-02",
            "start": "2026-12-02T08:00:00Z",
            "end": "2026-12-02T08:10:00Z",
            "sec0/woreda": "w040407",
            "sec0/keb_name": "GommaKeb1",
            "intro/resp_id": "R-101",
            "intro/consent": "0",
            "intro/deci_maker": "0",
            "intro/knows_info": "0",
        },
        # 5. Valid eligible interview R-101
        {
            "sec_login/enumerator": "chala",
            "sec_login/survey_mode": "actual",
            "sec0/int_date": "2026-12-02",
            "start": "2026-12-02T09:00:00Z",
            "end": "2026-12-02T09:32:00Z",
            "sec0/woreda": "w040407",
            "sec0/keb_name": "GommaKeb1",
            "intro/resp_id": "R-101",
            "intro/consent": "1",
            "intro/deci_maker": "1",
            "intro/knows_info": "1",
            "intro/consent_gps": "7.8501 36.6002 1750 4.5",
            "sec_close/end_gps": "7.8503 36.6004 1750 5.0",
            "sec_close/photo_consent": "1",
            "sec_close/farmer_photo": "photo1.jpg",
            "sec_close/enumerator_notes": "Very interested in grafted avocado.",
            "demo/resp_gender": "female",
            "demo/resp_age": "36",
            "demo/hh_size": "5",
            "demo/marital_status": "married",
            "demo/resp_education_level": "complete_primary",
            "land_unit": "hectare",
            "land_own_input": "1.5",
            "land_ha": "1.5",
            "main_income": "crop treesales",
            "major_crops": "coffee maize fruits",
            "has_trees": "1",
            "cur_species": "coffee avocado",
            "cnt_coffee": "120",
            "cnt_avocado": "8",
            "var_avocado": "improved",
            "use_coffee": "income shade",
            "most_helpful_species": "coffee",
            "why_most_helpful": "income shade",
            "planting_location": "homestead intercrop",
            "available_planting_space": "niches_only",
            "max_additional_trees_capacity": "80",
            "planted_last_year": "1",
            "species_planted_last_year": "coffee avocado",
            "past_qty_coffee": "40",
            "past_pay_coffee": "all_free",
            "past_src_coffee": "gov_kebele",
            "past_qty_avocado": "10",
            "past_pay_avocado": "all_paid",
            "past_paid_qty_avocado": "10",
            "price_avocado": "45",
            "past_src_avocado": "private_nursery",
            "total_seedlings_last_year": "50",
            "total_paid_seedlings_last_year": "10",
            "any_paid_last_year": "1",
            "any_free_last_year": "1",
            "total_spent_seedlings_last_year": "450",
            "past_survived_qty": "42",
            "past_mortality_reasons": "drought",
            "had_unmet_demand_last_year": "1",
            "missing_species": "mango",
            "limitations_faced_last_year": "species_unavailable nursery_far",
            "ngo_present_kebele": "1",
            "ngo_names": "gov_boa",
            "received_free_ngo_last_year": "1",
            "expect_free_next_year": "0",
            "additional_seedlings_wanted": "25",
            "constraints": "water seedlings",
            "support_need": "seedlings training",
            "has_da": "1",
            "da_freq": "biweekly",
            "knowledge_src": "extension neighbours",
            "nursery_walk_minutes": "45",
            "rank_1_species": "coffee",
            "sp_coffee_rank": "1",
            "sp_coffee_uses": "income",
            "sp_papaya_rank": "2",
            "sp_papaya_uses": "food income",
            "wtp": "yes_pay",
            "interested_species": "avocado coffee",
            "sp_avocado_qty": "20",
            "sp_avocado_qty_plus20": "16",
            "sp_avocado_max_price": "65",
            "sp_avocado_pref_var": "grafted_improved",
            "sp_coffee_qty": "50",
            "sp_coffee_qty_plus20": "45",
            "sp_coffee_max_price": "15",
            "total_planned_next_year": "70",
            "total_planned_cost": "1500",
            "confirm_total_demand": "1",
            "effective_planned_buy_yr1": "70",
            "net_incremental_seedlings_yr1": "50",
            "incremental_or_replace": "mostly_additional",
            "what_is_replaced": "free_gov_low_surv",
            "future_y2_y3_plan": "yes_both_years",
            "future_y2_y3_annual_buy_qty": "40",
            "planned_buy_y2_y3_total": "80",
            "total_3yr_planned_buy": "150",
            "net_3yr_incremental_seedlings": "110",
            "project_impact_pathways": "expand_qty higher_survival",
        },
        # 6. Valid actual interview R-102 (only_free)
        {
            "sec_login/enumerator": "fatuma",
            "sec_login/survey_mode": "actual",
            "sec0/int_date": "2026-12-03",
            "start": "2026-12-03T10:00:00Z",
            "end": "2026-12-03T10:25:00Z",
            "sec0/woreda": "w040406",
            "sec0/keb_name": "ManaKeb1",
            "intro/resp_id": "R-102",
            "intro/consent": "1",
            "intro/deci_maker": "1",
            "intro/knows_info": "1",
            "demo/resp_gender": "male",
            "demo/resp_age": "48",
            "demo/hh_size": "7",
            "land_ha": "0.75",
            "wtp": "only_free",
            "total_planned_free_yr1": "30",
            "free_only_species": "wanza grevillea",
            "wtp_no_reason": "no_cash",
        },
    ]


class TestJimmaPipeline(unittest.TestCase):
    def test_training_exclusion_dedup_and_exports(self):
        records = _sample_kobo_records()
        norm_df = normalize_kobo_records(records)
        proc = process_survey_data(
            norm_df,
            data_origin_note="UnitTest Kobo",
            analysis_start_date=date(2026, 12, 2),
        )

        # 6 raw -> 2 training excluded -> 1 pre-start excluded -> 1 duplicate removed -> 2 unique actual
        self.assertEqual(proc.n_raw_total, 6)
        self.assertEqual(proc.n_training_excl, 2)
        self.assertEqual(proc.n_pre_date_excl, 1)
        self.assertEqual(proc.n_duplicates_excl, 1)
        self.assertEqual(proc.n_unique_actual, 2)
        self.assertEqual(proc.n_eligible, 2)

        # Verify training IDs and exaggerated training quantities (9999, 5000) never entered analysis
        self.assertNotIn("TRN-001", proc.df["resp_id_clean"].tolist())
        self.assertNotIn("TRN-002", proc.df["resp_id_clean"].tolist())
        self.assertEqual(float(proc.elig_df["eff_buy_yr1"].sum()), 70.0)

        sections = build_all_sections(proc)
        self.assertEqual(len(sections), 9)

        # Verify Excel workbook export has all 9 tabs with clean section names
        xlsx_bytes = build_styled_excel_bytes(sections)
        wb = openpyxl.load_workbook(BytesIO(xlsx_bytes))
        self.assertEqual(len(wb.sheetnames), 9)
        self.assertIn("Survey Progress", wb.sheetnames)
        self.assertIn("Socioeconomics", wb.sheetnames)
        self.assertIn("Future Demand & WTP", wb.sheetnames)

        # Verify Section 9 / Future Demand table revisions
        sec9 = sections[7]
        titles = [t.title for t in sec9.tables]
        self.assertFalse(any("TABLE 4B:" in t or "TABLE 4C:" in t for t in titles))
        t2 = sec9.tables[1].data
        self.assertNotIn("Total Qty at Base (Sum)", t2.columns)
        self.assertNotIn("Total Qty at +20% (Sum)", t2.columns)
        self.assertNotIn("Revenue Potential Base (ETB)", t2.columns)
        self.assertIn("Mean Qty per Buyer", t2.columns)
        self.assertIn("Mean Qty at +20%", t2.columns)

        t5a = sec9.tables[4].data
        self.assertIn("Mean Yr1 Realistic Buy", t5a.columns)
        self.assertFalse(any("(Sum)" in c for c in t5a.columns))

        t5c = sec9.tables[6].data
        self.assertNotIn("Total Y2-Y3 Combined Buy (Sum)", t5c.columns)

        t7 = sec9.tables[8].data
        self.assertIn("Mean Yr1 Buy per HH", t7.columns)
        self.assertIn("Median Yr1 Buy per HH", t7.columns)
        self.assertFalse(any("(Sum)" in c for c in t7.columns))

        # Verify +20% Price and Mean Qty at +20% are NOT misclassified as percentage columns
        import app as streamlit_app
        from src.exports import _classify_column
        self.assertFalse(streamlit_app._is_pct_col("+20% Price (ETB)"))
        self.assertFalse(streamlit_app._is_pct_col("Mean Qty at +20%"))
        self.assertTrue(streamlit_app._is_pct_col("Qty Retention at +20% (%)"))
        self.assertEqual(_classify_column("+20% Price (ETB)"), "DECIMAL2")
        self.assertEqual(_classify_column("Mean Qty at +20%"), "DECIMAL2")
        self.assertEqual(_classify_column("Qty Retention at +20% (%)"), "PERCENT")

        # Verify chart builders run cleanly
        self.assertIsNotNone(chart_woreda_progress(sections[0].tables[1].data))
        self.assertIsNotNone(chart_daily_trend(proc.df))
        fig_age, fig_edu = chart_demographics_age_edu(sections[1].tables[2].data, sections[1].tables[3].data)
        self.assertIsNotNone(fig_age)
        self.assertIsNotNone(fig_edu)
        self.assertIsNotNone(chart_species_inventory(sections[3].tables[1].data))
        self.assertIsNotNone(chart_preference_borda(sections[6].tables[0].data))
        self.assertIsNotNone(chart_wtp_donut(sections[7].tables[3].data))
        self.assertIsNotNone(chart_demand_price_sensitivity(sections[7].tables[1].data))
        self.assertIsNotNone(chart_demand_curve(sections[7].tables[1].data, scope="All Active Species"))
        self.assertIsNotNone(chart_gps_map(proc.df))

    def test_empty_after_training_exclusion(self):
        only_training = [r for r in _sample_kobo_records() if r.get("sec_login/is_training") == "1" or r.get("sec_login/enumerator") == "test"]
        norm_df = normalize_kobo_records(only_training)
        proc = process_survey_data(norm_df, analysis_start_date=date(2026, 12, 2))
        self.assertEqual(proc.n_raw_total, 2)
        self.assertEqual(proc.n_training_excl, 2)
        self.assertEqual(proc.n_unique_actual, 0)
        self.assertEqual(proc.n_eligible, 0)
        sections = build_all_sections(proc)
        self.assertEqual(len(sections), 9)
        xlsx_bytes = build_styled_excel_bytes(sections)
        self.assertGreater(len(xlsx_bytes), 0)

    def test_streamlit_app_login_fetch_and_render(self):
        # 1. Unauthenticated view shows login screen
        at = AppTest.from_file("app.py", default_timeout=15)
        at.run()
        self.assertFalse(at.exception)
        self.assertFalse(at.session_state["authenticated"])

        # 2. Authenticated state before fetch shows fetch button
        at.session_state["authenticated"] = True
        at.session_state["auth_user"] = "tester"
        at.session_state["auth_method"] = "App Credentials"
        at.session_state["kobo_token"] = "dummy-token"
        at.run()
        self.assertFalse(at.exception)
        self.assertTrue(any("Fetch Live Data from KoboToolbox" in b.label for b in at.button))

        # 3. Click fetch (mocked Kobo response) -> renders all 9 tabs & excludes training rows
        sample_df = normalize_kobo_records(_sample_kobo_records())
        with patch("src.kobo_client.fetch_kobo_submissions", return_value=(sample_df, "Mocked Kobo API")):
            fetch_btn = [b for b in at.button if "Fetch Live Data from KoboToolbox" in b.label][0]
            fetch_btn.click().run()

        self.assertFalse(at.exception)
        self.assertEqual(len(at.error), 0)
        self.assertEqual(len(at.tabs), 9)
        self.assertEqual(len(at.metric), 0)
        df_tables = [d.value for d in at.dataframe]
        self.assertGreater(len(df_tables), 10)
        t1_progress = df_tables[0]
        self.assertEqual(
            t1_progress.loc[
                t1_progress["Operational Metric / Screening Indicator"] == "Total Unique Actual Interviews (Analysis Base)",
                "Value",
            ].iloc[0],
            "2",
        )
        t1_demand = [
            d for d in df_tables if "Commercial Demand & WTP Indicator" in d.columns
        ][0]
        self.assertEqual(
            t1_demand.loc[
                t1_demand["Commercial Demand & WTP Indicator"] == "Year-1 Realistic Effective Planned Buy (Post-Budget Check)",
                "Value",
            ].iloc[0],
            "70",
        )

    def test_count_multiselect_handles_nan_and_string_dtype(self):
        # Regression test for Streamlit Cloud pandas StringDtype / np.nan / pd.NA handling
        mixed = pd.Series(["income shade", np.nan, pd.NA, None, "", 123, "income"])
        out = count_multiselect(mixed, WHY_HELPFUL_LABELS, denom_n=7, item_col="Reason Most Helpful")
        income_row = out[out["Code"] == "income"].iloc[0]
        self.assertEqual(int(income_row["Households (N)"]), 2)

        all_nan = pd.Series([np.nan, np.nan], dtype="float64")
        out_empty = count_multiselect(all_nan, WHY_HELPFUL_LABELS, denom_n=2, item_col="Reason Most Helpful")
        self.assertEqual(int(out_empty["Households (N)"].sum()), 0)

        str_dtype = pd.Series(["income", None, "shade"], dtype="string")
        out_str = count_multiselect(str_dtype, WHY_HELPFUL_LABELS, denom_n=3, item_col="Reason Most Helpful")
        self.assertEqual(int(out_str[out_str["Code"] == "income"]["Households (N)"].iloc[0]), 1)

    def test_facasa_land_conversion_four_per_hectare(self):
        # 1 hectare = 4 Facasa / Fechasa (0.25 ha each), overriding stale Kobo 0.125 values
        df_raw = pd.DataFrame(
            [
                {
                    "resp_id": "F-1",
                    "survey_date": "2026-12-03",
                    "consent": "1",
                    "deci_maker": "1",
                    "knows_info": "1",
                    "land_unit": "facasa",
                    "land_own_input": "4",
                    "land_ha": "0.5",
                    "is_smallholder": "1",
                },
                {
                    "resp_id": "F-2",
                    "survey_date": "2026-12-03",
                    "consent": "1",
                    "deci_maker": "1",
                    "knows_info": "1",
                    "land_unit": "facasa",
                    "land_own_input": "12",
                    "land_ha": "1.5",
                    "is_smallholder": "1",
                },
            ]
        )
        proc = process_survey_data(df_raw, analysis_start_date=date(2026, 12, 2))
        r1 = proc.elig_df.loc[proc.elig_df["resp_id_clean"] == "F-1"].iloc[0]
        r2 = proc.elig_df.loc[proc.elig_df["resp_id_clean"] == "F-2"].iloc[0]
        self.assertAlmostEqual(float(r1["land_ha_num"]), 1.0)
        self.assertTrue(bool(r1["is_smallholder_flag"]))
        self.assertAlmostEqual(float(r2["land_ha_num"]), 3.0)
        self.assertFalse(bool(r2["is_smallholder_flag"]))


if __name__ == "__main__":
    unittest.main()
