# Methodology and reconciliation

UZONIA introduced 2022; methodology changed effective 2025-08-01 from deposit-based to overnight REPO-based benchmark.
Source: https://cbu.uz/uz/press_center/news/2671403/
Do not splice earlier interbank rates into UZONIA.

Official Q3 2026 review: https://cbu.uz/uz/monetary-policy/publications/press-releases/5221929/
Quarterly reconciliation targets (rounded): turnover 160 trillion UZS, average systemic surplus 87.3 trillion UZS, average UZONIA 13.6 percent.
Correspondent balances are not systemic surplus. Stock averages and flow sums must remain separate.

Daily definitions verified 2026-12-25 (B08): see docs/DAILY_DEFINITIONS.md.
Turnover buckets are flows; correspondent/deviation/absorption/provision are
outstanding stocks in bn UZS (unit unlabelled on CBU pages, verified against
quarterly reviews). Blank cells are missing, never zero; the exports contain
no numeric zeros. Blank provision blocks the structural identity for that day.

Structural liquidity (B09): L(t) = C(t) - R(t) + A(t) - P(t), per CBU Money
Market and Liquidity Review 2026 Q2, p.4. R is derived as C - (C - R) from
the same-date published deviation. Computed only where every input is a
validated same-date outstanding stock; blank provision makes the day
unavailable, never zero. The published daily series is sparse (352 of 740
attempted days numeric at 2026-12-25) and is not a continuous surplus
series. See docs/STRUCTURAL_LIQUIDITY_METHOD.md.
