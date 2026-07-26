"""
BASELINE (expensive) agent pipeline.

This simulates the common failure pattern behind a 100K-input-token query:
a support/research agent that, on every single call, re-sends:

  1. The full static system instructions + tool schemas
  2. The ENTIRE knowledge base (all policy docs), not just what's relevant
  3. The FULL raw conversation history, uncompressed
  4. The full raw output of every previous step (not summarized)

It "works" -- output quality is fine -- but every one of the ~6 steps in the
pipeline pays for all of that context again, even though most of it is
identical or irrelevant to the current step.
"""

def count_tokens(text: str) -> int:
    """
    Approximate token count using the standard rule of thumb documented by
    OpenAI/Anthropic (~4 characters per token for English text). This sandbox
    has no network access to download a real BPE tokenizer file, so this
    approximation is used instead. Swap this for `tiktoken` or the Anthropic
    token-counting API in a real environment -- the *relative* before/after
    reduction reported here will hold either way, since it depends on how
    much raw text we stop sending, not on tokenizer precision.
    """
    return max(1, len(text) // 4)


# --- Simulated static assets (kept small here for the demo; in the real
# scenario these are the multi-thousand-token chunks that get resent) ---

SYSTEM_PROMPT = open("assets/system_prompt.txt").read()
TOOL_SCHEMAS = open("assets/tool_schemas.json").read()
FULL_KNOWLEDGE_BASE = open("assets/knowledge_base.txt").read()  # ALL docs


def build_baseline_prompt(conversation_history: list[str], step_output_log: list[str], user_query: str) -> str:
    """
    This is what actually gets sent to the model on EVERY step of the
    pipeline in the baseline version.
    """
    parts = [
        SYSTEM_PROMPT,
        TOOL_SCHEMAS,
        "FULL KNOWLEDGE BASE (all docs, every step):",
        FULL_KNOWLEDGE_BASE,
        "FULL CONVERSATION HISTORY (raw, uncompressed):",
        "\n".join(conversation_history),
        "RAW OUTPUT OF EVERY PREVIOUS STEP (unsummarized):",
        "\n".join(step_output_log),
        f"CURRENT USER QUERY:\n{user_query}",
    ]
    return "\n\n".join(parts)


if __name__ == "__main__":
    # A sample multi-step run: 6 pipeline steps, each resending everything.
    conversation_history = [f"Turn {i}: user/agent exchange about refund policy edge case {i}" for i in range(1, 31)]
    step_output_log = [f"Step {i} raw tool output: {{'status': 'ok', 'data': [...] }} (long raw JSON blob)" for i in range(1, 6)]
    user_query = "Can this customer get a refund on an order placed 46 days ago given the 45-day policy?"

    total = 0
    for step in range(1, 7):
        prompt = build_baseline_prompt(conversation_history, step_output_log, user_query)
        t = count_tokens(prompt)
        total += t
        print(f"Step {step}: {t:,} input tokens")

    print(f"\nTOTAL for this query across {6} steps: {total:,} tokens")
