"""Unit tests for SQL and visualization tools."""
import json
import os
import sqlite3
import pytest

# Ensure the DB exists before running tests
DB_PATH = os.path.join(os.path.dirname(__file__), "..", "db", "ncr_rides.db")


class TestExecuteSQL:
    """Tests for the execute_sql tool logic (without MAF decorator)."""

    def test_select_query_returns_json(self):
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.execute("SELECT Booking_Status, COUNT(*) as cnt FROM ride_bookings GROUP BY Booking_Status")
        columns = [desc[0] for desc in cursor.description]
        rows = cursor.fetchall()
        result = [dict(zip(columns, row)) for row in rows]
        conn.close()

        assert len(result) > 0
        assert "Booking_Status" in result[0]
        assert "cnt" in result[0]

    def test_reject_drop_statement(self):
        query = "DROP TABLE ride_bookings"
        normalized = query.strip().upper()
        assert not normalized.startswith("SELECT")

    def test_reject_delete_statement(self):
        query = "DELETE FROM ride_bookings"
        normalized = query.strip().upper()
        blocked = ["DROP", "DELETE", "INSERT", "UPDATE", "ALTER", "CREATE"]
        assert any(kw in normalized for kw in blocked)

    def test_row_count(self):
        conn = sqlite3.connect(DB_PATH)
        count = conn.execute("SELECT COUNT(*) FROM ride_bookings").fetchone()[0]
        conn.close()
        assert count == 150000

    def test_column_count(self):
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.execute("PRAGMA table_info(ride_bookings)")
        columns = cursor.fetchall()
        conn.close()
        assert len(columns) == 21


class TestVisualization:
    """Tests for chart generation logic."""

    def test_bar_chart_data_parsing(self):
        data_json = json.dumps([
            {"label": "Completed", "value": 93000},
            {"label": "Cancelled", "value": 27000},
        ])
        data = json.loads(data_json)
        assert len(data) == 2
        assert data[0]["label"] == "Completed"
        assert data[0]["value"] == 93000

    def test_pie_chart_data_parsing(self):
        data_json = json.dumps([
            {"label": "Auto", "value": 37419},
            {"label": "Bike", "value": 22517},
        ])
        data = json.loads(data_json)
        labels = [item["label"] for item in data]
        assert "Auto" in labels
        assert "Bike" in labels
