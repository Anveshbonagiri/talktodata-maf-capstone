"""
Run all Azure AI Evaluations and generate a results plot.

Usage:
    python tests/run_evaluation_plot.py

Produces: outputs/evaluation_results.png
"""

import asyncio
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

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
# Model config — built lazily so the token is fresh when evaluators are created
# ---------------------------------------------------------------------------
_foundry_endpoint = os.environ["FOUNDRY_PROJECT_ENDPOINT"]
_base_endpoint = _foundry_endpoint.split("/api/")[0] if "/api/" in _foundry_endpoint else _foundry_endpoint
_deployment = os.environ.get("FOUNDRY_MODEL", "gpt-4.1")


def _fresh_model_config():
    """Return model_config with a freshly-minted bearer token."""
    token_provider = get_bearer_token_provider(
        DefaultAzureCredential(),
        "https://cognitiveservices.azure.com/.default",
    )
    return {
        "type": "azure_openai",
        "azure_endpoint": _base_endpoint,
        "azure_deployment": _deployment,
        "api_version": "2024-10-21",
        "api_key": token_provider(),
    }

# ---------------------------------------------------------------------------
# Test data
# ---------------------------------------------------------------------------
test_data = [
    {
        "query": "How many bookings fall under each Booking Status?",
        "short_label": "Booking Status",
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
        "short_label": "Vehicle Type",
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
        "short_label": "Cancel Reasons",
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
        "short_label": "Cancel Proportions",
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


def get_agent_response(query: str) -> str:
    from src.agent import create_agent
    agent = create_agent()

    async def _invoke():
        result = await agent.run(query)
        return str(result)

    return asyncio.run(_invoke())


def run_evaluations():
    """Run all evaluations and return a scores dict."""
    print("=" * 60)
    print("Running Azure AI Evaluation Suite")
    print("=" * 60)

    # Get agent responses
    for i, item in enumerate(test_data, 1):
        print(f"\n[{i}/4] Querying agent: {item['short_label']}...")
        item["response"] = get_agent_response(item["query"])
        print(f"  Response length: {len(item['response'])} chars")

    # Fresh token for evaluators (avoids stale token after long agent queries)
    print("\nRefreshing token for evaluators...")
    model_config = _fresh_model_config()

    # Create evaluators
    relevance = RelevanceEvaluator(model_config)
    coherence = CoherenceEvaluator(model_config)
    groundedness = GroundednessEvaluator(model_config)
    similarity = SimilarityEvaluator(model_config)
    f1 = F1ScoreEvaluator()

    evaluators = {
        "Relevance": lambda d: relevance(query=d["query"], response=d["response"]).get("relevance", 0),
        "Coherence": lambda d: coherence(query=d["query"], response=d["response"]).get("coherence", 0),
        "Groundedness": lambda d: groundedness(query=d["query"], response=d["response"], context=d["context"]).get("groundedness", 0),
        "Similarity": lambda d: similarity(query=d["query"], response=d["response"], ground_truth=d["ground_truth"]).get("similarity", 0),
        "F1 Score": lambda d: f1(response=d["response"], ground_truth=d["ground_truth"]).get("f1_score", 0),
    }

    # Run all evaluations with error handling
    scores = {}
    for eval_name, eval_fn in evaluators.items():
        scores[eval_name] = []
        for item in test_data:
            print(f"  Evaluating {eval_name} for {item['short_label']}...", end=" ")
            try:
                score = eval_fn(item)
            except Exception as e:
                print(f"ERROR: {e}")
                score = 0
            scores[eval_name].append(score)
            print(f"{score}")

    return scores


def create_plot(scores):
    """Generate evaluation results plot."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    questions = [d["short_label"] for d in test_data]
    eval_names = list(scores.keys())
    n_questions = len(questions)
    n_evals = len(eval_names)

    # --- Figure 1: Grouped bar chart (scores per question) ---
    fig, axes = plt.subplots(1, 2, figsize=(18, 7))

    # Left plot: grouped bars
    ax = axes[0]
    x = np.arange(n_questions)
    width = 0.15
    colors = ["#2196F3", "#4CAF50", "#FF9800", "#9C27B0", "#F44336"]

    for i, (eval_name, color) in enumerate(zip(eval_names, colors)):
        vals = scores[eval_name]
        # Scale F1 to 0-5 range for visual comparison
        display_vals = [v * 5 if eval_name == "F1 Score" else v for v in vals]
        bars = ax.bar(x + i * width, display_vals, width, label=eval_name, color=color, alpha=0.85)
        for bar, val in zip(bars, vals):
            label = f"{val:.2f}" if eval_name == "F1 Score" else f"{val}"
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.08,
                    label, ha="center", va="bottom", fontsize=8, fontweight="bold")

    ax.set_xlabel("Question", fontsize=12)
    ax.set_ylabel("Score (AI: 1-5, F1: scaled to 5)", fontsize=12)
    ax.set_title("Evaluation Scores by Question", fontsize=14, fontweight="bold")
    ax.set_xticks(x + width * (n_evals - 1) / 2)
    ax.set_xticklabels(questions, fontsize=10)
    ax.set_ylim(0, 6)
    ax.axhline(y=3, color="red", linestyle="--", alpha=0.5, label="Threshold (3)")
    ax.legend(fontsize=9, loc="upper left")
    ax.grid(axis="y", alpha=0.3)

    # Right plot: average scores per evaluator (horizontal bar)
    ax2 = axes[1]
    avg_scores = []
    for eval_name in eval_names:
        vals = scores[eval_name]
        avg = sum(vals) / len(vals)
        # Scale F1 for display
        display_avg = avg * 5 if eval_name == "F1 Score" else avg
        avg_scores.append((avg, display_avg))

    y_pos = np.arange(n_evals)
    display_avgs = [a[1] for a in avg_scores]
    raw_avgs = [a[0] for a in avg_scores]
    bars = ax2.barh(y_pos, display_avgs, color=colors, alpha=0.85)

    for bar, (raw, display) in zip(bars, avg_scores):
        label = f"{raw:.2f}" if raw < 1 else f"{raw:.1f}/5"
        ax2.text(bar.get_width() + 0.1, bar.get_y() + bar.get_height() / 2,
                 label, ha="left", va="center", fontsize=11, fontweight="bold")

    ax2.set_xlabel("Average Score", fontsize=12)
    ax2.set_title("Average Score per Evaluator", fontsize=14, fontweight="bold")
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(eval_names, fontsize=11)
    ax2.set_xlim(0, 6)
    ax2.axvline(x=3, color="red", linestyle="--", alpha=0.5, label="Threshold")
    ax2.grid(axis="x", alpha=0.3)

    plt.suptitle("NCR Uber Data Analyst — Agent Evaluation Results",
                 fontsize=16, fontweight="bold", y=1.02)
    plt.tight_layout()

    output_dir = os.path.join(os.path.dirname(__file__), "..", "outputs")
    os.makedirs(output_dir, exist_ok=True)
    filepath = os.path.join(output_dir, "evaluation_results.png")
    plt.savefig(filepath, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"\nPlot saved to: {os.path.abspath(filepath)}")

    # Also save raw scores as JSON
    json_path = os.path.join(output_dir, "evaluation_results.json")
    results = {
        "questions": [d["short_label"] for d in test_data],
        "scores": scores,
    }
    with open(json_path, "w") as f:
        json.dump(results, f, indent=2)
    print(f"Scores saved to: {os.path.abspath(json_path)}")


if __name__ == "__main__":
    scores = run_evaluations()

    print("\n" + "=" * 60)
    print("Results Summary")
    print("=" * 60)
    for eval_name, vals in scores.items():
        avg = sum(vals) / len(vals)
        fmt = f"{avg:.2f}" if eval_name == "F1 Score" else f"{avg:.1f}/5"
        status = "PASS" if (avg >= 3 if eval_name != "F1 Score" else avg >= 0.2) else "FAIL"
        print(f"  {eval_name:15s}  avg={fmt}  [{status}]")

    create_plot(scores)
