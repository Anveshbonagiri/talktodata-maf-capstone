import sqlite3
import json
import os
import io
from typing import Annotated

from agent_framework import tool, Content
from pydantic import Field

from src.config import DB_PATH, OUTPUT_DIR


@tool(approval_mode="never_require")
def get_schema() -> str:
    """Get the database schema for the ride_bookings table including column names and types."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.execute("PRAGMA table_info(ride_bookings)")
    columns = [{"name": row[1], "type": row[2]} for row in cursor.fetchall()]
    conn.close()
    return json.dumps(columns, indent=2)


@tool(approval_mode="never_require")
def execute_sql(
    query: Annotated[str, Field(description="The SQL SELECT query to execute against the ride_bookings table.")],
) -> str:
    """Execute a read-only SQL query against the ride_bookings database and return results as JSON."""
    normalized = query.strip().upper()
    if not normalized.startswith("SELECT"):
        return "Error: Only SELECT queries are allowed."
    blocked = ["DROP", "DELETE", "INSERT", "UPDATE", "ALTER", "CREATE", "ATTACH", "DETACH"]
    if any(kw in normalized for kw in blocked):
        return "Error: Only read-only queries are allowed."

    conn = sqlite3.connect(DB_PATH)
    try:
        cursor = conn.execute(query)
        columns = [desc[0] for desc in cursor.description]
        rows = cursor.fetchall()
        result = [dict(zip(columns, row)) for row in rows]
        return json.dumps(result[:500], indent=2)
    except Exception as e:
        return f"SQL Error: {str(e)}"
    finally:
        conn.close()


@tool(approval_mode="never_require")
def create_bar_chart(
    data_json: Annotated[str, Field(description='JSON array of objects with "label" and "value" keys, e.g. [{"label":"A","value":10}].')],
    title: Annotated[str, Field(description="Chart title.")],
    x_label: Annotated[str, Field(description="X-axis label.")],
    y_label: Annotated[str, Field(description="Y-axis label.")],
) -> list[Content]:
    """Create a bar chart from the provided data and save it as a PNG image. Returns the image."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    data = json.loads(data_json)
    labels = [item["label"] for item in data]
    values = [item["value"] for item in data]

    fig, ax = plt.subplots(figsize=(10, 6))
    ax.bar(labels, values, color="steelblue")
    ax.set_title(title)
    ax.set_xlabel(x_label)
    ax.set_ylabel(y_label)
    plt.xticks(rotation=45, ha="right")
    plt.tight_layout()

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    filepath = os.path.join(OUTPUT_DIR, f"{title.replace(' ', '_')}.png")
    plt.savefig(filepath)

    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close()
    buf.seek(0)
    image_bytes = buf.read()
    return [
        Content.from_data(data=image_bytes, media_type="image/png"),
        Content.from_text(f"Bar chart '{title}' saved to {filepath}"),
    ]


@tool(approval_mode="never_require")
def create_pie_chart(
    data_json: Annotated[str, Field(description='JSON array of objects with "label" and "value" keys, e.g. [{"label":"A","value":10}].')],
    title: Annotated[str, Field(description="Chart title.")],
) -> list[Content]:
    """Create a pie chart from the provided data and save it as a PNG image. Returns the image."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    data = json.loads(data_json)
    labels = [item["label"] for item in data]
    values = [item["value"] for item in data]

    fig, ax = plt.subplots(figsize=(8, 8))
    ax.pie(values, labels=labels, autopct="%1.1f%%", startangle=140)
    ax.set_title(title)
    plt.tight_layout()

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    filepath = os.path.join(OUTPUT_DIR, f"{title.replace(' ', '_')}.png")
    plt.savefig(filepath)

    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close()
    buf.seek(0)
    image_bytes = buf.read()
    return [
        Content.from_data(data=image_bytes, media_type="image/png"),
        Content.from_text(f"Pie chart '{title}' saved to {filepath}"),
    ]
