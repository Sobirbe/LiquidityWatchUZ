"""Idempotent historical reconciliation with preserved revisions (B03).

Precedence, documented and applied uniformly to bulletin history:

1. A cell seen for the first time is accepted.
2. An identical value from a newer official edition confirms the current
   value and advances its provenance; it is not a revision.
3. A workbook value within half a unit of the older printed (PDF) precision
   is rounding-compatible: both values are preserved, the printed value
   stays current, and no conflict is raised.
4. A materially different value from a newer official edition is an official
   revision: it becomes current and the superseded value is preserved.
5. A materially different value claiming the same reporting edition (same
   reporting end, different content) is quarantined; current data is kept.
6. A materially different value from an older edition is preserved as
   superseded and never overwrites newer current data.
7. Periods missing from a new edition are preserved, never deleted.

Every incoming cell is recorded once per source content hash with period,
indicator, original and revised values, publication/reporting dates,
retrieval timestamp, source URL and hash, revision reason and validation
status.  Re-importing identical content is a no-op.  Callers wrap imports in
a transaction; validation of all cells happens before any write, so a failed
import leaves the verified dataset untouched.
"""
from collections import Counter
from datetime import date
from decimal import Decimal, InvalidOperation

STATUSES = (
    "accepted_new",
    "unchanged_confirmed",
    "rounding_compatible",
    "revised_accepted",
    "quarantined_conflict",
    "superseded_older_edition",
)


def _validate_cells(cells):
    validated = []
    seen = set()
    for period, indicator, value in cells:
        parsed = date.fromisoformat(str(period))
        if parsed.day != 1:
            raise ValueError(f"Historical period must start on day one: {period}")
        indicator = str(indicator).strip()
        if not indicator:
            raise ValueError("Historical indicator must not be empty")
        try:
            number = Decimal(str(value))
        except InvalidOperation as exc:
            raise ValueError(f"Invalid historical value for {period} {indicator}: {value!r}") from exc
        if not number.is_finite():
            raise ValueError(f"Non-finite historical value for {period} {indicator}")
        key = (parsed.isoformat(), indicator)
        if key in seen:
            raise ValueError(f"Duplicate historical cell in one import: {key}")
        seen.add(key)
        validated.append((parsed.isoformat(), indicator, number))
    if not validated:
        raise ValueError("Historical import contains no cells")
    return validated


def _rounding_compatible(prior_value, incoming_value, prior_source, incoming_source):
    """Half-unit-at-printed-precision check, PDF -> workbook only."""
    if "workbook" not in incoming_source or "workbook" in prior_source:
        return False
    half_unit = Decimal(1).scaleb(prior_value.as_tuple().exponent) / 2
    return abs(incoming_value - prior_value) <= half_unit + Decimal("0.000000001")


def reconcile_import(db, *, source_id, raw_id, source_url, source_sha256,
                     retrieved_at, reporting_end, cells,
                     publication_date=None):
    """Reconcile one validated edition into the historical current view.

    Must be called inside a transaction owned by the caller.  Returns an
    audit dict with per-status counts, quarantined conflicts and the number
    of existing cells preserved because the new edition does not cover them.
    """
    reporting_end = date.fromisoformat(str(reporting_end)).isoformat()
    if publication_date is not None:
        publication_date = date.fromisoformat(str(publication_date)).isoformat()
    validated = _validate_cells(cells)

    existing = {
        (period, indicator): {
            "value": Decimal(value), "source_id": src, "raw_id": raw,
            "reporting_end": rep_end, "version_id": version_id,
        }
        for period, indicator, value, src, raw, rep_end, version_id in db.execute(
            "SELECT period, indicator, value, source_id, raw_id, reporting_end, version_id "
            "FROM historical_current")
    }
    already_recorded = {
        (period, indicator)
        for period, indicator in db.execute(
            "SELECT period, indicator FROM observation_revision "
            "WHERE source_id=? AND source_sha256=?", (source_id, source_sha256))
    }

    counts = Counter()
    conflicts = []
    for period, indicator, value in validated:
        if (period, indicator) in already_recorded:
            counts["already_recorded"] += 1
            continue
        prior = existing.get((period, indicator))
        if prior is None:
            status, reason, make_current = "accepted_new", None, True
            original = None
        elif prior["value"] == value:
            status, reason = "unchanged_confirmed", None
            make_current = reporting_end >= prior["reporting_end"]
            original = prior["value"]
        elif _rounding_compatible(prior["value"], value, prior["source_id"], source_id):
            status = "rounding_compatible"
            reason = "Within half a unit of older printed precision"
            make_current = False
            original = prior["value"]
        elif reporting_end > prior["reporting_end"]:
            status = "revised_accepted"
            reason = "Newer official edition supersedes older value"
            make_current = True
            original = prior["value"]
        elif reporting_end == prior["reporting_end"]:
            status = "quarantined_conflict"
            reason = "Same reporting edition, different content; current value retained"
            make_current = False
            original = prior["value"]
            conflicts.append({"period": period, "indicator": indicator,
                              "current": str(prior["value"]), "incoming": str(value),
                              "source_id": source_id})
        else:
            status = "superseded_older_edition"
            reason = "Older edition does not overwrite newer current value"
            make_current = False
            original = prior["value"]

        cursor = db.execute(
            "INSERT INTO observation_revision(period, indicator, source_id, raw_id, "
            "original_value, revised_value, publication_date, reporting_end, "
            "retrieved_at, source_url, source_sha256, revision_reason, validation_status) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (period, indicator, source_id, raw_id,
             None if original is None else str(original), str(value),
             publication_date, reporting_end, retrieved_at, source_url,
             source_sha256, reason, status))
        counts[status] += 1
        if make_current:
            db.execute(
                "INSERT INTO historical_current(period, indicator, value, source_id, "
                "raw_id, reporting_end, version_id, validation_status, updated_at) "
                "VALUES (?,?,?,?,?,?,?,?,?) "
                "ON CONFLICT(period, indicator) DO UPDATE SET value=excluded.value, "
                "source_id=excluded.source_id, raw_id=excluded.raw_id, "
                "reporting_end=excluded.reporting_end, version_id=excluded.version_id, "
                "validation_status=excluded.validation_status, updated_at=excluded.updated_at",
                (period, indicator, str(value), source_id, raw_id, reporting_end,
                 cursor.lastrowid, status, retrieved_at))
            existing[(period, indicator)] = {
                "value": value, "source_id": source_id, "raw_id": raw_id,
                "reporting_end": reporting_end, "version_id": cursor.lastrowid,
            }

    incoming_keys = {(period, indicator) for period, indicator, _ in validated}
    missing_preserved = sum(1 for key in existing if key not in incoming_keys)
    return {
        "source_id": source_id,
        "reporting_end": reporting_end,
        "cells": len(validated),
        "counts": dict(counts),
        "conflicts": conflicts,
        "missing_preserved_cells": missing_preserved,
        "precedence": "newer official edition wins; same-edition conflicts quarantined; "
                      "rounding-compatible workbook values preserved without replacing print",
    }
