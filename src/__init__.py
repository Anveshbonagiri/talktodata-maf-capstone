# Agent export for DevUI directory discovery.
# Only instantiate when this module is loaded by DevUI (not during tests/imports).
# Usage: `devui /path/to/src`

def _get_agent():
    from src.agent import create_agent
    return create_agent()

