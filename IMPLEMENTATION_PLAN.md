# Implementation Plan: Agentic AI — Talk to Your Data (NCR Uber Dataset)

> **Last Updated:** July 2025 — aligned with latest **Microsoft Agent Framework** (`agent-framework` v1.0.0+), Azure AI Evaluation, and MAF DevUI APIs via GitHub repo analysis.

## Project Overview

Build a conversational AI system using **Microsoft Agent Framework** (`agent-framework >= 1.0.0`) that lets users ask natural language questions about the **NCR Uber ride bookings dataset** (150,000 rows, 21 columns). The agent translates questions into SQL, executes them against a local SQLite database, and returns results with visualizations via MAF's built-in **DevUI**.

### Key SDK References (Latest APIs)
| Component | Package | Version | Source |
|-----------|---------|---------|--------|
| Agent Framework | `agent-framework` | >= 1.0.0 | [GitHub](https://github.com/microsoft/agent-framework) |
| Agent Class | `agent_framework.Agent` | v1.0.0 | [01-get-started samples](https://github.com/microsoft/agent-framework/tree/main/python/samples/01-get-started) |
| FoundryChatClient | `agent_framework.foundry.FoundryChatClient` | v1.0.0 | [Provider samples](https://github.com/microsoft/agent-framework/tree/main/python/samples/02-agents/providers) |
| DevUI | `agent-framework-devui` | Pre-release | [DevUI samples](https://github.com/microsoft/agent-framework/tree/main/python/samples/02-agents/devui) |
| Observability | `agent_framework.observability` | v1.0.0 | [Observability samples](https://github.com/microsoft/agent-framework/tree/main/python/samples/02-agents/observability) |
| Azure AI Evaluation | `azure-ai-evaluation` | >= 1.0.0 | [Azure Docs](https://learn.microsoft.com/azure/ai-studio/how-to/develop/evaluate-sdk) |

---

## Dataset Summary

| Property | Value |
|----------|-------|
| Rows | 150,000 |
| Columns | 21 |
| Key Columns | Booking Status, Vehicle Type, Driver Cancellation Reason, Incomplete Rides Reason, Cancelled Rides by Customer, Cancelled Rides by Driver, Payment Method |
| Source Format | Excel (.xlsx, DRM-protected → exported to CSV) |

**Columns:** Date, Time, Booking ID, Booking Status, Customer ID, Vehicle Type, Pickup Location, Drop Location, Avg VTAT, Avg CTAT, Cancelled Rides by Customer, Reason for cancelling by Customer, Cancelled Rides by Driver, Driver Cancellation Reason, Incomplete Rides, Incomplete Rides Reason, Booking Value, Ride Distance, Driver Ratings, Customer Rating, Payment Method

---

## Architecture

```
┌──────────────────────────────────────────────────────────┐
│                  DevUI (MAF DevUI)                        │
│         Web Chat Interface — agent-framework-devui        │
│      http://localhost:8080 (directory) or :8090 (code)    │
└──────────────────────┬───────────────────────────────────┘
                       │
┌──────────────────────▼───────────────────────────────────┐
│         Microsoft Agent Framework (Python)                │
│  ┌───────────────────────────────────────────────────┐   │
│  │  Agent (FoundryChatClient → Azure OpenAI / GPT-4o)│   │
│  │  - System prompt with DB schema context           │   │
│  │  - tools=[] for automatic function calling        │   │
│  └────────────────┬──────────────────────────────────┘   │
│                   │                                       │
│  ┌────────────────▼──────────────────────────────────┐   │
│  │            Tools (@tool decorated functions)       │   │
│  │  ┌──────────────────┐  ┌───────────────────────┐  │   │
│  │  │  execute_sql()   │  │ create_bar_chart()    │  │   │
│  │  │  get_schema()    │  │ create_pie_chart()    │  │   │
│  │  └────────┬─────────┘  └───────────────────────┘  │   │
│  └───────────┼───────────────────────────────────────┘   │
│              │                                            │
│  ┌───────────▼───────────────────────────────────────┐   │
│  │         SQLite Database (ncr_rides.db)             │   │
│  │         Table: ride_bookings                       │   │
│  └───────────────────────────────────────────────────┘   │
│                                                           │
│  ┌───────────────────────────────────────────────────┐   │
│  │   Observability (agent_framework.observability)    │   │
│  │   - configure_otel_providers() or                  │   │
│  │     client.configure_azure_monitor()               │   │
│  │   - OpenTelemetry traces, logs, metrics            │   │
│  │   - Azure Monitor / Aspire Dashboard / Console     │   │
│  └───────────────────────────────────────────────────┘   │
│                                                           │
│  ┌───────────────────────────────────────────────────┐   │
│  │     Azure AI Evaluation Framework                 │   │
│  │     - Relevance, coherence, groundedness metrics   │   │
│  │     - Similarity + F1 score evaluators             │   │
│  └───────────────────────────────────────────────────┘   │
└──────────────────────────────────────────────────────────┘
```

---

## Project Structure

```
AIApprenticeProject/
├── .env                          # Environment variables (Foundry endpoint, model)
├── requirements.txt              # Python dependencies
├── README.md                     # Project documentation
│
├── data/
│   └── import_data.py            # Script to import CSV → SQLite
│
├── ncr_data.csv                  # Source CSV dataset (150,000 rows)
│
├── db/
│   └── ncr_rides.db              # SQLite database (auto-created)
│
├── src/
│   ├── __init__.py               # Lazy agent loader for DevUI discovery
│   ├── agent.py                  # Agent + @tool definitions
│   ├── config.py                 # Configuration & env loading
│   ├── tools.py                  # SQL and visualization tool functions
│   │
│   └── tracing/
│       ├── __init__.py
│       └── setup.py              # Observability setup (configure_otel_providers)
│
├── devui_app.py                  # DevUI in-memory mode launcher
│
├── tests/
│   ├── __init__.py
│   ├── test_deepeval.py          # Azure AI Evaluation test cases
│   └── test_agent.py             # Unit tests for tools
│
└── outputs/                      # Generated chart PNGs
```

---

## Implementation Phases

### Phase 1: Data Layer Setup

**Goal:** Import the CSV data into a local SQLite database.

**Tasks:**
1. Create `data/import_data.py` — reads `ncr_data.csv`, cleans column names (strip quotes, normalize spaces to underscores), and inserts into SQLite
2. Create SQLite table `ride_bookings` with appropriate column types
3. Verify data integrity (row count = 150,000, spot-check values)

**Key Code — `data/import_data.py`:**
```python
import pandas as pd
import sqlite3
import os

def import_data():
    csv_path = os.path.join(os.path.dirname(__file__), "..", "ncr_data.csv")
    db_path = os.path.join(os.path.dirname(__file__), "..", "db", "ncr_rides.db")
    os.makedirs(os.path.dirname(db_path), exist_ok=True)

    df = pd.read_csv(csv_path)
    # Clean column names: remove quotes, replace spaces with underscores
    df.columns = [col.strip().replace(" ", "_") for col in df.columns]
    # Remove surrounding quotes from string fields
    for col in df.select_dtypes(include="object").columns:
        df[col] = df[col].str.strip('"')

    conn = sqlite3.connect(db_path)
    df.to_sql("ride_bookings", conn, if_exists="replace", index=False)
    
    # Verify
    count = conn.execute("SELECT COUNT(*) FROM ride_bookings").fetchone()[0]
    print(f"Imported {count} rows into ride_bookings")
    conn.close()

if __name__ == "__main__":
    import_data()
```

---

### Phase 2: Microsoft Agent Framework Agent with Tools

**Goal:** Build the core AI agent using MAF's `Agent` class with `@tool`-decorated functions for SQL and visualization.

**Tasks:**
1. **`src/config.py`** — Load environment variables (`FOUNDRY_PROJECT_ENDPOINT`, `FOUNDRY_MODEL`)
2. **`src/tools.py`** — Create tool functions with the `@tool` decorator:
   - `get_schema()` — Returns the database schema for the LLM context
   - `execute_sql(query: str)` — Executes a **read-only** SQL query and returns results as JSON
   - `create_bar_chart(data, title, x_label, y_label)` — Generates bar chart using matplotlib
   - `create_pie_chart(data, title)` — Generates pie chart
   - Input validation to prevent SQL injection (only SELECT statements allowed)
3. **`src/agent.py`** — Configure the MAF Agent:
   - Initialize `FoundryChatClient` with Azure credential (Entra ID via `AzureCliCredential`)
   - Create `Agent` with `tools=[...]`, `name=...`, `instructions=...`
   - Use `agent.create_session()` for multi-turn conversations
   - Use `agent.run()` for non-streaming, `agent.run(stream=True)` for streaming

> **MAF Key Concepts:**
> - **`@tool` decorator** replaces SK's `@kernel_function`. Use `approval_mode="never_require"` for auto-approved tools.
> - **No Kernel/Plugin system** — tools are plain Python functions passed directly to `Agent(tools=[...])`.
> - **`FoundryChatClient`** replaces `AzureChatCompletion`. Auth via `AzureCliCredential` (Entra ID), no API keys.
> - **`agent.create_session()`** replaces `ChatHistoryAgentThread` for multi-turn conversations.
> - **`Content.from_data()`** — return `Content` objects from tools for inline image rendering in DevUI.

**Key Code — `src/tools.py`:**
```python
import sqlite3
import json
import os
import io
from typing import Annotated

from agent_framework import tool, Content
from pydantic import Field

from src.config import from src.config import DB_PATH, OUTPUT_DIR


@tool(approval_mode="never_require")
def get_schema() -> str:
    """Get the database schema for the ride_bookings table."""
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
    # Security: only allow SELECT statements
    normalized = query.strip().upper()
    if not normalized.startswith("SELECT"):
        return "Error: Only SELECT queries are allowed."
    if any(kw in normalized for kw in ["DROP", "DELETE", "INSERT", "UPDATE", "ALTER", "CREATE", "ATTACH", "DETACH"]):
        return "Error: Only read-only queries are allowed."

    conn = sqlite3.connect(DB_PATH)
    try:
        cursor = conn.execute(query)
        columns = [desc[0] for desc in cursor.description]
        rows = cursor.fetchall()
        result = [dict(zip(columns, row)) for row in rows]
        return json.dumps(result[:500], indent=2)  # Limit rows returned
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
```

**Key Code — `src/agent.py`:**
```python
import os
import asyncio
from agent_framework import Agent
from agent_framework.foundry import FoundryChatClient
from azure.identity import AzureCliCredential
from dotenv import load_dotenv
from src.tools import get_schema, execute_sql, create_bar_chart, create_pie_chart
from src.config import FOUNDRY_PROJECT_ENDPOINT, FOUNDRY_MODEL

load_dotenv()

SYSTEM_PROMPT = """You are an AI data analyst agent for the NCR Uber ride bookings dataset.
You have access to a SQLite database with a table called 'ride_bookings' (150,000 rows).

Table Schema:
- Date (TEXT), Time (TEXT), Booking_ID (TEXT), Booking_Status (TEXT)
- Customer_ID (TEXT), Vehicle_Type (TEXT), Pickup_Location (TEXT), Drop_Location (TEXT)
- Avg_VTAT (REAL), Avg_CTAT (REAL)
- Cancelled_Rides_by_Customer (REAL) — 1.0 if cancelled by customer, NULL otherwise
- Reason_for_cancelling_by_Customer (TEXT)
- Cancelled_Rides_by_Driver (REAL) — 1.0 if cancelled by driver, NULL otherwise
- Driver_Cancellation_Reason (TEXT)
- Incomplete_Rides (REAL), Incomplete_Rides_Reason (TEXT)
- Booking_Value (REAL), Ride_Distance (REAL)
- Driver_Ratings (REAL), Customer_Rating (REAL), Payment_Method (TEXT)

Key data facts:
- Booking_Status values: 'Completed', 'Cancelled by Customer', 'Cancelled by Driver', 'No Driver Found', 'Incomplete'
- Vehicle_Type values: 'Auto', 'Bike', 'Go Mini', 'Go Sedan', 'Premier Sedan', 'Uber XL', 'eBike'

Instructions:
1. Use the execute_sql function to query data. Write correct SQLite queries.
2. After getting query results, ALWAYS create a visualization using create_bar_chart or create_pie_chart.
3. ALWAYS provide a clear natural language summary alongside the chart.
4. For percentages, use: ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM ride_bookings), 2)
"""


def create_client() -> FoundryChatClient:
    """Create a FoundryChatClient for Azure AI Foundry."""
    return FoundryChatClient(
        project_endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"],
        model=os.environ.get("FOUNDRY_MODEL", "gpt-4o"),
        credential=AzureCliCredential(),
    )


def create_agent(client: FoundryChatClient | None = None) -> Agent:
    """Create the data analyst Agent with SQL and visualization tools."""
    if client is None:
        client = create_client()

    agent = Agent(
        client=client,
        name="DataAnalyst",
        description="NCR Uber ride bookings data analyst agent",
        instructions=SYSTEM_PROMPT,
        tools=[get_schema, execute_sql, create_bar_chart, create_pie_chart],
    )
    return agent


async def main():
    """Run the agent in a multi-turn interactive loop."""
    agent = create_agent()
    session = agent.create_session()

    print("NCR Uber Data Analyst Agent (type 'quit' to exit)")
    while True:
        question = input("\nYou: ")
        if question.lower() in ("quit", "exit"):
            break
        print(f"\n{agent.name}: ", end="", flush=True)
        async for chunk in agent.run(question, session=session, stream=True):
            if chunk.text:
                print(chunk.text, end="", flush=True)
        print()


if __name__ == "__main__":
    asyncio.run(main())
```

**Agent Invocation Patterns (MAF API):**
```python
# --- Non-streaming (simplest) ---
result = await agent.run("What is the count by booking status?")
print(result)

# --- Streaming ---
async for chunk in agent.run("What is the count by booking status?", stream=True):
    if chunk.text:
        print(chunk.text, end="", flush=True)

# --- Multi-turn with session ---
session = agent.create_session()

result1 = await agent.run("Show me booking counts by status.", session=session)
print(result1)

# Agent remembers previous context
result2 = await agent.run("Now show me the same by vehicle type.", session=session)
print(result2)
```

---

### Phase 3: DevUI with MAF DevUI

**Goal:** Build the web chat interface using MAF's built-in DevUI (`agent-framework-devui`), which provides an OpenAI-compatible web UI for testing agents.

> **MAF DevUI Key Concepts:**
> - Install: `pip install agent-framework-devui --pre`
> - Two modes: **In-memory** (register agents in code) or **Directory discovery** (auto-discover from folders)
> - Uses `serve()` from `agent_framework.devui` to launch the web server
> - Agents discoverable by DevUI must export `agent` from `__init__.py`
> - OpenAI-compatible API at `/v1/responses` and `/v1/entities`

**Tasks:**
1. **`src/__init__.py`** — Lazy agent loader for DevUI directory discovery (avoids import-time credential errors):
   ```python
   def _get_agent():
       from src.agent import create_agent
       return create_agent()
   ```
2. **`devui_app.py`** — In-memory mode launcher (recommended for this project):
   - Register the data analyst agent with tools
   - Launch DevUI web server on `http://localhost:8090`
3. Configure `.env` with `FOUNDRY_PROJECT_ENDPOINT` and `FOUNDRY_MODEL`

**Key Code — `devui_app.py` (In-Memory Mode):**
```python
import logging
import os
from agent_framework import Agent
from agent_framework.devui import serve
from agent_framework.foundry import FoundryChatClient
from azure.identity.aio import AzureCliCredential
from dotenv import load_dotenv

from src.tools import get_schema, execute_sql, create_bar_chart, create_pie_chart
from src.agent import SYSTEM_PROMPT

load_dotenv()


def main():
    """Launch DevUI with the data analyst agent."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    client = FoundryChatClient(
        project_endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"],
        model=os.environ.get("FOUNDRY_MODEL", "gpt-4o"),
        credential=AzureCliCredential(),
    )

    data_analyst = Agent(
        client=client,
        name="data-analyst",
        description="NCR Uber ride bookings data analyst — ask questions about bookings, cancellations, vehicle types, etc.",
        instructions=SYSTEM_PROMPT,
        tools=[get_schema, execute_sql, create_bar_chart, create_pie_chart],
    )

    entities = [data_analyst]

    print("Starting DevUI on http://localhost:8090")
    print("Agent available: data-analyst")
    serve(entities=entities, port=8090, auto_open=True)


if __name__ == "__main__":
    main()
```

**Alternative — Directory Discovery Mode:**
```python
# devui_discovery.py
from pathlib import Path
from agent_framework.devui import serve
from dotenv import load_dotenv

load_dotenv()

# DevUI discovers agents from packages that export `agent` in __init__.py
serve(entities_dir=str(Path(__file__).resolve().parent / "src"), auto_open=True)
```

**DevUI API Usage (for testing):**
```bash
# List available entities
curl http://localhost:8090/v1/entities

# Send a query to the agent
curl -X POST http://localhost:8090/v1/responses \
  -H "Content-Type: application/json" \
  -d '{
    "model": "agent-framework",
    "input": "How many bookings fall under each Booking Status?",
    "extra_body": {"entity_id": "<entity_id_from_entities_list>"}
  }'
```

---

### Phase 4: Microsoft Foundry Tracing (MAF Observability)

**Goal:** Integrate OpenTelemetry tracing using MAF's built-in observability module to log traces, spans, logs, and metrics.

> **MAF Observability Key Concepts:**
> - `agent_framework.observability.configure_otel_providers()` — one-call setup that reads standard OTEL env vars
> - `agent_framework.observability.enable_instrumentation()` — activate MAF telemetry code paths
> - `client.configure_azure_monitor()` — Foundry-specific: auto-retrieves App Insights connection string from project
> - `agent_framework.observability.get_tracer()` — get an OTel tracer for custom spans
> - Environment variables: `ENABLE_INSTRUMENTATION=true`, `ENABLE_SENSITIVE_DATA=true`, `OTEL_EXPORTER_OTLP_ENDPOINT`
> - MAF auto-generates GenAI semantic convention spans for agent/tool execution

**Tasks:**
1. **`src/tracing/setup.py`** — Configure tracing with one of these approaches:
   - **Option A (Recommended — Foundry):** `client.configure_azure_monitor()` — auto-configures with project's App Insights
   - **Option B (OTLP/Aspire):** `configure_otel_providers()` — reads `OTEL_EXPORTER_OTLP_ENDPOINT` env var
   - **Option C (Console dev):** `configure_otel_providers(enable_console_exporters=True)`
2. Set `ENABLE_INSTRUMENTATION=true` in `.env` to activate MAF telemetry
3. Custom spans using `get_tracer().start_as_current_span(...)` for query-level tracing
4. Traces viewable in Foundry portal, Aspire Dashboard, or AI Toolkit for VS Code

**Key Code — `src/tracing/setup.py`:**
```python
import os
from dotenv import load_dotenv

load_dotenv()


async def setup_foundry_tracing(client):
    """Option A: Configure Azure Monitor tracing via Foundry project.
    
    Automatically retrieves the Application Insights connection string
    from the Foundry project and sets up traces, logs, and metrics.
    """
    await client.configure_azure_monitor(
        enable_sensitive_data=True,
        enable_live_metrics=True,
    )
    print("Foundry Azure Monitor tracing configured.")


def setup_otlp_tracing():
    """Option B: Configure tracing via standard OTEL environment variables.
    
    Set OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317 for Aspire Dashboard.
    """
    from agent_framework.observability import configure_otel_providers

    configure_otel_providers(enable_sensitive_data=True)
    print("OTLP tracing configured.")


def setup_console_tracing():
    """Option C: Console-only tracing for local development."""
    from agent_framework.observability import configure_otel_providers

    configure_otel_providers(
        enable_console_exporters=True,
        enable_sensitive_data=True,
    )
    print("Console tracing configured.")
```

**Custom Span Usage in Agent Code:**
```python
from agent_framework.observability import get_tracer
from opentelemetry.trace import SpanKind
from opentelemetry.trace.span import format_trace_id

# Wrap agent interactions with custom spans
with get_tracer().start_as_current_span("Data Analysis Query", kind=SpanKind.CLIENT) as span:
    print(f"Trace ID: {format_trace_id(span.get_span_context().trace_id)}")
    result = await agent.run(user_question, session=session)
```

**Integration with DevUI (updated `devui_app.py`):**
```python
from src.tracing.setup import setup_console_tracing

def main():
    # Enable tracing BEFORE creating agents
    setup_console_tracing()  # or setup_otlp_tracing()

    # ... rest of DevUI setup ...
    serve(entities=entities, port=8090, auto_open=True)
```

**Aspire Dashboard (Local OTLP Viewer):**
```bash
# Start Aspire Dashboard via Docker
docker run --rm -it -d -p 18888:18888 -p 4317:18889 \
    --name aspire-dashboard \
    mcr.microsoft.com/dotnet/aspire-dashboard:latest

# Set OTLP endpoint in .env
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317

# View traces at http://localhost:18888
```

**Required Packages for Tracing:**
```bash
pip install opentelemetry-sdk opentelemetry-semantic-conventions-ai
# For Azure Monitor (Foundry tracing):
pip install azure-monitor-opentelemetry
# For OTLP backends (Aspire Dashboard, Jaeger, etc.):
pip install opentelemetry-exporter-otlp-proto-grpc
```

---

### Phase 5: Azure AI Evaluation Framework

**Goal:** Build test cases using `azure-ai-evaluation` to evaluate agent quality via Foundry-deployed models (no OpenAI key needed).

> **API Note:** Uses `RelevanceEvaluator`, `CoherenceEvaluator`, `GroundednessEvaluator`, `SimilarityEvaluator` (AI-assisted, scored 1-5) and `F1ScoreEvaluator` (token overlap, no model needed). Auth via `DefaultAzureCredential` + `get_bearer_token_provider`. Parametrized pytest tests over 4 required questions.

**Tasks:**
1. **`tests/test_deepeval.py`** — Create test cases for each required question
2. Use Azure AI Evaluation metrics:
   - `RelevanceEvaluator` — Is the response relevant to the query?
   - `CoherenceEvaluator` — Is the response well-structured?
   - `GroundednessEvaluator` — Is the response grounded in context?
   - `SimilarityEvaluator` — Does it match ground truth?
   - `F1ScoreEvaluator` — Token overlap with ground truth
3. Use `@pytest.mark.parametrize` for scalable test execution over all 4 questions
4. Auth via `model_config` dict with Foundry endpoint + Entra ID token

**Key Code — `tests/test_deepeval.py` (Azure AI Evaluation):**
```python
import os, asyncio, pytest
from azure.ai.evaluation import (
    RelevanceEvaluator, CoherenceEvaluator, GroundednessEvaluator,
    SimilarityEvaluator, F1ScoreEvaluator,
)
from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from dotenv import load_dotenv

load_dotenv()

token_provider = get_bearer_token_provider(
    DefaultAzureCredential(), "https://cognitiveservices.azure.com/.default"
)

model_config = {
    "azure_endpoint": os.environ["FOUNDRY_PROJECT_ENDPOINT"],
    "azure_deployment": os.environ.get("FOUNDRY_MODEL", "gpt-4o"),
    "api_version": "2024-12-01-preview",
    "azure_ad_token_provider": token_provider,
}

test_data = [
    {"query": "How many bookings fall under each Booking Status?", ...},
    {"query": "What are the counts of bookings by Vehicle Type?", ...},
    {"query": "What are the most common Driver Cancellation Reason...?", ...},
    {"query": "What proportion of bookings were cancelled...?", ...},
]

relevance_evaluator = RelevanceEvaluator(model_config)
coherence_evaluator = CoherenceEvaluator(model_config)
groundedness_evaluator = GroundednessEvaluator(model_config)
similarity_evaluator = SimilarityEvaluator(model_config)
f1_evaluator = F1ScoreEvaluator()

SCORE_THRESHOLD = 3  # 1-5 scale

@pytest.mark.parametrize("data", test_data)
def test_relevance(data): ...

@pytest.mark.parametrize("data", test_data)
def test_coherence(data): ...

@pytest.mark.parametrize("data", test_data)
def test_groundedness(data): ...

@pytest.mark.parametrize("data", test_data)
def test_similarity(data): ...

@pytest.mark.parametrize("data", test_data)
def test_f1_score(data): ...
```

**Running Evaluation Tests:**
```bash
# Run all evaluation tests
pytest tests/test_deepeval.py -v

# Run specific metric only
pytest tests/test_deepeval.py -k "test_relevance" -v
```

---

### Phase 6: Integration Testing & Sample Outputs

**Goal:** End-to-end validation and documentation.

**Tasks:**
1. Run all 4 required queries through the agent and capture outputs
2. Save sample outputs (text + charts) to `outputs/` folder
3. Run Azure AI Evaluation test suite and capture report
4. Document setup instructions in `README.md`

---

## Required Questions & Expected SQL

| # | Question | SQL Query | Visualization |
|---|----------|-----------|---------------|
| 1 | How many bookings fall under each Booking Status? | `SELECT Booking_Status, COUNT(*) as count FROM ride_bookings GROUP BY Booking_Status ORDER BY count DESC` | Bar chart + summary |
| 2 | What are the counts of bookings by Vehicle Type? | `SELECT Vehicle_Type, COUNT(*) as count FROM ride_bookings GROUP BY Vehicle_Type ORDER BY count DESC` | Pie chart + table |
| 3 | Most common Driver Cancellation Reason and Incomplete Rides Reason? | `SELECT Driver_Cancellation_Reason, COUNT(*) as count FROM ride_bookings WHERE Driver_Cancellation_Reason IS NOT NULL GROUP BY Driver_Cancellation_Reason ORDER BY count DESC` (+ similar for Incomplete) | Ranked list + percentages |
| 4 | Proportion cancelled by customer vs driver vs No Driver Found? | `SELECT Booking_Status, COUNT(*) as count, ROUND(COUNT(*)*100.0/(SELECT COUNT(*) FROM ride_bookings),2) as pct FROM ride_bookings WHERE Booking_Status IN ('Cancelled by Customer','Cancelled by Driver','No Driver Found') GROUP BY Booking_Status` | Percentage breakdown + chart |

---

## Dependencies (`requirements.txt`)

```
# Core — Microsoft Agent Framework (v1.0.0+)
agent-framework>=1.0.0

# DevUI (MAF built-in web interface)
agent-framework-devui

# Azure Identity (Entra ID auth via AzureCliCredential)
azure-identity>=1.15.0

# Data & Database
pandas>=2.0.0
# sqlite3 — built-in, no install needed

# Visualization
matplotlib>=3.7.0

# Microsoft Foundry Tracing / Observability
opentelemetry-sdk>=1.20.0
opentelemetry-semantic-conventions-ai
# For Azure Monitor (Foundry project tracing):
azure-monitor-opentelemetry
# For OTLP backends (Aspire Dashboard, Jaeger, etc.):
opentelemetry-exporter-otlp-proto-grpc

# Evaluation (Azure AI Evaluation — works with Foundry + AzureCliCredential)
azure-ai-evaluation>=1.0.0

# Utilities
python-dotenv>=1.0.0
pydantic>=2.0.0
```

---

## Environment Variables (`.env`)

```bash
# Azure AI Foundry — Required
FOUNDRY_PROJECT_ENDPOINT=https://<your-project>.services.ai.azure.com
FOUNDRY_MODEL=gpt-4o

# Authentication: Uses AzureCliCredential (Entra ID)
# Run `az login` before starting the app — no API keys needed

# MAF Observability Flags
ENABLE_INSTRUMENTATION=true
ENABLE_SENSITIVE_DATA=true

# OTLP Exporter (for Aspire Dashboard or other OTLP backends)
# OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317

# Console tracing (set to true for local dev without OTLP backend)
# ENABLE_CONSOLE_EXPORTERS=true

# Azure AI Evaluation: uses Foundry credentials via DefaultAzureCredential
# No OpenAI API key required
```

---

## Execution Order

| Step | Command | Description |
|------|---------|-------------|
| 1 | `pip install -r requirements.txt` | Install all dependencies |
| 2 | `az login` | Authenticate with Azure (Entra ID for FoundryChatClient) |
| 3 | `python data/import_data.py` | Import CSV data into SQLite |
| 4 | `python devui_app.py` | Launch the MAF DevUI chat interface |
| 5 | Ask the 4 required questions in DevUI | Generate sample outputs |
| 6 | `pytest tests/test_deepeval.py -v` | Run Azure AI Evaluation suite |

---

## Risk Mitigation

| Risk | Mitigation |
|------|------------|
| SQL Injection | Only allow SELECT statements; block DDL/DML keywords in `execute_sql` tool |
| Large result sets | Limit query results to 500 rows |
| DRM-protected Excel | Pre-export to CSV using COM automation (already done) |
| LLM generates incorrect SQL | System prompt includes exact schema; Azure AI Evaluation validates correctness |
| Token limits | Truncate large SQL results before sending to LLM |
| Azure auth failures | Use `az login` before running; `AzureCliCredential` handles token refresh |
| DevUI port conflicts | Default ports 8080/8090; use `serve(port=XXXX)` to customize |
