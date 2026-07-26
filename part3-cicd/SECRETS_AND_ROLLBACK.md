# Part 3 — Secrets Handling & Rollback Plan

## How I'd handle secrets/API keys in this pipeline

1. **GitHub Encrypted Secrets, never in code or logs.** Anything sensitive
   (deploy hook URL, cloud API keys, DB credentials) lives in
   `Settings → Secrets and variables → Actions`, referenced in the workflow
   as `${{ secrets.NAME }}`. Never committed, never echoed to logs (GitHub
   auto-masks known secret values in logs, but I'd still avoid printing them
   even masked).

2. **Environment-scoped secrets, not repo-wide.** The workflow uses a
   `staging` GitHub Environment for the deploy job. Staging and production
   secrets are scoped to their own environments, so a bug/compromise in the
   staging deploy job can't read production credentials — they're not even
   in scope. Production environments would also get required reviewers
   (manual approval before the job can use prod secrets).

3. **Least privilege.** The token used by CI should only be able to do the
   one thing it needs (trigger a deploy hook / push to one specific
   registry), not a broad admin key. Where the provider supports it (AWS,
   GCP), I'd use **OIDC federation** instead of a long-lived static API key
   at all — GitHub Actions can request short-lived cloud credentials at
   runtime tied to the specific repo/workflow, so there's no standing secret
   to leak in the first place. I used a deploy-hook URL in this demo because
   it's provider-agnostic, but OIDC is what I'd push for on a real cloud
   deploy target.

4. **Rotation and audit.** Secrets get rotated on a schedule and immediately
   on any suspected leak (e.g. an accidental commit, even if force-pushed
   over — assume it's compromised the moment it touched a remote). GitHub
   logs which workflow runs accessed which secrets, which I'd check
   periodically.

5. **Local dev never uses prod secrets.** `.env.example` (checked in, no real
   values) documents what's needed; real `.env` is gitignored. Never share
   the actual `.env` file, even in Slack/DMs.

## Rollback plan — first 5 minutes if a deploy breaks production

**First move: stop the bleeding, don't investigate yet.**

1. **Minute 0–1: confirm it's actually the deploy.** Check the health check /
   error-rate dashboard against the deploy timestamp. If errors started
   right when the new version went live, it's the deploy — proceed to
   rollback immediately rather than debugging live.

2. **Minute 1–3: roll back to the last known-good version**, not fix forward.
   Concretely, whichever is fastest for the actual infra:
   - Re-run the previous successful deploy job (most CD setups keep the last
     N build artifacts/images, so "redeploy previous" is usually faster than
     a `git revert` + full pipeline re-run), or
   - `git revert` the merge commit and push — triggers the same pipeline
     to redeploy the prior state, or
   - If using blue/green or a platform with instant traffic-switch (Render,
     Vercel, ECS with a previous task definition), flip traffic back to the
     previous deployment directly — this is the fastest option when
     available and I'd set this up as the default rollback mechanism rather
     than relying on rebuilding.
   The instinct to "just push a quick fix" is the wrong move under pressure —
   a hotfix written in a panic, untested, is how a bad deploy becomes a worse
   one. Rollback first, root-cause after.

3. **Minute 3–5: verify and communicate.** Confirm the health check /error
   rate is back to baseline post-rollback. Post in the team channel: what
   broke, what was rolled back to, current status, and that a fix is being
   worked on (not "it's fixed" until it's verified).

**After the first 5 minutes:** freeze further merges to main until root
cause is found, reproduce the bug against staging, write the fix, and — this
is the step people skip — add a regression test or a stricter staging health
check that would have caught it, so the same failure mode can't reach
production again silently.
