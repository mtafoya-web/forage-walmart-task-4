# Walmart Task 4 Data Migration

This repository contains a Python script for migrating Walmart shipment CSV data
into a SQLite database.

## Project Files

- `dataMigration.py` - reads the CSV files, normalizes products, and inserts
  shipment records into SQLite.
- `shipment_database.db` - SQLite database containing the `product` and
  `shipment` tables.
- `data/shipping_data_0.csv` - shipment rows that already include origin,
  destination, product, and quantity.
- `data/shipping_data_1.csv` - shipment/product rows used to count product
  quantities per shipment.
- `data/shipping_data_2.csv` - shipment origin and destination lookup data.

## Database Schema

The database contains two tables:

### `product`

| Column | Type | Description |
| --- | --- | --- |
| `id` | INTEGER | Primary key |
| `name` | TEXT | Product name |

### `shipment`

| Column | Type | Description |
| --- | --- | --- |
| `id` | INTEGER | Primary key |
| `product_id` | INTEGER | References `product.id` |
| `quantity` | INTEGER | Quantity shipped |
| `origin` | TEXT | Origin warehouse identifier |
| `destination` | TEXT | Destination store identifier |

## Requirements

- Python 3
- No third-party Python packages are required. The script only uses the Python
  standard library.

## How to Run

From the project root:

```bash
python dataMigration.py
```

The script will:

1. Connect to `shipment_database.db`.
2. Print the existing database tables and columns.
3. Import rows from `shipping_data_0.csv`.
4. Combine `shipping_data_1.csv` and `shipping_data_2.csv` by
   `shipment_identifier`.
5. Insert normalized products into `product`.
6. Insert shipment rows into `shipment`.
7. Print the final product and shipment counts, followed by sample rows.

## Important Note

`dataMigration.py` appends data to the existing database. If you run it more
than once against the same `shipment_database.db`, duplicate shipment rows may
be inserted.

To start fresh, restore the original database file before running the script
again.
