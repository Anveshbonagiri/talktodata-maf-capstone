import pandas as pd
import sqlite3
import os


def import_data():
    csv_path = os.path.join(os.path.dirname(__file__), "..", "ncr_data.csv")
    db_path = os.path.join(os.path.dirname(__file__), "..", "db", "ncr_rides.db")
    os.makedirs(os.path.dirname(db_path), exist_ok=True)

    df = pd.read_csv(csv_path)

    # Clean column names: replace spaces with underscores
    df.columns = [col.strip().replace(" ", "_") for col in df.columns]

    # Remove surrounding quotes from string fields (e.g. """CNR5884300""" -> CNR5884300)
    for col in df.select_dtypes(include="object").columns:
        df[col] = df[col].str.strip('"')

    # Replace 'null' strings with actual None
    df.replace("null", None, inplace=True)

    # Convert numeric columns where possible
    numeric_cols = [
        "Avg_VTAT", "Avg_CTAT", "Cancelled_Rides_by_Customer",
        "Cancelled_Rides_by_Driver", "Incomplete_Rides",
        "Booking_Value", "Ride_Distance", "Driver_Ratings", "Customer_Rating",
    ]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    conn = sqlite3.connect(db_path)
    df.to_sql("ride_bookings", conn, if_exists="replace", index=False)

    # Verify
    count = conn.execute("SELECT COUNT(*) FROM ride_bookings").fetchone()[0]
    print(f"Imported {count} rows into ride_bookings")

    # Show schema
    cursor = conn.execute("PRAGMA table_info(ride_bookings)")
    print("\nTable schema:")
    for row in cursor.fetchall():
        print(f"  {row[1]:40s} {row[2]}")

    conn.close()


if __name__ == "__main__":
    import_data()
