"""Interactive Sales Dashboard built with Python, Pandas, Plotly, and Streamlit."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd
import plotly.express as px
import streamlit as st

DATA_PATH = Path(__file__).resolve().parent / "sales_data.csv"
REQUIRED_COLUMNS = [
    "Order_ID",
    "Order_Date",
    "Category",
    "Product_Name",
    "Quantity",
    "Unit_Price",
    "Region",
]
TEXT_COLUMNS = ["Order_ID", "Category", "Product_Name", "Region"]

CATEGORY_COLORS = {
    "Electronics": "#2563EB",
    "Clothing": "#7C3AED",
    "Home & Kitchen": "#059669",
    "Books": "#D97706",
    "Sports": "#DC2626",
}


@dataclass
class CleaningResult:
    """Outputs and audit metadata produced by the data cleaning pipeline."""

    raw_df: pd.DataFrame
    clean_df: pd.DataFrame
    removed_df: pd.DataFrame
    audit_steps: list[dict[str, Any]]
    raw_metrics: dict[str, float | int]
    clean_metrics: dict[str, float | int]


def _standardize_text_series(series: pd.Series, title_case: bool = False) -> pd.Series:
    """Trim whitespace and normalize blank strings to NA; optionally apply title case."""
    cleaned = series.astype("string").str.strip()
    cleaned = cleaned.replace("", pd.NA)
    if title_case:
        cleaned = cleaned.str.title()
    return cleaned


def _compute_raw_metrics(raw_df: pd.DataFrame) -> dict[str, float | int]:
    """Compute naive raw CSV totals before cleaning for side-by-side reconciliation."""
    raw_qty = pd.to_numeric(raw_df["Quantity"], errors="coerce")
    raw_price = pd.to_numeric(raw_df["Unit_Price"], errors="coerce")
    raw_revenue_series = (raw_qty * raw_price).round(2)

    raw_rows = int(len(raw_df))
    raw_units = float(raw_qty.fillna(0).sum())
    raw_total_revenue = float(raw_revenue_series.fillna(0).sum())
    raw_aov = raw_total_revenue / raw_rows if raw_rows > 0 else 0.0
    missing_cells = int(
        raw_df.replace(r"^\s*$", pd.NA, regex=True).isna().sum().sum()
    )
    duplicate_rows = int(raw_df.duplicated().sum())

    return {
        "rows": raw_rows,
        "units": raw_units,
        "revenue": round(raw_total_revenue, 2),
        "aov": round(raw_aov, 2),
        "missing_cells": missing_cells,
        "duplicate_rows": duplicate_rows,
    }


def _record_removed(
    df: pd.DataFrame, mask: pd.Series, reason: str, bucket: list[pd.DataFrame]
) -> pd.DataFrame:
    """Capture rows matching mask with a rejection reason and return the remaining rows."""
    if mask.any():
        dropped = df.loc[mask].copy()
        dropped["Rejection_Reason"] = reason
        bucket.append(dropped)
    return df.loc[~mask].copy()


def load_raw_data(csv_path: Path = DATA_PATH) -> pd.DataFrame:
    """Read the raw CSV preserving original string values for faithful auditing."""
    if not csv_path.exists():
        raise FileNotFoundError(
            f"Dataset not found at '{csv_path}'. Run 'python generate_data.py' to create it."
        )
    raw_df = pd.read_csv(csv_path, dtype=str, keep_default_na=True)
    missing_cols = [c for c in REQUIRED_COLUMNS if c not in raw_df.columns]
    if missing_cols:
        raise ValueError(f"CSV is missing required columns: {', '.join(missing_cols)}")
    return raw_df[REQUIRED_COLUMNS].copy()


def clean_sales_data(raw_df: pd.DataFrame) -> CleaningResult:
    """Clean raw sales records, compute Revenue, and build a full validation audit."""
    raw_metrics = _compute_raw_metrics(raw_df)
    df = raw_df.copy()
    removed_parts: list[pd.DataFrame] = []
    audit_steps: list[dict[str, Any]] = []

    # 1. Standardize whitespace and casing on text columns
    before_std = df[TEXT_COLUMNS].copy()
    df["Order_ID"] = _standardize_text_series(df["Order_ID"])
    df["Category"] = _standardize_text_series(df["Category"], title_case=True)
    df["Region"] = _standardize_text_series(df["Region"], title_case=True)
    df["Product_Name"] = _standardize_text_series(df["Product_Name"])
    standardized_count = int(
        (
            (before_std["Category"].fillna("") != df["Category"].fillna(""))
            | (before_std["Region"].fillna("") != df["Region"].fillna(""))
            | (before_std["Product_Name"].fillna("") != df["Product_Name"].fillna(""))
            | (before_std["Order_ID"].fillna("") != df["Order_ID"].fillna(""))
        ).sum()
    )
    audit_steps.append(
        {
            "Step": "1. Standardize text (trim whitespace & casing)",
            "Rows Affected": standardized_count,
            "Action": "Fixed in place",
        }
    )

    # 2. Remove exact duplicate rows and duplicate Order_IDs (keeping first occurrence)
    dup_mask = df.duplicated(keep="first")
    dup_order_mask = (~dup_mask) & df["Order_ID"].notna() & df.duplicated(subset=["Order_ID"], keep="first")
    total_dup_mask = dup_mask | dup_order_mask
    dup_count = int(total_dup_mask.sum())
    df = _record_removed(df, dup_mask, "Exact duplicate row", removed_parts)
    df = _record_removed(
        df,
        df["Order_ID"].notna() & df.duplicated(subset=["Order_ID"], keep="first"),
        "Duplicate Order_ID",
        removed_parts,
    )
    audit_steps.append(
        {
            "Step": "2. Remove duplicate rows / Order_IDs",
            "Rows Affected": dup_count,
            "Action": "Removed",
        }
    )

    # 3. Parse Order_Date and drop invalid/missing dates
    parsed_dates = pd.to_datetime(df["Order_Date"], errors="coerce")
    bad_date_mask = parsed_dates.isna()
    bad_date_count = int(bad_date_mask.sum())
    df = _record_removed(df, bad_date_mask, "Invalid or missing Order_Date", removed_parts)
    df["Order_Date"] = pd.to_datetime(df["Order_Date"], errors="coerce")
    audit_steps.append(
        {
            "Step": "3. Remove invalid or missing Order_Date",
            "Rows Affected": bad_date_count,
            "Action": "Removed",
        }
    )

    # 4. Drop rows missing required text fields
    missing_text_mask = df[TEXT_COLUMNS].isna().any(axis=1)
    missing_text_count = int(missing_text_mask.sum())
    if missing_text_count > 0:
        for col in TEXT_COLUMNS:
            col_mask = df[col].isna()
            df = _record_removed(df, col_mask, f"Missing {col}", removed_parts)
    audit_steps.append(
        {
            "Step": "4. Remove missing Category / Product / Region / ID",
            "Rows Affected": missing_text_count,
            "Action": "Removed",
        }
    )

    # 5. Parse numeric columns and drop missing/non-numeric entries
    qty_num = pd.to_numeric(df["Quantity"], errors="coerce")
    price_num = pd.to_numeric(df["Unit_Price"], errors="coerce")
    missing_qty_mask = qty_num.isna()
    missing_price_mask = (~missing_qty_mask) & price_num.isna()
    missing_num_count = int((missing_qty_mask | missing_price_mask).sum())
    df = _record_removed(df, missing_qty_mask, "Missing or non-numeric Quantity", removed_parts)
    price_num = pd.to_numeric(df["Unit_Price"], errors="coerce")
    df = _record_removed(df, price_num.isna(), "Missing or non-numeric Unit_Price", removed_parts)
    audit_steps.append(
        {
            "Step": "5. Remove missing / non-numeric Quantity or Unit_Price",
            "Rows Affected": missing_num_count,
            "Action": "Removed",
        }
    )

    # 6. Drop non-positive Quantity or Unit_Price
    df["Quantity"] = pd.to_numeric(df["Quantity"], errors="raise")
    df["Unit_Price"] = pd.to_numeric(df["Unit_Price"], errors="raise")
    bad_qty_mask = df["Quantity"] <= 0
    bad_price_mask = (~bad_qty_mask) & (df["Unit_Price"] <= 0)
    bad_num_count = int((bad_qty_mask | bad_price_mask).sum())
    df = _record_removed(df, bad_qty_mask, "Non-positive Quantity (<= 0)", removed_parts)
    df = _record_removed(df, df["Unit_Price"] <= 0, "Non-positive Unit_Price (<= 0)", removed_parts)
    audit_steps.append(
        {
            "Step": "6. Remove non-positive Quantity or Unit_Price",
            "Rows Affected": bad_num_count,
            "Action": "Removed",
        }
    )

    # Finalize clean types and derived fields
    df["Order_ID"] = df["Order_ID"].astype(str)
    df["Category"] = df["Category"].astype(str)
    df["Product_Name"] = df["Product_Name"].astype(str)
    df["Region"] = df["Region"].astype(str)
    df["Quantity"] = df["Quantity"].round().astype(int)
    df["Unit_Price"] = df["Unit_Price"].round(2)
    df["Revenue"] = (df["Quantity"] * df["Unit_Price"]).round(2)
    df["Order_Month"] = df["Order_Date"].dt.to_period("M").dt.to_timestamp()
    df = df.sort_values(["Order_Date", "Order_ID"]).reset_index(drop=True)

    if removed_parts:
        removed_df = pd.concat(removed_parts, ignore_index=True)
        removed_df["Order_Date"] = removed_df["Order_Date"].apply(
            lambda v: v.strftime("%Y-%m-%d")
            if isinstance(v, pd.Timestamp)
            else ("" if pd.isna(v) else str(v))
        )
        removed_df = removed_df.fillna("").astype(str)
    else:
        removed_df = pd.DataFrame(columns=REQUIRED_COLUMNS + ["Rejection_Reason"])

    clean_kpis = compute_kpis(df)
    clean_metrics = {
        "rows": clean_kpis["order_count"],
        "units": clean_kpis["total_units"],
        "revenue": clean_kpis["total_revenue"],
        "aov": clean_kpis["aov"],
        "missing_cells": int(df[REQUIRED_COLUMNS].isna().sum().sum()),
        "duplicate_rows": int(df.duplicated(subset=["Order_ID"]).sum()),
    }

    return CleaningResult(
        raw_df=raw_df,
        clean_df=df,
        removed_df=removed_df,
        audit_steps=audit_steps,
        raw_metrics=raw_metrics,
        clean_metrics=clean_metrics,
    )


@st.cache_data(show_spinner=False)
def load_and_clean_data(csv_path_str: str) -> CleaningResult:
    """Cached wrapper loading and cleaning the CSV dataset."""
    raw_df = load_raw_data(Path(csv_path_str))
    return clean_sales_data(raw_df)


def filter_sales_data(
    df: pd.DataFrame,
    start_date: date | None,
    end_date: date | None,
    selected_categories: list[str],
) -> pd.DataFrame:
    """Filter cleaned sales records by inclusive date range and selected categories."""
    if df.empty or not selected_categories or start_date is None or end_date is None:
        return df.iloc[0:0].copy()
    if start_date > end_date:
        return df.iloc[0:0].copy()

    date_mask = (df["Order_Date"].dt.date >= start_date) & (df["Order_Date"].dt.date <= end_date)
    cat_mask = df["Category"].isin(selected_categories)
    return df.loc[date_mask & cat_mask].copy()


def compute_kpis(df: pd.DataFrame) -> dict[str, float | int]:
    """Compute Total Revenue, Order Count, Total Units, and Average Order Value safely."""
    if df.empty:
        return {
            "total_revenue": 0.0,
            "order_count": 0,
            "total_units": 0,
            "aov": 0.0,
        }
    total_revenue = round(float(df["Revenue"].sum()), 2)
    order_count = int(len(df))
    total_units = int(df["Quantity"].sum())
    aov = round(total_revenue / order_count, 2) if order_count > 0 else 0.0
    return {
        "total_revenue": total_revenue,
        "order_count": order_count,
        "total_units": total_units,
        "aov": aov,
    }


def build_validation_table(
    raw_metrics: dict[str, float | int],
    clean_metrics: dict[str, float | int],
    filtered_kpis: dict[str, float | int],
) -> pd.DataFrame:
    """Build a reconciliation table comparing Raw CSV, Cleaned Data, and Filtered View."""
    rev_diff = round(float(clean_metrics["revenue"]) - float(raw_metrics["revenue"]), 2)
    row_diff = int(clean_metrics["rows"]) - int(raw_metrics["rows"])
    unit_diff = int(round(float(clean_metrics["units"]) - float(raw_metrics["units"])))

    return pd.DataFrame(
        [
            {
                "Metric": "Row / Order Count",
                "Raw CSV (Uncleaned)": f"{int(raw_metrics['rows']):,}",
                "Cleaned Dataset": f"{int(clean_metrics['rows']):,}",
                "Clean vs. Raw Delta": f"{row_diff:+,}",
                "Current Filtered View": f"{int(filtered_kpis['order_count']):,}",
            },
            {
                "Metric": "Total Units Sold",
                "Raw CSV (Uncleaned)": f"{int(round(float(raw_metrics['units']))):,}",
                "Cleaned Dataset": f"{int(clean_metrics['units']):,}",
                "Clean vs. Raw Delta": f"{unit_diff:+,}",
                "Current Filtered View": f"{int(filtered_kpis['total_units']):,}",
            },
            {
                "Metric": "Total Revenue",
                "Raw CSV (Uncleaned)": f"${float(raw_metrics['revenue']):,.2f}",
                "Cleaned Dataset": f"${float(clean_metrics['revenue']):,.2f}",
                "Clean vs. Raw Delta": format_currency_delta(rev_diff),
                "Current Filtered View": f"${float(filtered_kpis['total_revenue']):,.2f}",
            },
            {
                "Metric": "Average Order Value (AOV)",
                "Raw CSV (Uncleaned)": f"${float(raw_metrics['aov']):,.2f}",
                "Cleaned Dataset": f"${float(clean_metrics['aov']):,.2f}",
                "Clean vs. Raw Delta": format_currency_delta(
                    float(clean_metrics["aov"]) - float(raw_metrics["aov"])
                ),
                "Current Filtered View": f"${float(filtered_kpis['aov']):,.2f}",
            },
            {
                "Metric": "Missing Cells",
                "Raw CSV (Uncleaned)": f"{int(raw_metrics['missing_cells']):,}",
                "Cleaned Dataset": f"{int(clean_metrics['missing_cells']):,}",
                "Clean vs. Raw Delta": f"{int(clean_metrics['missing_cells']) - int(raw_metrics['missing_cells']):+,}",
                "Current Filtered View": "0",
            },
            {
                "Metric": "Duplicate Rows / IDs",
                "Raw CSV (Uncleaned)": f"{int(raw_metrics['duplicate_rows']):,}",
                "Cleaned Dataset": f"{int(clean_metrics['duplicate_rows']):,}",
                "Clean vs. Raw Delta": f"{int(clean_metrics['duplicate_rows']) - int(raw_metrics['duplicate_rows']):+,}",
                "Current Filtered View": "0",
            },
        ]
    )


def format_currency_delta(value: float) -> str:
    """Format a signed dollar variance cleanly as +$X.XX or -$X.XX."""
    sign = "+" if value >= 0 else "-"
    return f"{sign}${abs(value):,.2f}"


def render_charts(filtered_df: pd.DataFrame) -> None:
    """Render the three required interactive Plotly charts."""
    # Chart 1: Monthly Revenue Trend (full width)
    monthly = (
        filtered_df.groupby("Order_Month", as_index=False)
        .agg(Revenue=("Revenue", "sum"), Orders=("Order_ID", "count"))
        .sort_values("Order_Month")
    )
    monthly["Month_Label"] = monthly["Order_Month"].dt.strftime("%b %Y")

    fig_trend = px.line(
        monthly,
        x="Order_Month",
        y="Revenue",
        markers=True,
        title="Monthly Revenue Trend",
        labels={"Order_Month": "Month", "Revenue": "Revenue ($)"},
        custom_data=["Month_Label", "Orders"],
    )
    fig_trend.update_traces(
        line=dict(color="#2563EB", width=3),
        marker=dict(size=7, color="#1D4ED8"),
        hovertemplate=(
            "<b>%{customdata[0]}</b><br>"
            "Revenue: $%{y:,.2f}<br>"
            "Orders: %{customdata[1]:,}<extra></extra>"
        ),
    )
    fig_trend.update_layout(
        height=370,
        hovermode="x unified",
        margin=dict(l=10, r=10, t=50, b=10),
        yaxis_tickprefix="$",
        yaxis_tickformat=",.0f",
        xaxis_tickformat="%b %Y",
    )
    st.plotly_chart(fig_trend, width="stretch")

    # Chart 2 & Chart 3 side by side
    col_cat, col_prod = st.columns(2)

    with col_cat:
        by_category = (
            filtered_df.groupby("Category", as_index=False)
            .agg(Revenue=("Revenue", "sum"), Orders=("Order_ID", "count"), Units=("Quantity", "sum"))
            .sort_values("Revenue", ascending=False)
        )
        fig_cat = px.bar(
            by_category,
            x="Category",
            y="Revenue",
            color="Category",
            color_discrete_map=CATEGORY_COLORS,
            title="Revenue by Category",
            labels={"Revenue": "Revenue ($)", "Category": "Category"},
            custom_data=["Orders", "Units"],
            text_auto="$.2s",
        )
        fig_cat.update_traces(
            textposition="outside",
            hovertemplate=(
                "<b>%{x}</b><br>"
                "Revenue: $%{y:,.2f}<br>"
                "Orders: %{customdata[0]:,}<br>"
                "Units Sold: %{customdata[1]:,}<extra></extra>"
            ),
        )
        fig_cat.update_layout(
            height=380,
            showlegend=False,
            margin=dict(l=10, r=10, t=50, b=10),
            yaxis_tickprefix="$",
            yaxis_tickformat=",.0f",
        )
        st.plotly_chart(fig_cat, width="stretch")

    with col_prod:
        top_products = (
            filtered_df.groupby(["Product_Name", "Category"], as_index=False)
            .agg(Revenue=("Revenue", "sum"), Units=("Quantity", "sum"), Orders=("Order_ID", "count"))
            .sort_values("Revenue", ascending=False)
            .head(5)
            .sort_values("Revenue", ascending=True)
        )
        fig_prod = px.bar(
            top_products,
            x="Revenue",
            y="Product_Name",
            color="Category",
            color_discrete_map=CATEGORY_COLORS,
            orientation="h",
            title="Top 5 Products by Revenue",
            labels={"Revenue": "Revenue ($)", "Product_Name": "Product"},
            custom_data=["Category", "Units", "Orders"],
            text_auto="$.2s",
        )
        fig_prod.update_traces(
            textposition="outside",
            hovertemplate=(
                "<b>%{y}</b><br>"
                "Category: %{customdata[0]}<br>"
                "Revenue: $%{x:,.2f}<br>"
                "Units Sold: %{customdata[1]:,}<br>"
                "Orders: %{customdata[2]:,}<extra></extra>"
            ),
        )
        fig_prod.update_layout(
            height=380,
            margin=dict(l=10, r=10, t=50, b=10),
            xaxis_tickprefix="$",
            xaxis_tickformat=",.0f",
            yaxis_title="",
            legend=dict(orientation="h", yanchor="bottom", y=-0.28, xanchor="center", x=0.5),
        )
        st.plotly_chart(fig_prod, width="stretch")


def render_validation_section(result: CleaningResult, filtered_df: pd.DataFrame) -> None:
    """Render the data cleaning audit and raw-vs-cleaned reconciliation panel."""
    st.divider()
    st.subheader("Data Validation & Cleaning Audit")
    st.caption(
        "Reconciles the raw CSV file against the cleaned dataset used by the dashboard "
        "and the currently filtered view."
    )

    filtered_kpis = compute_kpis(filtered_df)
    validation_df = build_validation_table(
        result.raw_metrics, result.clean_metrics, filtered_kpis
    )

    raw_rev = float(result.raw_metrics["revenue"])
    clean_rev = float(result.clean_metrics["revenue"])
    rev_variance = round(clean_rev - raw_rev, 2)
    removed_count = int(len(result.removed_df))

    # Recompute parseable revenue contributed strictly by removed rows to verify reconciliation
    removed_qty = pd.to_numeric(result.removed_df["Quantity"], errors="coerce").fillna(0)
    removed_price = pd.to_numeric(result.removed_df["Unit_Price"], errors="coerce").fillna(0)
    removed_raw_rev = round(float((removed_qty * removed_price).sum()), 2)
    reconciliation_gap = round((clean_rev + removed_raw_rev) - raw_rev, 2)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Raw CSV Rows", f"{int(result.raw_metrics['rows']):,}")
    c2.metric(
        "Cleaned Valid Rows",
        f"{int(result.clean_metrics['rows']):,}",
        delta=f"-{removed_count} removed",
        delta_color="inverse",
    )
    c3.metric(
        "Clean vs. Raw Revenue",
        format_currency_delta(rev_variance),
        help="Difference between cleaned revenue and naive raw CSV (Quantity × Unit_Price) sum.",
    )
    c4.metric(
        "Reconciliation Check",
        "Passed" if abs(reconciliation_gap) < 0.01 else "Review",
        delta=f"Gap: {format_currency_delta(reconciliation_gap)}",
        delta_color="off",
    )

    st.dataframe(validation_df, width="stretch", hide_index=True)

    col_audit, col_removed = st.columns([1, 1.35])
    with col_audit:
        st.markdown("**Cleaning Pipeline Steps**")
        audit_df = pd.DataFrame(result.audit_steps)
        st.dataframe(audit_df, width="stretch", hide_index=True)

    with col_removed:
        with st.expander(f"Inspect Removed / Dirty Rows ({removed_count})", expanded=False):
            if result.removed_df.empty:
                st.success("No dirty rows were removed.")
            else:
                st.dataframe(result.removed_df, width="stretch", hide_index=True)

    with st.expander(f"Preview Filtered Clean Orders ({len(filtered_df):,})", expanded=False):
        if filtered_df.empty:
            st.info("No orders match the current filter selection.")
        else:
            display_df = filtered_df.drop(columns=["Order_Month"]).copy()
            display_df["Order_Date"] = display_df["Order_Date"].dt.strftime("%Y-%m-%d")
            st.dataframe(display_df, width="stretch", hide_index=True)
            csv_bytes = display_df.to_csv(index=False).encode("utf-8")
            st.download_button(
                label="Download Filtered Orders (CSV)",
                data=csv_bytes,
                file_name="filtered_sales_data.csv",
                mime="text/csv",
            )


def main() -> None:
    st.set_page_config(
        page_title="Interactive Sales Dashboard",
        page_icon="📊",
        layout="wide",
    )

    st.markdown(
        """
        <style>
        .block-container {
            padding-top: 1.5rem;
            padding-bottom: 2.5rem;
        }
        div[data-testid="stMetric"] {
            border: 1px solid rgba(128, 128, 128, 0.25);
            border-radius: 10px;
            padding: 1rem 1.25rem;
            background-color: rgba(128, 128, 128, 0.04);
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    try:
        result = load_and_clean_data(str(DATA_PATH))
    except (FileNotFoundError, ValueError) as exc:
        st.error(str(exc))
        st.stop()

    clean_df = result.clean_df
    all_categories = sorted(clean_df["Category"].unique().tolist())
    min_date = clean_df["Order_Date"].min().date()
    max_date = clean_df["Order_Date"].max().date()

    # Header
    st.title("Interactive Sales Dashboard")
    st.caption(
        f"Exploring cleaned sales performance from {min_date.strftime('%b %d, %Y')} "
        f"to {max_date.strftime('%b %d, %Y')} across {len(all_categories)} categories."
    )

    # Sidebar filters
    st.sidebar.header("Filters")
    date_selection = st.sidebar.date_input(
        "Date Range",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
        help="Select a start and end date to filter orders.",
    )

    if isinstance(date_selection, tuple) and len(date_selection) == 2:
        start_date, end_date = date_selection
    elif isinstance(date_selection, tuple) and len(date_selection) == 1:
        start_date = end_date = date_selection[0]
        st.sidebar.info("Select an end date to complete the range.")
    else:
        start_date = end_date = date_selection

    selected_categories = st.sidebar.multiselect(
        "Category",
        options=all_categories,
        default=all_categories,
        placeholder="Choose one or more categories",
        help="Filter the dashboard to one or multiple product categories.",
    )

    st.sidebar.divider()
    st.sidebar.markdown("**Dataset Summary**")
    st.sidebar.write(f"- Raw rows loaded: **{int(result.raw_metrics['rows']):,}**")
    st.sidebar.write(f"- Valid clean orders: **{int(result.clean_metrics['rows']):,}**")
    st.sidebar.write(f"- Dirty rows removed: **{len(result.removed_df):,}**")

    # Apply filters
    filtered_df = filter_sales_data(clean_df, start_date, end_date, selected_categories)
    kpis = compute_kpis(filtered_df)
    clean_total_rev = float(result.clean_metrics["revenue"])
    rev_share_pct = (kpis["total_revenue"] / clean_total_rev * 100.0) if clean_total_rev > 0 else 0.0

    # Top KPI cards
    kpi_col1, kpi_col2, kpi_col3 = st.columns(3)
    with kpi_col1:
        st.metric(
            label="Total Revenue",
            value=f"${kpis['total_revenue']:,.2f}",
            delta=f"{rev_share_pct:.1f}% of cleaned total",
            delta_color="off",
        )
    with kpi_col2:
        st.metric(
            label="Order Count",
            value=f"{kpis['order_count']:,}",
            delta=f"{kpis['total_units']:,} units sold",
            delta_color="off",
        )
    with kpi_col3:
        st.metric(
            label="Average Order Value (AOV)",
            value=f"${kpis['aov']:,.2f}",
            delta=f"Overall: ${float(result.clean_metrics['aov']):,.2f}",
            delta_color="off",
        )

    st.write("")

    # Graceful empty-state handling
    if start_date > end_date:
        st.warning(
            "The selected start date is after the end date. Please adjust the **Date Range** "
            "in the sidebar to view sales metrics and charts."
        )
    elif not selected_categories:
        st.info(
            "No categories are currently selected. Choose at least one **Category** in the "
            "sidebar to populate the charts."
        )
    elif filtered_df.empty:
        st.warning(
            "No orders match the selected filters "
            f"({start_date.isoformat()} to {end_date.isoformat()} for "
            f"{', '.join(selected_categories)}). Try expanding the date range or selecting "
            "additional categories."
        )
    else:
        render_charts(filtered_df)

    # Always render Data Validation section so reconciliation remains accessible
    render_validation_section(result, filtered_df)


if __name__ == "__main__":
    main()
