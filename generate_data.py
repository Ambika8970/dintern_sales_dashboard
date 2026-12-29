"""Generate a realistic synthetic sales dataset (sales_data.csv) with 500 rows.

Includes a small set of realistic dirty entries (exact duplicates, missing values,
invalid numeric values, malformed date, and inconsistent whitespace/casing) to
demonstrate data cleaning and validation in the Streamlit dashboard.
"""

from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from pathlib import Path

OUTPUT_PATH = Path(__file__).parent / "sales_data.csv"
TOTAL_ROWS = 500
SEED = 42

PRODUCT_CATALOG: dict[str, list[tuple[str, float, int, int]]] = {
    # Category: [(Product_Name, base_price, min_qty, max_qty), ...]
    "Electronics": [
        ("Wireless Noise-Canceling Headphones", 179.99, 1, 2),
        ("USB-C Docking Station", 89.50, 1, 3),
        ("27-inch QHD Monitor", 289.00, 1, 2),
        ("Mechanical Keyboard", 119.99, 1, 3),
        ("Portable Bluetooth Speaker", 64.99, 1, 4),
        ("Smart Fitness Watch", 199.00, 1, 2),
    ],
    "Clothing": [
        ("Merino Wool Crewneck Sweater", 78.00, 1, 4),
        ("Waterproof Shell Jacket", 124.50, 1, 3),
        ("Slim Fit Chino Pants", 54.99, 1, 5),
        ("Organic Cotton T-Shirt", 24.99, 1, 6),
        ("Running Sneakers", 94.00, 1, 3),
        ("Linen Button-Down Shirt", 49.50, 1, 4),
    ],
    "Home & Kitchen": [
        ("Stainless Steel Pour-Over Kettle", 58.00, 1, 3),
        ("Cast Iron Skillet (12-inch)", 46.99, 1, 3),
        ("HEPA Air Purifier", 159.00, 1, 2),
        ("Bamboo Cutting Board Set", 34.50, 1, 4),
        ("Insulated Travel Mug", 26.99, 1, 6),
        ("Programmable Espresso Maker", 249.00, 1, 2),
    ],
    "Books": [
        ("Designing Data-Intensive Systems", 44.99, 1, 5),
        ("Modern Analytics Playbook", 38.50, 1, 5),
        ("Minimalist Home Cooking", 29.99, 1, 4),
        ("Trail Runner's Almanac", 24.00, 1, 4),
        ("Practical Python Patterns", 41.99, 1, 5),
        ("World Atlas of Coffee", 32.50, 1, 4),
    ],
    "Sports": [
        ("Adjustable Dumbbell Set", 169.00, 1, 2),
        ("Eco-Grip Yoga Mat", 42.00, 1, 4),
        ("Carbon Trekking Poles", 74.99, 1, 3),
        ("Insulated Hydration Pack", 59.50, 1, 3),
        ("Indoor Cycling Pedal Set", 84.00, 1, 2),
        ("All-Weather Soccer Ball", 31.99, 1, 5),
    ],
}

CATEGORY_WEIGHTS = [0.24, 0.22, 0.20, 0.16, 0.18]
REGIONS = ["North", "South", "East", "West"]
REGION_WEIGHTS = [0.28, 0.23, 0.27, 0.22]


def random_order_date(rng: random.Random) -> date:
    """Sample a date across 2025-2026 with a slight Q4 holiday boost."""
    start = date(2025, 1, 1)
    end = date(2026, 12, 28)
    total_days = (end - start).days

    while True:
        candidate = start + timedelta(days=rng.randint(0, total_days))
        # Slight seasonality: Nov-Dec accepted with higher likelihood, Jan-Feb slightly lower
        if candidate.month in (11, 12):
            return candidate
        if candidate.month in (1, 2) and rng.random() < 0.25:
            continue
        return candidate


