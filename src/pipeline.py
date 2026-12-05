"""Data cleaning, mandatory training exclusion, deduplication, and feature engineering."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
import math
import re
from typing import Iterable

import numpy as np
import pandas as pd

from src.dictionaries import (
    DEFAULT_ANALYSIS_START_DATE,
    SPECIES_16_CODES,
    WOREDA_LABELS,
)

MISSING_TOKENS = {"", ".", "---", "-99", "NA", "NULL", "nan", "NaN", "None", "<NA>"}


def safe_chr_val(val) -> str | None:
    """Convert a scalar value to trimmed string or None if missing/sentinel."""
    if val is None or (isinstance(val, float) and math.isnan(val)):
        return None
    try:
        if pd.isna(val):
            return None
    except Exception:
        pass
    if isinstance(val, (list, tuple, set)):
        s = " ".join(str(x).strip() for x in val if x is not None).strip()
    else:
        s = str(val).strip()
    if s in MISSING_TOKENS:
        return None
    return s


def safe_chr_series(s: pd.Series) -> pd.Series:
    """Clean conversion to object Series of stripped strings or None."""
    cleaned = [safe_chr_val(v) for v in s.tolist()]
    return pd.Series(cleaned, index=s.index, dtype=object)


def get_col_chr(df: pd.DataFrame, col_name: str) -> pd.Series:
    """Return cleaned string Series for col_name or all-None Series if absent."""
    if col_name in df.columns:
        col_obj = df[col_name]
        if isinstance(col_obj, pd.DataFrame):
            col_obj = col_obj.iloc[:, 0]
        return safe_chr_series(col_obj)
    return pd.Series([None] * len(df), index=df.index, dtype=object)


def to_num_na(s: pd.Series) -> pd.Series:
    """Coerce Series to float64, treating -99 and invalid values as NaN."""
    num = pd.to_numeric(s, errors="coerce").astype("float64")
    return num.where(num != -99.0, np.nan)


def get_col_num_na(df: pd.DataFrame, col_name: str) -> pd.Series:
    """Return numeric float64 Series with NaNs, or all-NaN if column absent."""
    if col_name in df.columns:
        col_obj = df[col_name]
        if isinstance(col_obj, pd.DataFrame):
            col_obj = col_obj.iloc[:, 0]
        return to_num_na(col_obj)
    return pd.Series(np.nan, index=df.index, dtype="float64")


def to_num_zero(s: pd.Series) -> pd.Series:
    """Coerce Series to float64, filling NaN and -99 with 0.0."""
    return to_num_na(s).fillna(0.0)


def get_col_num_zero(df: pd.DataFrame, col_name: str) -> pd.Series:
    """Return numeric float64 Series filled with 0.0 if missing."""
    return get_col_num_na(df, col_name).fillna(0.0)


def coalesce_series(*series_list: pd.Series) -> pd.Series:
    """Return first non-null value across aligned Series."""
    if not series_list:
        raise ValueError("At least one Series required")
    res = series_list[0].copy()
    for nxt in series_list[1:]:
        mask = res.isna()
        if mask.any():
            res = res.where(~mask, nxt)
    return res


def parse_flex_date(s: pd.Series) -> pd.Series:
    """Parse dates from Excel serial numbers, ISO strings, or Date/Timestamp objects."""
    chr_s = safe_chr_series(s)
    out = pd.Series(pd.NaT, index=s.index, dtype="datetime64[ns]")
    if len(chr_s) == 0:
        return out

    vals = chr_s.tolist()
    is_num = pd.Series(
        [bool(isinstance(v, str) and re.match(r"^[0-9]+(\.[0-9]+)?$", v)) for v in vals],
        index=s.index,
        dtype=bool,
    )
    if is_num.any():
        nums = pd.to_numeric(chr_s[is_num], errors="coerce")
        out.loc[is_num] = pd.to_datetime(np.floor(nums), unit="D", origin="1899-12-30", errors="coerce")

    non_num_mask = (~is_num) & pd.Series([isinstance(v, str) for v in vals], index=s.index, dtype=bool)
    if non_num_mask.any():
        substr = pd.Series([str(v)[:10] for v in chr_s[non_num_mask].tolist()], index=chr_s[non_num_mask].index)
        out.loc[non_num_mask] = pd.to_datetime(substr, errors="coerce")

    return out.dt.normalize()


def parse_flex_datetime(s: pd.Series) -> pd.Series:
    """Parse datetimes from Excel serial numbers or ISO timestamps (UTC-naive)."""
    chr_s = safe_chr_series(s)
    out = pd.Series(pd.NaT, index=s.index, dtype="datetime64[ns]")
    if len(chr_s) == 0:
        return out

    vals = chr_s.tolist()
    is_num = pd.Series(
        [bool(isinstance(v, str) and re.match(r"^[0-9]+(\.[0-9]+)?$", v)) for v in vals],
        index=s.index,
        dtype=bool,
    )
    if is_num.any():
        nums = pd.to_numeric(chr_s[is_num], errors="coerce")
        out.loc[is_num] = pd.to_datetime((nums - 25569.0) * 86400.0, unit="s", origin="1970-01-01", errors="coerce")

    non_num_mask = (~is_num) & pd.Series([isinstance(v, str) for v in vals], index=s.index, dtype=bool)
    if non_num_mask.any():
        parsed = pd.to_datetime(chr_s[non_num_mask], errors="coerce", utc=True)
        parsed = parsed.dt.tz_localize(None)
        na_sub = parsed.isna()
        if na_sub.any():
            fallback_idx = chr_s[non_num_mask].index[na_sub]
            fallback_strs = pd.Series([str(v)[:10] for v in chr_s.loc[fallback_idx].tolist()], index=fallback_idx)
            parsed.loc[fallback_idx] = pd.to_datetime(fallback_strs, errors="coerce")
        out.loc[non_num_mask] = parsed

    return out


def haversine_m(lat1: pd.Series, lon1: pd.Series, lat2: pd.Series, lon2: pd.Series) -> pd.Series:
    """Compute Haversine distance in meters between start and end GPS coordinates."""
    valid = lat1.notna() & lon1.notna() & lat2.notna() & lon2.notna()
    out = pd.Series(np.nan, index=lat1.index, dtype="float64")
    if valid.any():
        r = 6371000.0
        phi1 = np.radians(lat1[valid])
        phi2 = np.radians(lat2[valid])
        dphi = np.radians(lat2[valid] - lat1[valid])
        dlmb = np.radians(lon2[valid] - lon1[valid])
        a = np.sin(dphi / 2.0) ** 2 + np.cos(phi1) * np.cos(phi2) * (np.sin(dlmb / 2.0) ** 2)
        dist = 2.0 * r * np.arctan2(np.sqrt(a), np.sqrt(1.0 - a))
        out.loc[valid] = np.round(dist, 1)
    return out


def safe_mean(s: pd.Series, digits: int = 2) -> float:
    v = pd.to_numeric(s, errors="coerce").dropna()
    if len(v) == 0:
        return np.nan
    return round(float(v.mean()), digits)


def safe_median(s: pd.Series, digits: int = 2) -> float:
    v = pd.to_numeric(s, errors="coerce").dropna()
    if len(v) == 0:
        return np.nan
    return round(float(v.median()), digits)


def safe_min(s: pd.Series, digits: int = 2) -> float:
    v = pd.to_numeric(s, errors="coerce").dropna()
    if len(v) == 0:
        return np.nan
    return round(float(v.min()), digits)


def safe_max(s: pd.Series, digits: int = 2) -> float:
    v = pd.to_numeric(s, errors="coerce").dropna()
    if len(v) == 0:
        return np.nan
    return round(float(v.max()), digits)


def safe_sum(s: pd.Series) -> float:
    v = pd.to_numeric(s, errors="coerce").dropna()
    if len(v) == 0:
        return 0.0
    return float(v.sum())


def safe_rate(num: float, den: float, digits: int = 4) -> float:
    if den is None or pd.isna(den) or den <= 0:
        return np.nan
    return round(float(num) / float(den), digits)


def has_token(series: pd.Series, code: str) -> pd.Series:
    """Check whether space-separated multiselect string contains exact token `code`."""
    pattern = rf"(?:^|\s){re.escape(code)}(?:\s|$)"
    return safe_chr_series(series).fillna("").str.contains(pattern, regex=True)


def count_multiselect(
    series: pd.Series,
    choices_map: dict[str, str],
    denom_n: int,
    item_col: str = "Option",
    sample_col: str = "Share of Target Sample (%)",
    include_zero: bool = True,
) -> pd.DataFrame:
    """Tabulate space-separated select_multiple values matching QMD count_multiselect."""
    valid_vec = safe_chr_series(series)
    non_missing = [str(v) for v in valid_vec.tolist() if v is not None and not pd.isna(v) and str(v).strip() != ""]
    tokens_per_row = [set(v.split()) for v in non_missing]
    tot_mentions = sum(len(t) for t in tokens_per_row)
    n_responded = len(non_missing)

    codes = list(choices_map.keys())
    counts = {cd: sum(1 for tk in tokens_per_row if cd in tk) for cd in codes}

    all_unique_tokens = sorted({tok for tk in tokens_per_row for tok in tk})
    extra_codes = [c for c in all_unique_tokens if c not in counts]
    full_map = dict(choices_map)
    for cd in extra_codes:
        codes.append(cd)
        counts[cd] = sum(1 for tk in tokens_per_row if cd in tk)
        full_map[cd] = cd

    rows = []
    for cd in codes:
        cnt = counts[cd]
        rows.append(
            {
                "Code": cd,
                item_col: full_map[cd],
                "Households (N)": int(cnt),
                sample_col: safe_rate(cnt, max(1, denom_n)),
                "Share of Respondents (%)": safe_rate(cnt, max(1, n_responded)),
                "Share of Total Mentions (%)": safe_rate(cnt, max(1, tot_mentions)),
            }
        )

    out = pd.DataFrame(rows)
    if not include_zero and len(out) > 0:
        out = out[out["Households (N)"] > 0]
    if len(out) > 0:
        out = out.sort_values(by=["Households (N)", "Code"], ascending=[False, True]).reset_index(drop=True)
    return out


@dataclass
class ProcessedSurveyData:
    """Container for cleaned survey tables and mandatory exclusion audit metrics."""

    df: pd.DataFrame
    elig_df: pd.DataFrame
    excluded_training_df: pd.DataFrame
    data_origin_note: str
    analysis_start_date: date | None
    n_raw_total: int
    n_training_excl: int
    n_pre_date_excl: int
    n_actual_pre_dedup: int
    n_duplicates_excl: int
    n_unique_actual: int
    n_consented: int
    n_eligible: int


def _is_yes_flag(series: pd.Series) -> pd.Series:
    """Match Kobo '1', 1, '1.0', or 'yes'/'true' flags safely."""
    cleaned = safe_chr_series(series).fillna("").str.lower()
    return cleaned.isin({"1", "1.0", "true", "yes"})


def process_survey_data(
    raw_df: pd.DataFrame,
    data_origin_note: str = "Live KoboToolbox API",
    analysis_start_date: date | None = DEFAULT_ANALYSIS_START_DATE,
) -> ProcessedSurveyData:
    """Clean raw Kobo submissions, strictly exclude training records, deduplicate, and engineer features."""
    if raw_df is None or len(raw_df) == 0:
        empty = pd.DataFrame()
        return ProcessedSurveyData(
            df=empty,
            elig_df=empty,
            excluded_training_df=empty,
            data_origin_note=data_origin_note,
            analysis_start_date=analysis_start_date,
            n_raw_total=0,
            n_training_excl=0,
            n_pre_date_excl=0,
            n_actual_pre_dedup=0,
            n_duplicates_excl=0,
            n_unique_actual=0,
            n_consented=0,
            n_eligible=0,
        )

    work = raw_df.copy().reset_index(drop=True)

    # Enumerator & training flags
    enumerator_clean = coalesce_series(
        get_col_chr(work, "enumerator"),
        get_col_chr(work, "facilitator"),
        get_col_chr(work, "username"),
        pd.Series(["Unknown"] * len(work), index=work.index, dtype=object),
    )
    survey_mode_raw = get_col_chr(work, "survey_mode")
    fallback_mode = enumerator_clean.map(lambda x: "training" if str(x).strip().lower() == "test" else "actual")
    survey_mode_clean = coalesce_series(survey_mode_raw, fallback_mode).astype(str).str.lower()

    is_training_col = get_col_chr(work, "is_training").fillna("0")
    is_training_flag = (
        is_training_col.isin({"1", "1.0", "true", "True"})
        | (survey_mode_clean == "training")
        | (enumerator_clean.astype(str).str.strip().str.lower() == "test")
    )

    start_dt = parse_flex_datetime(get_col_chr(work, "start"))
    end_dt = parse_flex_datetime(get_col_chr(work, "end"))
    sub_dt = parse_flex_datetime(get_col_chr(work, "_submission_time"))
    int_d = parse_flex_date(get_col_chr(work, "int_date"))
    today_d = parse_flex_date(get_col_chr(work, "today"))
    survey_date = coalesce_series(int_d, today_d, end_dt.dt.normalize(), start_dt.dt.normalize())

    row_num_str = pd.Series([str(i + 1) for i in range(len(work))], index=work.index, dtype=object)
    resp_id_clean = coalesce_series(
        get_col_chr(work, "resp_id"),
        get_col_chr(work, "instanceID"),
        get_col_chr(work, "_uuid"),
        row_num_str,
    )

    # Geography labels
    woreda_code = get_col_chr(work, "woreda")
    woreda_other = get_col_chr(work, "woreda_other")
    assigned_woreda = get_col_chr(work, "assigned_woreda_name")

    def _resolve_woreda(idx) -> str:
        wc = woreda_code.iat[idx]
        wo = woreda_other.iat[idx]
        aw = assigned_woreda.iat[idx]
        wc_str = wc if isinstance(wc, str) else None
        wo_str = wo if isinstance(wo, str) else None
        aw_str = aw if isinstance(aw, str) else None
        if wc_str == "other" and wo_str is not None:
            return f"Other: {wo_str}"
        if wc_str is not None and wc_str in WOREDA_LABELS:
            return WOREDA_LABELS[wc_str]
        if aw_str is not None:
            return aw_str
        if wc_str is not None:
            return wc_str
        return "Unknown"

    woreda_label = pd.Series([_resolve_woreda(i) for i in range(len(work))], index=work.index, dtype=object)
    kebele_label = coalesce_series(
        get_col_chr(work, "keb_name"),
        get_col_chr(work, "kebele_other"),
        get_col_chr(work, "kebele"),
        pd.Series(["Unknown"] * len(work), index=work.index, dtype=object),
    )

    # Consent & Eligibility
    has_consent = _is_yes_flag(get_col_chr(work, "consent"))
    is_deci_maker = _is_yes_flag(get_col_chr(work, "deci_maker"))
    has_knows_info = _is_yes_flag(get_col_chr(work, "knows_info"))
    is_eligible = _is_yes_flag(get_col_chr(work, "eligible")) | (has_consent & is_deci_maker & has_knows_info)

    # Verification metrics
    dur_calc_min = get_col_num_na(work, "interview_duration_min")
    dur_ts_min = pd.Series(np.nan, index=work.index, dtype="float64")
    ts_valid = start_dt.notna() & end_dt.notna()
    if ts_valid.any():
        dur_ts_min.loc[ts_valid] = np.round((end_dt[ts_valid] - start_dt[ts_valid]).dt.total_seconds() / 60.0, 1)
    duration_min = coalesce_series(dur_calc_min, dur_ts_min)

    start_lat = get_col_num_na(work, "consent_gps_latitude")
    start_lon = get_col_num_na(work, "consent_gps_longitude")
    start_acc = get_col_num_na(work, "consent_gps_precision")
    end_lat = get_col_num_na(work, "end_gps_latitude")
    end_lon = get_col_num_na(work, "end_gps_longitude")
    end_acc = get_col_num_na(work, "end_gps_precision")
    gps_drift_m = haversine_m(start_lat, start_lon, end_lat, end_lon)
    has_photo_consent = _is_yes_flag(get_col_chr(work, "photo_consent"))
    has_photo_file = get_col_chr(work, "farmer_photo").notna()

    work["enumerator_clean"] = enumerator_clean
    work["survey_mode_clean"] = survey_mode_clean
    work["is_training_flag"] = is_training_flag
    work["start_dt"] = start_dt
    work["end_dt"] = end_dt
    work["sub_dt"] = sub_dt
    work["survey_date"] = survey_date
    work["resp_id_clean"] = resp_id_clean
    work["woreda_code"] = woreda_code
    work["woreda_label"] = woreda_label
    work["kebele_label"] = kebele_label
    work["has_consent"] = has_consent
    work["is_deci_maker"] = is_deci_maker
    work["has_knows_info"] = has_knows_info
    work["is_eligible"] = is_eligible
    work["duration_min"] = duration_min
    work["start_lat"] = start_lat
    work["start_lon"] = start_lon
    work["start_acc"] = start_acc
    work["end_lat"] = end_lat
    work["end_lon"] = end_lon
    work["end_acc"] = end_acc
    work["gps_drift_m"] = gps_drift_m
    work["has_photo_consent"] = has_photo_consent
    work["has_photo_file"] = has_photo_file

    n_raw_total = len(work)
    excluded_training_df = work[work["is_training_flag"]].copy()
    n_training_excl = int(work["is_training_flag"].sum())

    # MANDATORY: Always exclude training / practice interviews from all analysis
    non_training = work[~work["is_training_flag"]].copy()

    if analysis_start_date is not None:
        start_ts = pd.Timestamp(analysis_start_date)
        pre_date_mask = non_training["survey_date"].notna() & (non_training["survey_date"] < start_ts)
        n_pre_date_excl = int(pre_date_mask.sum())
        df_window = non_training[~pre_date_mask].copy()
    else:
        n_pre_date_excl = 0
        df_window = non_training.copy()

    n_actual_pre_dedup = len(df_window)
    n_unique_ids = df_window["resp_id_clean"].nunique(dropna=False) if n_actual_pre_dedup > 0 else 0
    n_duplicates_excl = n_actual_pre_dedup - n_unique_ids

    # Deduplicate: prioritize eligible -> consented -> latest end_dt -> latest survey_date
    df = (
        df_window.sort_values(
            by=["is_eligible", "has_consent", "end_dt", "survey_date"],
            ascending=[False, False, False, False],
            na_position="last",
        )
        .drop_duplicates(subset=["resp_id_clean"], keep="first")
        .reset_index(drop=True)
    )

    # Engineer derived indicators across Sections 3-9
    df["age_num"] = get_col_num_na(df, "resp_age")
    df["hh_size_num"] = get_col_num_na(df, "hh_size")

    land_unit_col = get_col_chr(df, "land_unit").fillna("").str.lower()
    land_own_inp = get_col_num_na(df, "land_own_input")
    land_ha_raw = coalesce_series(get_col_num_na(df, "land_ha"), get_col_num_na(df, "land_own_total"))

    # 1 hectare = 4 Facasa/Fechasa (0.25 ha) and 4 Timad (0.25 ha)
    land_ha_num = land_ha_raw.copy()
    facasa_mask = (land_unit_col == "facasa") & land_own_inp.notna()
    timad_mask = (land_unit_col == "timad") & land_own_inp.notna()
    hectare_mask = (land_unit_col == "hectare") & land_own_inp.notna()
    land_ha_num = land_ha_num.where(~facasa_mask, land_own_inp * 0.25)
    land_ha_num = land_ha_num.where(~timad_mask, land_own_inp * 0.25)
    land_ha_num = land_ha_num.where(~hectare_mask, land_own_inp)
    df["land_ha_num"] = land_ha_num

    is_sm_col = get_col_num_na(df, "is_smallholder")
    df["is_smallholder_flag"] = np.where(
        land_ha_num.notna(),
        land_ha_num < 3.0,
        np.where(is_sm_col.notna(), is_sm_col == 1.0, False),
    )

    df["has_trees_flag"] = _is_yes_flag(get_col_chr(df, "has_trees"))
    df["max_add_cap_num"] = get_col_num_na(df, "max_additional_trees_capacity")

    # Section 6: Past planting
    planted_ly_flag = _is_yes_flag(get_col_chr(df, "planted_last_year"))
    wanted_ly_flag = _is_yes_flag(get_col_chr(df, "wanted_to_plant_last_year"))
    had_unmet_col = _is_yes_flag(get_col_chr(df, "had_unmet_demand_last_year"))
    lim_ly_col = _is_yes_flag(get_col_chr(df, "limitations_last_year"))
    df["planted_ly_flag"] = planted_ly_flag
    df["wanted_ly_flag"] = wanted_ly_flag
    df["unmet_demand_flag"] = had_unmet_col | (planted_ly_flag & lim_ly_col) | ((~planted_ly_flag) & wanted_ly_flag)

    tot_seedlings_ly = get_col_num_zero(df, "total_seedlings_last_year")
    df["tot_seedlings_ly"] = tot_seedlings_ly
    df["tot_paid_ly"] = get_col_num_zero(df, "total_paid_seedlings_last_year")
    df["any_paid_ly_flag"] = _is_yes_flag(get_col_chr(df, "any_paid_last_year"))
    df["any_free_ly_flag"] = _is_yes_flag(get_col_chr(df, "any_free_last_year"))
    df["tot_spent_ly_etb"] = get_col_num_zero(df, "total_spent_seedlings_last_year")

    past_survived_num = get_col_num_na(df, "past_survived_qty")
    df["past_survived_num"] = past_survived_num
    df["past_surv_rate"] = np.where(
        (tot_seedlings_ly > 0) & past_survived_num.notna(),
        np.clip(past_survived_num / tot_seedlings_ly.replace(0, np.nan), 0.0, 1.0),
        np.nan,
    )
    df["add_seedlings_wanted_num"] = get_col_num_na(df, "additional_seedlings_wanted")

    # Section 7: Extension & nursery
    df["has_da_flag"] = _is_yes_flag(get_col_chr(df, "has_da"))
    df["nursery_walk_num"] = get_col_num_na(df, "nursery_walk_minutes")

    # Section 9: Future Demand, WTP & Additionality
    wtp_clean = get_col_chr(df, "wtp")
    df["wtp_clean"] = wtp_clean
    df["is_cash_buyer"] = wtp_clean.fillna("") == "yes_pay"

    yr1_species_sum = get_col_num_zero(df, "total_planned_next_year")
    yr1_species_cost = get_col_num_zero(df, "total_planned_cost")
    confirm_dem_flag = get_col_chr(df, "confirm_total_demand").fillna("1").isin({"1", "1.0", "true", "yes"})
    revised_qty_num = get_col_num_na(df, "revised_total_qty")
    revised_bgt_num = get_col_num_na(df, "revised_total_budget")
    eff_buy_col = get_col_num_na(df, "effective_planned_buy_yr1")

    fallback_eff_buy = np.where(confirm_dem_flag, yr1_species_sum, revised_qty_num.fillna(0.0))
    df["yr1_species_sum"] = yr1_species_sum
    df["yr1_species_cost"] = yr1_species_cost
    df["confirm_dem_flag"] = confirm_dem_flag
    df["revised_qty_num"] = revised_qty_num
    df["revised_bgt_num"] = revised_bgt_num
    df["eff_buy_yr1"] = coalesce_series(eff_buy_col, pd.Series(fallback_eff_buy, index=df.index, dtype="float64"))
    df["eff_budget_yr1"] = np.where((~confirm_dem_flag) & revised_bgt_num.notna(), revised_bgt_num, yr1_species_cost)
    df["free_yr1_num"] = get_col_num_zero(df, "total_planned_free_yr1")
    df["net_inc_yr1"] = get_col_num_zero(df, "net_incremental_seedlings_yr1")
    df["y2_y3_annual_num"] = get_col_num_zero(df, "future_y2_y3_annual_buy_qty")
    df["y2_y3_total_num"] = get_col_num_zero(df, "planned_buy_y2_y3_total")
    df["tot_3yr_buy"] = get_col_num_zero(df, "total_3yr_planned_buy")
    df["tot_3yr_free"] = get_col_num_zero(df, "total_3yr_planned_free")
    df["net_inc_3yr"] = get_col_num_zero(df, "net_3yr_incremental_seedlings")

    # Section 5: 16 species inventory & richness
    cur_sp_col = get_col_chr(df, "cur_species")
    has_cur_cols = []
    cnt_num_cols = []
    for sp in SPECIES_16_CODES:
        cnt_col = f"cnt_{sp}_num"
        has_col = f"has_cur_{sp}"
        df[cnt_col] = get_col_num_zero(df, f"cnt_{sp}")
        df[has_col] = (df[cnt_col] > 0) | has_token(cur_sp_col, sp)
        cnt_num_cols.append(cnt_col)
        has_cur_cols.append(has_col)

    df["cur_species_richness"] = df[has_cur_cols].sum(axis=1)
    df["cur_trees_total"] = df[cnt_num_cols].sum(axis=1)

    elig_df = df[df["is_eligible"]].copy().reset_index(drop=True)

    return ProcessedSurveyData(
        df=df,
        elig_df=elig_df,
        excluded_training_df=excluded_training_df,
        data_origin_note=data_origin_note,
        analysis_start_date=analysis_start_date,
        n_raw_total=n_raw_total,
        n_training_excl=n_training_excl,
        n_pre_date_excl=n_pre_date_excl,
        n_actual_pre_dedup=n_actual_pre_dedup,
        n_duplicates_excl=n_duplicates_excl,
        n_unique_actual=len(df),
        n_consented=int(df["has_consent"].sum()),
        n_eligible=len(elig_df),
    )
