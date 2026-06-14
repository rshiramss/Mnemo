"""Person A — OpenAI-compatible inference proxy.

Sits between OpenClaw and vLLM. Each turn: recall repo-scoped memory (Person B),
forward to vLLM and stream back, optionally append a guard warning (Person C),
then fire-and-forget capture the turn (Person B).
"""
