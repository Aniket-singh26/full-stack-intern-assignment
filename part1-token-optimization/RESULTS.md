# Part 1 — Results: Before / After Token Counts

Sample query: *"Can this customer get a refund on an order placed 46 days ago
given the 45-day policy?"* run through the same 6-step agent pipeline
(classify → retrieve policy → retrieve order data → reason → draft reply →
compliance check).

Run it yourself:

```bash
cd part1-token-optimization
python3 baseline_agent.py
python3 optimized_agent.py
```

## Before (baseline)

| Step | Input tokens |
|---|---|
| 1–6 (each) | ~16,930 |
| **Total** | **~101,580** |

Every step re-sends: full system prompt + tool schemas, the entire 15-section
policy knowledge base, all 30 raw conversation turns, and every prior step's
raw tool output.

## After (optimized)

| Step | Billed tokens | Why |
|---|---|---|
| 1 | ~1,570 | one-time prompt-cache write for system prompt + tools |
| 2–6 (each) | ~1,208 | cache hit — only retrieved policy + rolling summary + query are fresh |
| **Total** | **~7,610** | |

**~92.5% reduction in total input tokens for this query**, with no loss in
the information the model actually needs to answer correctly.

## Optimization-by-optimization tradeoffs

| Optimization | Token impact | Quality tradeoff |
|---|---|---|
| **1. Prompt caching** for the static system prompt + tool schemas | Removes ~5.4K tokens/step after the first call | None — the content is byte-identical, so there's no information loss. Only real cost: cache has a TTL (~5 min on Anthropic), so very bursty/idle traffic patterns get fewer cache hits than steady traffic. |
| **2. Retrieval instead of full-KB stuffing** | Cuts ~16K → ~1K per step (this is the single biggest win) | This is the one with real risk: if retrieval picks the *wrong* section (bad query rewriting, ambiguous request touching two policies), the agent now literally cannot see the right clause and will answer confidently wrong instead of vaguely right. Mitigation used in production: retrieve top-3 sections instead of top-1, and add a fallback "policy not found, escalate" path rather than letting the agent guess. |
| **3. Rolling summary instead of raw history/output accumulation** | Turns an ever-growing 30-turn + 5-blob log into a fixed ~150-token summary | Small risk of the summarizer dropping a detail that turns out to matter 4 steps later (lossy compression vs. the baseline's lossless-but-expensive raw log). Mitigation: keep the raw log in a database keyed by conversation ID so a human (or the agent, via a tool call) can pull the full transcript on demand — the summary is what's *sent to the model by default*, not what's *discarded*. |

## Why these two/three specifically (not just "make prompts shorter")

The brief says "cut usage without breaking output quality" — the instinct to
just truncate or ask the model to "be concise" doesn't work here because the
expensive tokens are almost entirely **input**, not output, and they're
input the agent actually needs *some* form of (policy text, history) to do
its job correctly. So the fix isn't "send less information," it's "send the
same information more efficiently":
- caching removes tokens that are **identical** across calls (zero
  information loss, purely an infra/billing optimization)
- retrieval removes tokens that are **irrelevant** to this specific query
  (some risk, bounded by keeping retrieval quality high)
- summarization removes tokens that are **redundant** once condensed
  (some risk, bounded by keeping the raw source retrievable)

That ordering — cache → retrieve → summarize — is also roughly the order
I'd implement them in a real system, because caching is free/safe and should
always be on, while retrieval and summarization need actual evaluation
against real queries before trusting them in production.
