import logging
import os

from agent_framework import Agent
from agent_framework.devui import serve
from agent_framework.foundry import FoundryChatClient
from azure.identity.aio import AzureCliCredential
from dotenv import load_dotenv

from src.tools import get_schema, execute_sql, create_bar_chart, create_pie_chart
from src.agent import SYSTEM_PROMPT
from src.tracing.setup import setup_console_tracing

load_dotenv()


def main():
    """Launch DevUI with the data analyst agent."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    # Enable tracing before creating agents
    setup_console_tracing()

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
