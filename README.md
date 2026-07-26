# Full Stack Intern Assignment — Integral Solution

Submission for the Full Stack Intern assignment (via Internshala). Covers
token/cost optimization, debugging methodology, and CI/CD + deployment
discipline. This README summarizes what was done and why in each part; full
detail is in each part's own folder.

## Repo structure

```
.
├── app/                          # small sample app used as the CI/CD deploy target
│   ├── app.py
│   ├── requirements.txt
│   └── tests/test_app.py
├── .github/workflows/ci-cd.yml   # Part 3: lint+test on push, deploy on merge to main
├── part1-token-optimization/
│   ├── baseline_agent.py         # simulates the expensive ~100K-token pattern
│   ├── optimized_agent.py        # same task, 3 stacked optimizations applied
│   ├── assets/                   # synthetic system prompt / tools / policy KB
│   └── RESULTS.md                # before/after numbers + quality tradeoffs
├── part2-debugging/
│   └── DEBUGGING.md              # step-by-step debugging process
└── part3-cicd/
    └── SECRETS_AND_ROLLBACK.md   # secrets handling + rollback plan
```

## Part 1 — Token/cost optimization

**What:** A runnable simulation of the described scenario — a 6-step agent
pipeline that re-sends a full system prompt, a 15-section policy knowledge
base, 30 turns of conversation history, and raw prior-step output on *every*
step. That reproduces the ~100K-input-token problem from the brief.

**Optimizations implemented** (`optimized_agent.py`):
1. **Prompt caching** for the static system prompt + tool schemas (identical
   every call → cache instead of resend).
2. **Retrieval instead of full-KB stuffing** (only the relevant policy
   section goes in the prompt, not all 15).
3. **Rolling summary instead of raw history accumulation** (fixed-size
   structured summary replaces an ever-growing raw log).

**Result:** ~101,580 → ~7,610 tokens for the same sample query (~92.5%
reduction). Full numbers and the honest tradeoffs/risks of each optimization
are in `part1-token-optimization/RESULTS.md` — retrieval and summarization
aren't free; caching is.

**Why this structure:** the brief asks for optimizations that don't break
output quality. Caching is genuinely free (no information lost). Retrieval
and summarization *do* carry real risk (wrong section retrieved, detail
dropped in summary) — I've written those tradeoffs out explicitly rather
than pretending they don't exist, because in a real system that's exactly
the judgment call an intern would need to be able to articulate.

## Part 2 — Debugging

**What:** `part2-debugging/DEBUGGING.md` — a concrete, ordered process for
the three-symptom failure described (intermittent timeout / malformed
output / silent wrong data), covering:
- making the intermittent failure observable first (structured per-step
  logging, tracing, correlation IDs) before attempting any fix
- isolating each symptom separately, since three symptoms usually means
  three different root causes
- bisecting the pipeline step-by-step rather than treating it as one black
  box
- exactly what logs/tools I'd pull for each symptom, and why

I treated this as "explain your actual process," not "here's a checklist" —
the doc is written the way I'd actually talk through it live, including
which failure mode (silent wrong data) I'd be most worried about and why.

## Part 3 — CI/CD and deployment

**What:**
- `.github/workflows/ci-cd.yml` — runs `ruff` lint + `pytest` on every push,
  and deploys to a staging environment (via a deploy-hook pattern, provider-
  agnostic) only after tests pass on a push to `main`, gated with a GitHub
  `staging` Environment.
- `part3-cicd/SECRETS_AND_ROLLBACK.md` — how secrets are scoped (GitHub
  Encrypted Secrets, environment-scoped, least-privilege, OIDC preferred
  over long-lived keys where the provider supports it), and the concrete
  first-5-minutes rollback plan if a deploy breaks production (roll back to
  last-known-good first, don't fix forward under pressure, verify, then
  communicate).

## Running it locally

```bash
# Part 1
cd part1-token-optimization
python3 baseline_agent.py
python3 optimized_agent.py

# Part 3 — the sample app
cd app
pip install -r requirements.txt
ruff check .
pytest tests/ -v
```

## Note on the video interview

Per the assignment brief, a video interview walking through this repo is
required for submission — this README and the per-part docs are written to
double as the talking-points outline for that walkthrough.
