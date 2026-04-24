# Agentic AI — Talk to Your Data (NCR Uber Dataset)

A conversational AI system using **Microsoft Agent Framework** that lets users ask natural language questions about the NCR Uber ride bookings dataset (150,000 rows, 21 columns). The agent translates questions into SQL, executes them against a local SQLite database, and returns results with inline chart visualizations via MAF's DevUI.

## Quick Start

### Option A — Local Development

#### Prerequisites
- Python 3.10+
- Azure CLI (`az login` for authentication)
- Azure AI Foundry project with a deployed model (e.g., gpt-4.1)

#### Setup

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Authenticate with Azure
az login

# 3. Configure environment (local secrets)
cp .env.example .env
# Edit .env — set FOUNDRY_PROJECT_ENDPOINT, FOUNDRY_MODEL
# Leave SECRET_SOURCE=local

# 4. Import data into SQLite
python data/import_data.py

# 5. Launch DevUI
python devui_app.py
# Opens browser at http://localhost:8090
```

### Option B — GitHub Codespaces (Cloud)

#### Prerequisites
- A GitHub Codespace on this repo
- Azure AI Foundry project with a deployed model

#### Setup

```bash
# 1. The devcontainer auto-installs dependencies + imports data on creation

# 2. Authenticate with Azure (device-code flow in Codespaces)
az login --use-device-code

# 3. Set your Foundry config (or add to Codespaces Secrets in repo settings)
export FOUNDRY_PROJECT_ENDPOINT=https://<your-project>.services.ai.azure.com/api/projects/proj-default
export FOUNDRY_MODEL=gpt-4.1

# 4. Launch DevUI
python devui_app.py
# Port 8090 is auto-forwarded — click the URL in the Ports tab
```

> **Tip:** To avoid setting env vars each time, add `FOUNDRY_PROJECT_ENDPOINT` and
> `FOUNDRY_MODEL` as **Codespaces Secrets** in your repo's
> Settings → Secrets and variables → Codespaces.

### Running Tests

```bash
# Unit tests
pytest tests/test_agent.py -v

# Azure AI Evaluation suite (uses Foundry credentials, no OpenAI key needed)
pytest tests/test_deepeval.py -v
```

## Project Structure

```
AIApprenticeProject/
├── .devcontainer/
│   └── devcontainer.json # GitHub Codespaces / Dev Container configuration
├── .env.example          # Environment variable template (local + Key Vault modes)
├── requirements.txt      # Python dependencies
├── devui_app.py          # DevUI launcher (in-memory mode)
├── ncr_data.csv          # Source CSV dataset (150,000 rows)
├── data/
│   └── import_data.py    # CSV → SQLite import script
├── db/
│   └── ncr_rides.db      # SQLite database (auto-created by import_data.py)
├── src/
│   ├── __init__.py       # Lazy agent loader for DevUI directory discovery
│   ├── agent.py          # Agent definition + system prompt
│   ├── config.py         # Configuration (local .env or Azure Key Vault secrets)
│   ├── tools.py          # Agent tools (get_schema, execute_sql, create_bar_chart, create_pie_chart)
│   └── tracing/
│       └── setup.py      # Tracing setup (console, OTLP, Azure Monitor)
├── tests/
│   ├── test_agent.py         # Unit tests for SQL and visualization tools
│   ├── test_deepeval.py      # Azure AI Evaluation tests (5 evaluators, 4 test questions)
│   └── run_evaluation_plot.py # Evaluation score visualization script
└── outputs/              # Generated chart PNGs + evaluation results
```

## Agent Tools

| Tool | Description |
|------|-------------|
| `get_schema()` | Returns the `ride_bookings` table schema (column names and types) |
| `execute_sql(query)` | Executes a read-only SQL SELECT query and returns results as JSON (max 500 rows) |
| `create_bar_chart(data_json, title, x_label, y_label)` | Creates a bar chart PNG, saves to `outputs/`, and returns the image inline in chat |
| `create_pie_chart(data_json, title)` | Creates a pie chart PNG, saves to `outputs/`, and returns the image inline in chat |

Chart tools return `Content.from_data()` objects so images render directly in DevUI instead of as text links.

## Architecture

- **Agent Framework**: `agent-framework` v1.0.0+ with `@tool` decorator for function tools
- **Client**: `FoundryChatClient` with `AzureCliCredential` (Entra ID, no API keys)
- **DevUI**: `agent-framework-devui` web interface at localhost:8090
- **Database**: SQLite (`db/ncr_rides.db`), table `ride_bookings`, 150,000 rows, 21 columns
- **Tracing**: `agent_framework.observability.configure_otel_providers()` with console, OTLP, or Azure Monitor exporters
- **Evaluation**: `azure-ai-evaluation` with `RelevanceEvaluator`, `CoherenceEvaluator`, `GroundednessEvaluator`, `SimilarityEvaluator`, `F1ScoreEvaluator` (uses Foundry credentials via `DefaultAzureCredential`)

## Required Questions

1. **Booking Status Analysis** — How many bookings fall under each Booking Status? → Bar chart + summary
2. **Vehicle Type Distribution** — What are the counts of bookings by Vehicle Type? → Pie chart + table
3. **Cancellation Reasons** — What are the most common Driver Cancellation Reason and Incomplete Rides Reason? → Ranked list + percentages
4. **Cancellation Proportions** — What proportion of bookings were cancelled by the customer vs. the driver vs. No Driver Found? → Pie chart + percentage breakdown

## Tracing Options

```bash
# Option A: Console tracing (default in devui_app.py)
# No additional setup needed

# Option B: Aspire Dashboard (local OTLP)
docker run --rm -it -d -p 18888:18888 -p 4317:18889 --name aspire mcr.microsoft.com/dotnet/aspire-dashboard:latest
# Set OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317 in .env

# Option C: Azure Monitor (Foundry project)
# Uses client.configure_azure_monitor() — auto-retrieves connection string
```
