# Forecast operations (B28)

Automated refresh runs through the existing weekday release
route — **no workflow files are edited**. A separate forecast
schedule would need a workflow change by the repository owner;
that limitation is recorded, not worked around.

Each release:

1. refits benchmarks at the new origin;
2. reruns the full B25 rolling-origin backtest and selection
   rule — a complex model replaces a benchmark only by passing
   that pre-stated rule, never by default;
3. rebuilds the B26 publication with its suppression rules;
4. archives the new vintage append-only (content hash,
   superseded status for older vintages, bounded to 365 with
   truncation recorded);
5. scores matured vintages against the actual step-th published
   observation after their origin.

Degradation rules, stated in advance: over the last 20 matured
vintages of a cell (minimum 10 for a verdict), realised 80%
coverage below 50% or realised MAE above twice the B25 backtest
MAE marks the cell `degraded_suppress_recommended` until the
backtest revalidates it.

Failure recovery: a build or validation failure never replaces
the verified last-known-good release (atomic package, B07). A
stale origin or degraded cell is labelled suppressed in the
operations record and the publication; it is never silently
republished as current, and an empty forecast never overwrites
a verified one.

Genuine state at introduction (origin 2026-12-24): one vintage
`fc-36520a8f8c80178b`, six published cells, zero matured cells,
zero degraded. Degradation was verified by simulation with
fabricated past vintages (UZONIA cells shifted +5 pp: realised
coverage 0%, MAE ≈4.99 pp vs backtest 0.20/0.28 pp, both
flagged degraded).
