"""
Azure AI Evaluation tests for the NCR Uber Data Analyst Agent.

Uses azure-ai-evaluation with Foundry project credentials (AzureCliCredential).
No OpenAI API key required — evaluators run through your Foundry-deployed model.

Run:
    pytest tests/test_deepeval.py -v
"""

import asyncio
import os
import pytest
from azure.ai.evaluation import (
    RelevanceEvaluator,
    CoherenceEvaluator,
    GroundednessEvaluator,
    SimilarityEvaluator,
    F1ScoreEvaluator,
)
from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# Model config — uses your Foundry project endpoint + Entra ID (az login)
# Fetches a bearer token upfront to work around azure-ai-evaluation
# credential validation bug on Python 3.13.
# ---------------------------------------------------------------------------
_foundry_endpoint = os.environ["FOUNDRY_PROJECT_ENDPOINT"]
# Extract the base Azure OpenAI endpoint (strip /api/projects/... suffix)
_base_endpoint = _foundry_endpoint.split("/api/")[0] if "/api/" in _foundry_endpoint else _foundry_endpoint

_token_provider = get_bearer_token_provider(
    DefaultAzureCredential(),
    "https://cognitiveservices.azure.com/.default",
)

model_config = {
    "type": "azure_openai",
    "azure_endpoint": _base_endpoint,
    "azure_deployment": os.environ.get("FOUNDRY_MODEL", "gpt-4o"),
    "api_version": "2024-12-01-preview",
    "api_key": _token_provider(),
}

# ---------------------------------------------------------------------------
# Ground truth test data — 4 required questions
# ---------------------------------------------------------------------------
test_data = [
    {
        "query": "How many bookings fall under each Booking Status?",
        "ground_truth": (
            "Completed: ~93000, Cancelled by Driver: ~27000, "
            "No Driver Found: ~10500, Cancelled by Customer: ~10500, Incomplete: ~9000"
        ),
        "context": (
            "ride_bookings table with 150000 rows. Booking_Status values: "
            "Completed (~93000), Cancelled by Driver (~27000), "
            "No Driver Found (~10500), Cancelled by Customer (~10500), Incomplete (~9000)."
        ),
    },
    {
        "query": "What are the counts of bookings by Vehicle Type?",
        "ground_truth": (
            "Auto: ~37419, Go Mini: ~29806, Go Sedan: ~27141, "
            "Bike: ~22517, Premier Sedan: ~18111, eBike: ~10557, Uber XL: ~4449"
        ),
        "context": (
            "ride_bookings table with 150000 rows. Vehicle_Type values: "
            "Auto (~37419), Go Mini (~29806), Go Sedan (~27141), "
            "Bike (~22517), Premier Sedan (~18111), eBike (~10557), Uber XL (~4449)."
        ),
    },
    {
        "query": "What are the most common Driver Cancellation Reason and Incomplete Rides Reason?",
        "ground_truth": (
            "Driver Cancellation: Customer related issue, The customer was coughing/sick, "
            "Personal & Car related issues, More than permitted people. "
            "Incomplete: Customer Demand, Vehicle Breakdown, Other Issue"
        ),
        "context": (
            "ride_bookings table. Driver_Cancellation_Reason top values: "
            "Customer related issue, The customer was coughing/sick, "
            "Personal & Car related issues, More than permitted people. "
            "Incomplete_Rides_Reason top values: Customer Demand, Vehicle Breakdown, Other Issue."
        ),
    },
    {
        "query": "What proportion of bookings were cancelled by the customer vs. the driver vs. No Driver Found?",
        "ground_truth": (
            "Cancelled by Driver: ~18.0%, No Driver Found: ~7.0%, "
            "Cancelled by Customer: ~7.0%"
        ),
        "context": (
            "ride_bookings table with 150000 rows. Cancelled by Driver: ~27000 (18%), "
            "No Driver Found: ~10500 (7%), Cancelled by Customer: ~10500 (7%)."
        ),
    },
]


# ---------------------------------------------------------------------------
# Helper — invoke agent and get response
# ---------------------------------------------------------------------------
def get_agent_response(query: str) -> str:
    """Call the MAF agent and return the text response."""
    from src.agent import create_agent

    agent = create_agent()

    async def _invoke():
        result = await agent.run(query)
        return str(result)

    return asyncio.run(_invoke())


# ---------------------------------------------------------------------------
# Populate responses (runs agent once per question at import time)
# ---------------------------------------------------------------------------
for item in test_data:
    item["response"] = get_agent_response(item["query"])


# ---------------------------------------------------------------------------
# Evaluators (AI-assisted — use Foundry model)
# ---------------------------------------------------------------------------
relevance_evaluator = RelevanceEvaluator(model_config)
coherence_evaluator = CoherenceEvaluator(model_config)
groundedness_evaluator = GroundednessEvaluator(model_config)
similarity_evaluator = SimilarityEvaluator(model_config)

# Non-AI evaluator (no model needed)
f1_evaluator = F1ScoreEvaluator()

SCORE_THRESHOLD = 3  # 1-5 scale; 3 = acceptable


# ---------------------------------------------------------------------------
# Tests — parametrized over the 4 required questions
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("data", test_data, ids=[d["query"][:50] for d in test_data])
def test_relevance(data):
    """Response is relevant to the query."""
    result = relevance_evaluator(query=data["query"], response=data["response"])
    score = result.get("relevance", 0)
    assert score >= SCORE_THRESHOLD, f"Relevance {score}/5 below threshold {SCORE_THRESHOLD}"


@pytest.mark.parametrize("data", test_data, ids=[d["query"][:50] for d in test_data])
def test_coherence(data):
    """Response is coherent and well-structured."""
    result = coherence_evaluator(query=data["query"], response=data["response"])
    score = result.get("coherence", 0)
    assert score >= SCORE_THRESHOLD, f"Coherence {score}/5 below threshold {SCORE_THRESHOLD}"


@pytest.mark.parametrize("data", test_data, ids=[d["query"][:50] for d in test_data])
def test_groundedness(data):
    """Response is grounded in the provided context."""
    result = groundedness_evaluator(
        query=data["query"], response=data["response"], context=data["context"],
    )
    score = result.get("groundedness", 0)
    assert score >= SCORE_THRESHOLD, f"Groundedness {score}/5 below threshold {SCORE_THRESHOLD}"


@pytest.mark.parametrize("data", test_data, ids=[d["query"][:50] for d in test_data])
def test_similarity(data):
    """Response is similar to the expected ground truth."""
    result = similarity_evaluator(
        query=data["query"], response=data["response"], ground_truth=data["ground_truth"],
    )
    score = result.get("similarity", 0)
    assert score >= SCORE_THRESHOLD, f"Similarity {score}/5 below threshold {SCORE_THRESHOLD}"


@pytest.mark.parametrize("data", test_data, ids=[d["query"][:50] for d in test_data])
def test_f1_score(data):
    """Response has reasonable token overlap with ground truth."""
    result = f1_evaluator(response=data["response"], ground_truth=data["ground_truth"])
    score = result.get("f1_score", 0)
    assert score >= 0.2, f"F1 score {score:.2f} below threshold 0.2"
