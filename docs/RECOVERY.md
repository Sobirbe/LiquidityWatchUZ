# Release integrity and recovery (B07)

## What is published

A release package is exactly four files: `snapshot.json`, `index.html`,
`release.json`, `.nojekyll`. Raw CBU downloads, the SQLite database and any
credentials are never part of the package; raw payloads stay runner-local at
content-addressed paths `raw/<source>/<sha256>` and are written atomically
(temp sibling + rename) and hash-reverified before reuse
(`liquiditywatch/source_store.py`).

Each data release carries:

- `release_id` (`lw-<20 hex>`), identical in the snapshot audit and
  `release.json`. A dashboard-only republish from the verified snapshot
  retains the data release ID and updates only the `index.html` hash.
- `previous_release`: previous release ID, generation time, schema,
  SHA-256 of the exact previous snapshot bytes, and daily/monthly/quarterly
  coverage endpoints (`null` for a first release).
- `revision_log`: counts of observations added/removed, values revised,
  values becoming missing/available, quarterly-review additions/revisions,
  concentration quarters added and policy-interval changes versus the
  previous release, with at most 25 value-level examples.
- `files`: SHA-256 of `snapshot.json` and `index.html`.

## How a candidate becomes production

1. The build validates the candidate against the verified baseline
   (schema, exact series set, date order, freshness, and no coverage
   regression: first/last dates, observation counts, concentration
   quarters, quarterly-review keys, policy coverage and registry IDs must
   not shrink).
2. The package is written to a staging directory, fsynced, verified
   (exact file set, non-empty, JSON parses, hashes match, audit/manifest
   agree, release chain and revision log consistent) and only then renamed
   into place. An existing output directory is never overwritten.
3. The workflow persists the verified package to the `public-data` branch
   in a single commit, then deploys the same artifact to GitHub Pages.
   The branch update is atomic; the Pages deployment is a separate step,
   so a deploy failure can leave the live site behind the verified branch.
   The public monitor detects that mismatch (live snapshot hash versus
   persisted snapshot hash) and the dashboard-publication workflow
   republishes the verified snapshot. This separation is a GitHub Pages
   constraint; no workflow change can make branch push and Pages deploy a
   single transaction.
4. Any build failure prints a bounded structured diagnostic
   (`failure_diagnostic`: stage, error type, redacted/truncated message,
   `production_preserved: true`) and persistence never runs, so the
   last-known-good snapshot remains production.

## Verify a package locally

```sh
python -m liquiditywatch.release_package verify path/to/package
python -m liquiditywatch.release_package verify path/to/package \
  --expected-previous-snapshot-sha256 <sha256 of baseline snapshot.json>
```

## Recovery procedure

- **Build/source failure:** do nothing to production. Fix the cause or wait
  for the source; the next scheduled release rebuilds from the verified
  baseline. Never edit values to force a release.
- **Persisted but not deployed:** run the dashboard-publication workflow
  (publishes the verified `public-data` snapshot after browser tests), or
  re-run the release workflow. Confirm with the public monitor.
- **Corrupt candidate directory:** delete it; it was never promoted.
  `verify` above identifies truncation, missing files and hash mismatches.
- **Promote a verified local candidate over a local package:**

  ```sh
  python -m liquiditywatch.release_package promote candidate production \
    --replace-existing
  ```

  The candidate is verified before promotion; the replaced package is kept
  as `production.backup-<UTC timestamp>` and restored automatically if
  promotion fails. Nothing is deleted by the tool.
- **Bad data already persisted:** revert the `public-data` branch to the
  previous verified commit (each release is one commit; the manifest's
  `previous_release.snapshot_sha256` identifies the baseline), then run
  dashboard publication and the public monitor. Record the incident and
  the revision-log diff in `PROJECT_PROGRESS.md`.
