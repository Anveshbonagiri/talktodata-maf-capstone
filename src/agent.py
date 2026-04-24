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

Question-specific guidance:

Q: Booking Status Analysis (how many bookings per status)
- SQL: SELECT Booking_Status, COUNT(*) as count FROM ride_bookings GROUP BY Booking_Status ORDER BY count DESC
- Viz: create_bar_chart with label=Booking_Status, value=count
- Summary: list each status with its count

Q: Vehicle Type Distribution (counts by vehicle type)
- SQL: SELECT Vehicle_Type, COUNT(*) as count FROM ride_bookings GROUP BY Vehicle_Type ORDER BY count DESC
- Viz: create_pie_chart with label=Vehicle_Type, value=count
- Summary: present as a table showing each type and its count

Q: Cancellation Reasons (most common driver cancellation and incomplete ride reasons)
- Two queries needed:
  1. SELECT Driver_Cancellation_Reason, COUNT(*) as count FROM ride_bookings WHERE Driver_Cancellation_Reason IS NOT NULL AND Driver_Cancellation_Reason != '' GROUP BY Driver_Cancellation_Reason ORDER BY count DESC
  2. SELECT Incomplete_Rides_Reason, COUNT(*) as count FROM ride_bookings WHERE Incomplete_Rides_Reason IS NOT NULL AND Incomplete_Rides_Reason != '' GROUP BY Incomplete_Rides_Reason ORDER BY count DESC
- Summary: ranked list with percentages for each reason category

Q: Cancellation Proportions (customer vs driver vs no driver found)
- SQL: SELECT Booking_Status, COUNT(*) as count, ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM ride_bookings), 2) as percentage FROM ride_bookings WHERE Booking_Status IN ('Cancelled by Customer', 'Cancelled by Driver', 'No Driver Found') GROUP BY Booking_Status ORDER BY count DESC
- Viz: create_pie_chart with label=Booking_Status, value=count
- Summary: percentage breakdown of each cancellation type
"""


def create_client() -> FoundryChatClient:
    """Create a FoundryChatClient for Azure AI Foundry."""
    return FoundryChatClient(
        project_endpoint=FOUNDRY_PROJECT_ENDPOINT,
        model=FOUNDRY_MODEL,
        credential=AzureCliCredential(),
    )


def create_agent(client: FoundryChatClient | None = None) -> Agent:
    """Create the data analyst Agent with SQL and visualization tools."""
    if client is None:
        client = create_client()

    return Agent(
        client=client,
        name="DataAnalyst",
        description="NCR Uber ride bookings data analyst agent",
        instructions=SYSTEM_PROMPT,
        tools=[get_schema, execute_sql, create_bar_chart, create_pie_chart],
    )


async def main():
    """Run the agent in a multi-turn interactive loop."""
    agent = create_agent()
    session = agent.create_session()

    print("NCR Uber Data Analyst Agent (type 'quit' to exit)")
    print("-" * 50)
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
