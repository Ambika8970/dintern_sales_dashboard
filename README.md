# Interactive Sales Dashboard

An interactive sales analytics dashboard built with **Python**, **Pandas**, **Plotly**, and **Streamlit**. It demonstrates an end-to-end analytics workflow: loading raw transactional data, cleaning dirty records with full audit tracking, reconciling cleaned metrics against raw CSV totals, and visualizing performance through dynamic filters and charts.

## Features

- **Synthetic Dataset (`sales_data.csv`)**: 500 realistic order rows spanning **2025–2026** across 5 product categories and 4 regions, including intentional dirty entries for cleaning demonstrations.
- **Automated Data Cleaning Pipeline**:
  - Standardizes leading/trailing whitespace and inconsistent casing (e.g., `"  electronics "` → `"Electronics"`).
  - Removes exact duplicate rows and duplicate `Order_ID` entries.
  - Parses and drops invalid or missing `Order_Date` values.
  - Removes rows missing required text fields (`Order_ID`, `Category`, `Product_Name`, `Region`).
  - Drops missing, non-numeric, or non-positive (`<= 0`) `Quantity` and `Unit_Price` rows.
  - Computes `Revenue = Quantity * Unit_Price` and derives monthly time buckets (`Order_Month`).
- **Interactive Sidebar Filters**:
  - **Date Range** picker (inclusive start and end dates).
  - **Category** multi-select filter (single or multiple categories).
- **Dynamic KPI Cards & Charts**:
  - **Monthly Revenue Trend** (interactive line chart with order-count tooltips).
  - **Revenue by Category** (bar chart sorted by revenue).
  - **Top 5 Products by Revenue** (horizontal bar chart showing category, units sold, and orders).
- **Data Validation & Audit Section**:
  - Side-by-side comparison table: **Raw CSV** vs. **Cleaned Dataset** vs. **Current Filtered View**.
  - Automated revenue reconciliation check verifying that `Cleaned Revenue + Removed Rows Raw Revenue == Raw CSV Revenue`.
  - Step-by-step audit log, expandable viewer for removed dirty rows (with `Rejection_Reason`), and CSV download for filtered clean orders.
- **Graceful Empty-State Handling**:
  - Zero-result filters, empty category selections, and inverted date ranges display clear guidance without crashes, `NaN`, or division-by-zero errors.

## KPI Definitions

| KPI | Formula | Description |
| :--- | :--- | :--- |
| **Total Revenue** | `sum(Quantity * Unit_Price)` | Total sales value across all valid orders in the active filter selection. |
| **Order Count** | `count(Order_ID)` | Number of unique, valid orders in the active filter selection. |
| **Average Order Value (AOV)** | `Total Revenue / Order Count` | Average revenue generated per order (safely returns `$0.00` when order count is `0`). |

## Dataset Schema (`sales_data.csv`)

| Column | Type | Description |
| :--- | :--- | :--- |
| `Order_ID` | string | Unique order identifier (e.g., `ORD-1001`). |
| `Order_Date` | date (`YYYY-MM-DD`) | Transaction date spanning 2025–2026. |
| `Category` | string | `Electronics`, `Clothing`, `Home & Kitchen`, `Books`, or `Sports`. |
| `Product_Name` | string | Product name (30 products total, 6 per category). |
| `Quantity` | integer | Number of units ordered (positive integer after cleaning). |
| `Unit_Price` | float | Unit price in USD (positive value rounded to 2 decimals). |
| `Region` | string | Sales region (`North`, `South`, `East`, `West`). |

### Included Dirty Entries (for Demonstration)

Out of **500** total rows in `sales_data.csv`, **14** rows are intentionally invalid and removed during cleaning, leaving **486** valid orders (plus **3** valid rows with whitespace/casing issues standardized in place):

- 4 exact duplicate rows
- 2 missing `Quantity` values
- 2 missing `Unit_Price` values
- 1 negative `Quantity` (`-2`)
- 1 zero `Unit_Price` (`0.00`)
- 1 missing `Category`
- 1 missing `Product_Name`
- 1 missing `Region`
- 1 malformed `Order_Date` (`invalid-date`)
- 3 valid rows with leading/trailing spaces or lowercase text in `Category`/`Region`

## Project Structure

```text
dintern_sales_dashboard/
├── app.py              # Streamlit dashboard & data cleaning pipeline
├── generate_data.py    # Reproducible synthetic dataset generator (seed=42)
├── sales_data.csv      # 500-row synthetic dataset with dirty entries
├── requirements.txt    # Python dependencies
└── README.md           # Project documentation
```

## How to Run

1. **Create and activate a virtual environment** (recommended; Python 3.10–3.13 works best for prebuilt wheels):

   ```bash
   python -m venv .venv
   # Windows (PowerShell):
   .venv\Scripts\Activate.ps1
   # macOS / Linux:
   source .venv/bin/activate
   ```

2. **Install dependencies**:

   ```bash
   pip install -r requirements.txt
   ```

3. **Run the Streamlit dashboard**:

   ```bash
   streamlit run app.py
   ```

   Streamlit will open the dashboard automatically in your browser (typically at `http://localhost:8501`).

4. *(Optional)* **Regenerate `sales_data.csv`**:

   ```bash
   python generate_data.py
   ```