def generate_dataset(total_rows: int = TOTAL_ROWS, seed: int = SEED) -> list[dict[str, str]]:
    rng = random.Random(seed)
    categories = list(PRODUCT_CATALOG.keys())

    # Reserve 14 rows for deliberate dirty entries that get dropped during cleaning:
    # - 4 exact duplicate rows
    # - 2 missing Quantity
    # - 2 missing Unit_Price
    # - 1 negative Quantity
    # - 1 zero/negative Unit_Price
    # - 1 missing Category
    # - 1 missing Product_Name
    # - 1 missing Region
    # - 1 malformed Order_Date
    num_dirty_drop = 14
    num_clean = total_rows - num_dirty_drop

    rows: list[dict[str, str]] = []
    for idx in range(1, num_clean + 1):
        order_id = f"ORD-{1000 + idx}"
        order_date = random_order_date(rng)
        category = rng.choices(categories, weights=CATEGORY_WEIGHTS, k=1)[0]
        product_name, base_price, min_qty, max_qty = rng.choice(PRODUCT_CATALOG[category])
        quantity = rng.randint(min_qty, max_qty)
        # Small realistic pricing variance (e.g., promotions or bundle pricing)
        price_factor = rng.uniform(0.95, 1.05)
        unit_price = round(base_price * price_factor, 2)
        region = rng.choices(REGIONS, weights=REGION_WEIGHTS, k=1)[0]

        rows.append(
            {
                "Order_ID": order_id,
                "Order_Date": order_date.isoformat(),
                "Category": category,
                "Product_Name": product_name,
                "Quantity": str(quantity),
                "Unit_Price": f"{unit_price:.2f}",
                "Region": region,
            }
        )

    # Sort clean rows chronologically by date, keeping Order_ID realistic
    rows.sort(key=lambda r: r["Order_Date"])
    for idx, row in enumerate(rows, start=1):
        row["Order_ID"] = f"ORD-{1000 + idx}"

    # Apply subtle whitespace/casing inconsistencies on 3 valid rows to demonstrate normalization
    rows[12]["Category"] = "  electronics "
    rows[85]["Region"] = " west"
    rows[210]["Category"] = "home & kitchen  "

    # Build dirty rows (14 total)
    duplicate_indices = [15, 74, 180, 312]
    dirty_rows: list[dict[str, str]] = [dict(rows[i]) for i in duplicate_indices]

    dirty_rows.extend(
        [
            {
                "Order_ID": "ORD-9001",
                "Order_Date": "2025-03-14",
                "Category": "Electronics",
                "Product_Name": "USB-C Docking Station",
                "Quantity": "",
                "Unit_Price": "89.50",
                "Region": "North",
            },
            {
                "Order_ID": "ORD-9002",
                "Order_Date": "2026-01-22",
                "Category": "Clothing",
                "Product_Name": "Running Sneakers",
                "Quantity": "",
                "Unit_Price": "94.00",
                "Region": "South",
            },
            {
                "Order_ID": "ORD-9003",
                "Order_Date": "2025-07-08",
                "Category": "Home & Kitchen",
                "Product_Name": "HEPA Air Purifier",
                "Quantity": "1",
                "Unit_Price": "",
                "Region": "East",
            },
            {
                "Order_ID": "ORD-9004",
                "Order_Date": "2026-05-19",
                "Category": "Books",
                "Product_Name": "Practical Python Patterns",
                "Quantity": "3",
                "Unit_Price": "",
                "Region": "West",
            },
            {
                "Order_ID": "ORD-9005",
                "Order_Date": "2025-09-03",
                "Category": "Sports",
                "Product_Name": "Eco-Grip Yoga Mat",
                "Quantity": "-2",
                "Unit_Price": "42.00",
                "Region": "North",
            },
            {
                "Order_ID": "ORD-9006",
                "Order_Date": "2026-08-11",
                "Category": "Clothing",
                "Product_Name": "Merino Wool Crewneck Sweater",
                "Quantity": "2",
                "Unit_Price": "0.00",
                "Region": "East",
            },
            {
                "Order_ID": "ORD-9007",
                "Order_Date": "2025-11-28",
                "Category": "",
                "Product_Name": "Portable Bluetooth Speaker",
                "Quantity": "2",
                "Unit_Price": "64.99",
                "Region": "South",
            },
            {
                "Order_ID": "ORD-9008",
                "Order_Date": "2026-02-17",
                "Category": "Home & Kitchen",
                "Product_Name": "",
                "Quantity": "1",
                "Unit_Price": "58.00",
                "Region": "West",
            },
            {
                "Order_ID": "ORD-9009",
                "Order_Date": "2025-05-30",
                "Category": "Books",
                "Product_Name": "World Atlas of Coffee",
                "Quantity": "2",
                "Unit_Price": "32.50",
                "Region": "",
            },
            {
                "Order_ID": "ORD-9010",
                "Order_Date": "invalid-date",
                "Category": "Sports",
                "Product_Name": "All-Weather Soccer Ball",
                "Quantity": "3",
                "Unit_Price": "31.99",
                "Region": "North",
            },
        ]
    )

    all_rows = rows + dirty_rows
    assert len(all_rows) == total_rows, f"Expected {total_rows} rows, got {len(all_rows)}"

    # Mix dirty rows throughout the CSV deterministically so they aren't all at the bottom
    rng.shuffle(all_rows)
    return all_rows


def main() -> None:
    fieldnames = [
        "Order_ID",
        "Order_Date",
        "Category",
        "Product_Name",
        "Quantity",
        "Unit_Price",
        "Region",
    ]
    rows = generate_dataset()
    with OUTPUT_PATH.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Wrote {len(rows)} rows to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
