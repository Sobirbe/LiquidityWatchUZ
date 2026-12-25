# Downloads and codebooks (B20)

The download centre lives in **Data & methodology → Indicator catalogue**
and generates every file client-side from the embedded verified snapshot.
The release package stays exactly four files (`index.html`,
`snapshot.json`, `release.json`, `.nojekyll`) because the publish
workflows copy a fixed list; no extra static files are deployed.

## Inventory

| File | Contents |
|---|---|
| `liquiditywatch-data.zip` | Full bundle below |
| `liquiditywatch-data.xlsx` | README, codebook, daily, monthly, quarterly, interval, sources, revisions, quality sheets |
| `observations_daily.csv` | Tidy daily rows |
| `observations_monthly.csv` | Tidy monthly rows (incl. pinned remittances) |
| `observations_quarterly.csv` | Tidy quarterly rows (reviews, concentration, factors, decomposition, regimes) |
| `observations_interval.csv` | Policy-rate effective intervals (+ disputed spans, blank) |
| `codebook.csv` | One row per registry indicator: uz/en/ru names, frequency, unit, measure type, definition, publisher, source, adapter, expected lag, latest observation/retrieval, coverage, revision policy, validation/freshness status, dependencies, structural-break ids |
| `sources.csv` | Deduplicated sources referenced by `source_id` (URL, SHA-256 and page where recorded) |
| `revisions.csv` | Bounded value-level revision examples vs the previous release |
| `quality.csv` | Freshness, coverage and validation per indicator |
| `manifest.json` | Release id, generation time, previous release, counts, revision summary, per-file bytes/SHA-256/rows, citation |
| `methodology.txt` | Definitions and rules that matter |
| `citation.txt` | How to cite the release |

## Rules

- Observation rows are tidy: `indicator_id, period, period_end, value,
  quality_flag, source_id`. Unit, definition and source URL appear once
  in the codebook/sources tables, not repeated on every row.
- Missing values are blank with an explicit quality flag
  (`missing_or_withheld`, `disputed`, `quarantined_conflict`, structural
  unavailability reasons), never zero. Absent dates are not imputed.
- Derived spread and implied reserve-averaging target are materialised
  on matched dates only; structural liquidity keeps its sparse
  certified/unavailable pattern.
- Expected publication lags are operational thresholds, not CBU
  deadlines. Regime labels are descriptive, not official assessments.

## Reproducibility

`liquiditywatch/downloads.py` is the reference implementation and CLI:

```bash
python -m liquiditywatch.downloads --snapshot snapshot.json --out dist-data
```

Sorted rows, fixed zip timestamps and zip-normalised Excel output make
regeneration from the same snapshot byte-identical; `validate_bundle`
recomputes counts, values, hashes and missing semantics and rejects
tampering. The release audit stores a downloads summary (inventory,
indicator/observation/missing counts) that release validation and the
public monitor check. The dashboard generator mirrors the same schema;
its manifest hashes are computed with WebCrypto at download time.
