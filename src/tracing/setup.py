from dotenv import load_dotenv

load_dotenv()


async def setup_foundry_tracing(client):
    """Configure Azure Monitor tracing via Foundry project.

    Automatically retrieves the Application Insights connection string
    from the Foundry project and sets up traces, logs, and metrics.
    """
    await client.configure_azure_monitor(
        enable_sensitive_data=True,
        enable_live_metrics=True,
    )
    print("Foundry Azure Monitor tracing configured.")


def setup_otlp_tracing():
    """Configure tracing via standard OTEL environment variables.

    Set OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317 for Aspire Dashboard.
    """
    from agent_framework.observability import configure_otel_providers

    configure_otel_providers(enable_sensitive_data=True)
    print("OTLP tracing configured.")


def setup_console_tracing():
    """Console-only tracing for local development."""
    from agent_framework.observability import configure_otel_providers

    configure_otel_providers(
        enable_console_exporters=True,
        enable_sensitive_data=True,
    )
    print("Console tracing configured.")
