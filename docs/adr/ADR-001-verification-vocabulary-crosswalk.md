# ADR-001: Verification vocabulary crosswalk

Status: Accepted, 2026-12-11

## Context

`VerificationStatus` uses the local equations-history vocabulary
(`source_cited`, `symbolic_equivalent`, `visual_verified`, and three shared names).
Published record-bundle sidecars and math-trace use the canonical vocabulary
(`source_verified`, `symbolic_verified`, `numerically_verified`, and the same three
shared names).

Two near matches are not semantically equivalent:

- `source_cited` records citation presence; `source_verified` requires inspected-source evidence.
- `symbolic_equivalent` denotes algebraic equivalence; `symbolic_verified` covers broader symbolic-identity evidence.

## Decision

The published record-bundle/math-trace vocabulary is canonical for cross-repository artifacts.
`visual_verified` remains an equations-history local extension.

`src/equations_history/verification.py` owns a typed crosswalk. Only `exact` relations may
cross the local↔published boundary in either direction. Related-but-non-equivalent,
local-extension, and unmapped statuses are quarantined explicitly; adapters fail loudly when
a caller requires promotion instead of silently coercing names.

Published sidecar field names and digests do not change in this slice.

## Consequences

- Existing published records and digests remain valid.
- Consumers must handle `unrecognized_statuses` at the bundle boundary rather than assuming every incoming name is canonical.
- A future schema migration may rename or retire local names, but that is a separate decision with its own digest/compatibility analysis.

## Enforcement

- `tests/unit/test_verification_crosswalk.py`
- `tests/unit/test_record_bundle.py::test_bundle_verification_quarantines_noncanonical_status_names`
- Specification maps in `verification.py`, `core.py`, and `record_bundle.py`
