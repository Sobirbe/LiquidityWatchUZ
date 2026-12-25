# Mobile, performance and accessibility (B21)

Measured locally in Chromium with a genuine-scale synthetic fixture
(740 daily points, 114 monthly, quarterly reviews/factors/regimes),
same harness before (pre-B20) and after (B20+B21). Load timing includes
a fixed 300 ms harness wait, so compare medians, not absolutes.

| Metric | Before | After B20+B21 |
|---|---:|---:|
| Template bytes / gzip | 245,854 / 77,902 | 268,054 / 85,354 |
| Rendered HTML bytes / gzip | 487,071 / 121,536 | 509,271 / 128,717 |
| Snapshot JSON bytes / gzip | 231,295 / 42,316 | unchanged |
| Load median (5 runs) | 386.5 ms | 368.7 ms |
| DOM nodes: home | 287 | 288 (skip link) |
| DOM nodes: methodology | 306 | 368 (download centre) |
| Targets <36px on home | 17 | 7 checkboxes inside 40px labels; buttons/selects/links 0 |
| Overflow 320/390/768 × 4 languages | 0 | 0 |

Template growth is the B20 download centre; B21 itself is small CSS/JS.
Nav is one line at 768px and a horizontally scrollable tablist at
320/390px (scroll widths 508–640px by language), keyboard-operable.

## Optimisations

- Panels render lazily by tab and are cleared when hidden (existing);
  the download bundle is generated only on click.
- Canvas charts downsample path points into pixel buckets preserving
  segment first/min/max/last and null breaks; hover/keyboard geometry
  keeps every date, so exploration is unchanged.
- `Date.parse` cached per draw; loop min/max instead of spread.
- Resize re-render only when width changes (mobile URL-bar height
  changes no longer re-render); passive listener.
- `content-visibility:auto` on panels/home sections.
- Cache headers are not controllable on GitHub Pages; freshness is
  carried by release id/hash chain in `release.json` and the public
  monitor, not by HTTP caching policy.

## Accessibility

- Skip link (localised), `main` landmark target, one H1, H2 sections.
- Nav/subnav: roving tabindex, ArrowLeft/Right/Home/End, focus
  restored after activation re-render.
- Visible focus for links, inputs, selects, tabindex elements, summary.
- Touch targets: buttons/selects/date/search inputs ≥40px, links
  ≥36px, chart chips ≥40px with 24px checkboxes.
- `th scope="col"` applied to generated tables; waterfall detail
  `aria-live="polite"`; canvas charts labelled, keyboard crosshair
  (arrows/Escape) with table alternatives.
- Contrast (computed): muted text 5.71:1 on page background, links
  6.23:1, axis grey 4.57:1 — all ≥ WCAG AA 4.5:1 for normal text.
- `prefers-reduced-motion` disables animation/transition/smooth scroll.
- Language attribute and nav/language aria-labels update per language.
