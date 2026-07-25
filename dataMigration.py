import csv
import sqlite3
from pathlib import Path


DATA_PATH = Path("./data")
DATABASE_PATH = "shipment_database.db"


def check_tables(cursor):
    cursor.execute(
        """
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
        ORDER BY name
        """
    )

    tables = cursor.fetchall()

    print("Tables:")

    for table_tuple in tables:
        table_name = table_tuple[0]

        print(f"\nTABLE: {table_name}")
        print("-" * 40)

        cursor.execute(f'PRAGMA table_info("{table_name}")')

        for column in cursor.fetchall():
            (
                column_id,
                name,
                data_type,
                not_null,
                default_value,
                primary_key,
            ) = column

            print(
                f"{name}: type={data_type}, "
                f"not_null={bool(not_null)}, "
                f"primary_key={bool(primary_key)}"
            )


def get_product_id(cursor, product_name, product_cache):
    """
    Return the database ID for a product.

    If the product does not exist yet, insert it first.
    """

    if product_name in product_cache:
        return product_cache[product_name]

    cursor.execute(
        """
        SELECT id
        FROM product
        WHERE name = ?
        """,
        (product_name,),
    )

    result = cursor.fetchone()

    if result is not None:
        product_id = result[0]
    else:
        cursor.execute(
            """
            INSERT INTO product (name)
            VALUES (?)
            """,
            (product_name,),
        )

        product_id = cursor.lastrowid

    product_cache[product_name] = product_id

    return product_id


def insert_shipment(
    cursor,
    product_id,
    quantity,
    origin,
    destination,
):
    cursor.execute(
        """
        INSERT INTO shipment (
            product_id,
            quantity,
            origin,
            destination
        )
        VALUES (?, ?, ?, ?)
        """,
        (
            product_id,
            quantity,
            origin,
            destination,
        ),
    )


def migrate_shipping_data_0(cursor, filename, product_cache):
    """
    Spreadsheet 0 is self-contained.

    Columns:
    0: origin_warehouse
    1: destination_store
    2: product
    3: on_time
    4: product_quantity
    5: driver_identifier
    """

    inserted_count = 0

    with open(filename, "r", newline="", encoding="utf-8-sig") as file:
        reader = csv.reader(file)

        # Skip the header row.
        next(reader, None)

        for row in reader:
            if not row:
                continue

            origin = row[0].strip()
            destination = row[1].strip()
            product_name = row[2].strip()
            quantity = int(row[4])

            if not product_name:
                continue

            product_id = get_product_id(
                cursor,
                product_name,
                product_cache,
            )

            insert_shipment(
                cursor,
                product_id,
                quantity,
                origin,
                destination,
            )

            inserted_count += 1

    print(
        f"Inserted {inserted_count} shipment rows "
        f"from {Path(filename).name}"
    )


def read_shipping_locations(filename):
    """
    Read spreadsheet 2.

    Spreadsheet 2 connects shipment identifiers to their
    origin and destination.

    Returns a dictionary like:

    {
        "shipment-id": {
            "origin": "...",
            "destination": "..."
        }
    }
    """

    shipment_locations = {}

    with open(filename, "r", newline="", encoding="utf-8-sig") as file:
        reader = csv.reader(file)

        # Skip the header row.
        next(reader, None)

        for row in reader:
            if not row:
                continue

            shipment_identifier = row[0].strip()
            origin = row[1].strip()
            destination = row[2].strip()

            shipment_locations[shipment_identifier] = {
                "origin": origin,
                "destination": destination,
            }

    return shipment_locations


def count_products_by_shipment(filename):
    """
    Read spreadsheet 1 and count repeated products for each shipment.

    Example:

    shipment_1, Apples
    shipment_1, Apples
    shipment_1, Bananas

    Becomes:

    {
        "shipment_1": {
            "Apples": 2,
            "Bananas": 1
        }
    }
    """

    shipment_products = {}

    with open(filename, "r", newline="", encoding="utf-8-sig") as file:
        reader = csv.reader(file)

        # Skip the header row.
        next(reader, None)

        for row in reader:
            if not row:
                continue

            shipment_identifier = row[0].strip()
            product_name = row[1].strip()

            if not product_name:
                continue

            if shipment_identifier not in shipment_products:
                shipment_products[shipment_identifier] = {}

            products = shipment_products[shipment_identifier]

            if product_name not in products:
                products[product_name] = 1
            else:
                products[product_name] += 1

    return shipment_products


def migrate_shipping_data_1_and_2(
    cursor,
    shipping_data_1_filename,
    shipping_data_2_filename,
    product_cache,
):
    shipment_locations = read_shipping_locations(
        shipping_data_2_filename
    )

    shipment_products = count_products_by_shipment(
        shipping_data_1_filename
    )

    inserted_count = 0

    for shipment_identifier, products in shipment_products.items():
        location = shipment_locations.get(shipment_identifier)

        if location is None:
            print(
                "Warning: no location information found for "
                f"shipment {shipment_identifier}"
            )
            continue

        origin = location["origin"]
        destination = location["destination"]

        for product_name, quantity in products.items():
            product_id = get_product_id(
                cursor,
                product_name,
                product_cache,
            )

            insert_shipment(
                cursor,
                product_id,
                quantity,
                origin,
                destination,
            )

            inserted_count += 1

    print(
        f"Inserted {inserted_count} combined shipment rows "
        "from shipping_data_1.csv and shipping_data_2.csv"
    )


def show_results(cursor):
    cursor.execute("SELECT COUNT(*) FROM product")
    product_count = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM shipment")
    shipment_count = cursor.fetchone()[0]

    print("\nMigration results")
    print("-" * 40)
    print(f"Products in database: {product_count}")
    print(f"Shipments in database: {shipment_count}")

    cursor.execute(
        """
        SELECT
            product.name,
            shipment.quantity,
            shipment.origin,
            shipment.destination
        FROM shipment
        JOIN product
            ON product.id = shipment.product_id
        LIMIT 10
        """
    )

    print("\nFirst 10 shipment rows:")

    for row in cursor.fetchall():
        print(row)


def main():
    connection = sqlite3.connect(DATABASE_PATH)
    cursor = connection.cursor()

    product_cache = {}

    try:
        check_tables(cursor)

        connection.execute("BEGIN TRANSACTION")

        migrate_shipping_data_0(
            cursor,
            DATA_PATH / "shipping_data_0.csv",
            product_cache,
        )

        migrate_shipping_data_1_and_2(
            cursor,
            DATA_PATH / "shipping_data_1.csv",
            DATA_PATH / "shipping_data_2.csv",
            product_cache,
        )

        connection.commit()

        show_results(cursor)

        print("\nWalmart dataset migration completed successfully!")

    except (sqlite3.Error, OSError, ValueError, IndexError) as error:
        connection.rollback()
        print(f"\nMigration failed: {error}")

    finally:
        connection.close()


if __name__ == "__main__":
    main()