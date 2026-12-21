# LiquidityWatch UZ

Independent monetary policy and banking liquidity observatory for Uzbekistan.

**Public dashboard:** https://sobirbe.github.io/LiquidityWatchUZ/

The trilingual (Uzbek Latin, English, Russian) dashboard combines historical data exploration, policy-rate transmission, banking liquidity, interbank market structure, reports and a reproducible data catalogue. Figures come from publicly available Central Bank of Uzbekistan releases. This is an independent research project, not an official CBU publication.

## Data and reproducibility

- Python / SQLite ingestion, source-specific validation and original files retained during the collection run. Raw downloads and private runner databases are not published.
- The `public-data` branch stores the last verified normalized snapshot and `release.json` audit manifest. The live site's `index.html` is independently hash-checked against its own deployment manifest; the live snapshot must match the persisted snapshot.
- Historical coverage varies by indicator. The catalogue shows actual ranges and CSV downloads; missing or disputed values are never filled with zero. Concentration is sourced from quarterly reviews, not reconstructed bilateral transactions. Monthly data link to the source bulletin collection rather than exact per-observation editions.
- Statistical reports and transmission comparisons are descriptive drafts, not causal estimates or official policy recommendations. See the methodology centre for limitations and sources.

## Operations

| Workflow | Schedule (Tashkent time) | Purpose |
|---|---|---|
| LiquidityWatch release | Weekdays at 18:45 | Retrieve four daily sources, check 50 sampled values, validate candidate, persist and deploy. |
| Public dashboard health check | Weekdays at 21:45 | Check live file hashes, persisted-snapshot identity, source audit and freshness thresholds. |
| Dashboard publication | Dashboard code changes / manual run | Browser-test Uzbek, English and Russian using the verified snapshot before deployment. |

GitHub scheduled workflows may start later than the stated time. Trigger workflows manually from the Actions tab if needed. A failed data collection or validation does not overwrite the last successful snapshot. Failure after persistence can leave the live site behind the verified branch; the health check detects this. Delivery verification is independent of CBU publication: it cannot establish whether new data were published.

Health thresholds: snapshot verification older than five calendar days or any required daily series endpoint older than ten calendar days requires attention. These are operational thresholds, not CBU publication deadlines. Monthly and quarterly cutoffs are explicitly displayed; longer-period collection is not yet fully automated. Historical workbook and quarterly review updates still require review. A stale-data warning on the dashboard preserves the last known values.

If a check fails, review the relevant Actions log; distinguish retrieval failure, stale data, discrepancies and a deployment mismatch. Do not modify values to force a release. If only deployment failed, use the dashboard publication workflow to publish the last verified persisted snapshot, after the tests pass.

Before institutional publication, confirm attribution and applicable redistribution terms for the official source data, and arrange editorial review of research conclusions. No institutional endorsement is implied.

## Development

```sh
pip install -r requirements.txt
python -m unittest discover -s tests -v
```

See `PROJECT_PROGRESS.md` for implementation and verification status.
