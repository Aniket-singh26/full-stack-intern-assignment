# Part 2 — Debugging an Intermittently Failing Multi-Step Agent Pipeline

Symptoms given: sometimes it times out, sometimes it returns malformed
output, sometimes it silently succeeds with wrong data. Three different
symptoms usually means **three different root causes co-existing**, not one
bug — so the first goal isn't "fix it," it's "split the one vague bug report
into three separate, reproducible bug reports."

## Step 1 — Make the failure observable before touching any code

You cannot debug "intermittent." First move is always to get logging/tracing
good enough that intermittent becomes deterministic-on-inspection.

- Check if there's already structured logging per pipeline step (step name,
  input hash, output, latency, token count, model/tool call ids). If not,
  this is the first thing I add — you cannot isolate a multi-step failure by
  staring at a final output.
- Turn on request-level tracing if the stack has it (LangSmith, Langfuse,
  OpenTelemetry spans, or even just correlation IDs threaded through every
  step and logged to stdout/a log store). The goal: for any single failed
  run, I can reconstruct exactly what each step received and returned.
- Pull recent logs and bucket failures by symptom:
  - timeouts → which step timed out, and what was the input size/complexity
    at that step?
  - malformed output → what did the raw model/tool response look like
    (truncated JSON? extra prose wrapping the JSON? wrong schema)?
  - silent wrong data → this is the scariest one because there's no error to
    grep for. I'd look for cases where output *shape* was valid but content
    was wrong, and check if there's an eval/golden-set to catch these, or if
    I need to build one from scratch first.

## Step 2 — Isolate per-symptom

**Timeouts**
- Check if timeout correlates with input size (the token-bloat problem from
  Part 1 often shows up here too — large inputs are slow *and* sometimes hit
  provider-side timeouts).
- Check if it's a specific step (e.g. a tool call to an external API with no
  timeout/retry config of its own) vs. the model call itself.
- Check concurrency: if multiple pipeline steps or multiple user requests
  share a connection pool/rate limit, timeouts can be a queuing symptom, not
  a slowness symptom — I'd check provider dashboard for 429s right before the
  timeout window.

**Malformed output**
- Check the raw, unparsed model response (not the app's parsed/post-processed
  version — logging only the parsed version is the single most common reason
  this kind of bug takes forever to find). Usually it's one of:
  - the model wrapped JSON in prose or markdown fences and the parser is
    naive about stripping that
  - a schema/tool-call validation step is missing, so a slightly malformed
    response isn't caught until three steps downstream
  - non-determinism at higher temperature occasionally breaking structured
    output — check if temperature=0 (or a JSON mode / structured-output
    feature) is actually being used for the steps that need parseable output
- Add a strict schema validation gate immediately after the model call
  (e.g. Pydantic/JSON schema validation) that fails loud and early instead of
  letting a malformed object flow three steps deeper before something
  downstream throws a confusing unrelated error.

**Silently wrong data (the dangerous one)**
- This is almost never a "crash" bug — it's a logic/prompt bug or a race
  condition. I'd check:
  - is a step reading stale/cached data (e.g. a cache key collision, or a
    previous run's context leaking into this run — very common in agent
    frameworks that reuse memory/session objects across requests without
    fully resetting state)
  - is there a race condition where two steps write to shared state
    concurrently and one clobbers the other
  - did a prompt change upstream shift the model's behavior on an edge case
    that isn't in the eval set
- Build (or check for) a small golden-set of past queries with known-correct
  outputs, and run the pipeline against it whenever this symptom is
  suspected, to see if it's a regression vs. always-been-slightly-wrong.

## Step 3 — Bisect the pipeline itself

Multi-step pipelines fail in ways that look like "the pipeline is broken"
but are actually "step 4 of 6 is broken and everything after it just
inherits garbage." So:
- Re-run the exact same failing input with logging/tracing on, and manually
  inspect the output of every intermediate step, not just the final one.
- If the framework supports it, replay from a specific step with saved
  intermediate state, instead of re-running the whole pipeline every time —
  much faster iteration loop.
- Check step boundaries for implicit assumptions: does step N assume step
  N-1's output always has a certain field present? That's a very common
  "works 95% of the time" bug.

## Step 4 — Once isolated, fix at the right layer

- Timeout → add explicit per-step timeouts + retry with backoff (and cap
  retries — silent infinite retry is its own bug), and/or cut input size
  (Part 1 techniques) if the timeout is size-driven.
- Malformed output → add a validation/repair step (re-ask the model to fix
  its own malformed output against the schema, with the error message,
  before failing the whole pipeline) and pin temperature/use structured
  output mode for steps that must be machine-parseable.
- Silent wrong data → fix the state-isolation/race-condition bug, and add
  the input to a permanent regression eval set so it can't silently
  regress again.

## Tools/logs I'd actually pull, concretely

- Structured per-step logs (input, output, latency, token count, model
  params) — first thing to check.
- Raw unparsed model responses for the malformed-output cases specifically.
- Provider-side dashboard (rate limits, 429s, latency percentiles) for the
  timeout cases.
- A diff between two runs of the *same* input if one succeeded and one
  didn't — to check for non-determinism, caching, or state leakage.
- Git blame / recent deploy history correlated with when the failure rate
  changed, in case this is a regression rather than a pre-existing bug.
