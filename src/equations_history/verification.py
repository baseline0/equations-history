"""Verification status for equations.

## Specification Map

| Invariant | Authority | Enforcement |
|---|---|---|
| Six distinct verification statuses (source_cited, transcription_verified, symbolic_equivalent, formally_verified, historical_interpretation, visual_verified) | AGMAI-READY.md § Verification Vocabulary (v1.0, Sep 22 2026) | test_verification.py covers all six statuses: existence, count, uniqueness, membership, naming, docstring coverage, inequality, hierarchy, equality, and immutability |
| source_cited: Equation appears in cited work with bibliographic reference (authors, year, title, DOI/URL) | AGMAI-READY.md § Verification Vocabulary line 136: `| source_cited |` | test_verification.py: `test_source_cited_exists`, `test_status_name_attribute`, `test_status_can_be_used_in_dict` |
| transcription_verified: Equation faithfully transcribed from cited source; manual check confirms notation matches original | AGMAI-READY.md § Verification Vocabulary line 138: `| transcription_verified |` | test_verification.py: `test_transcription_verified_exists`, `test_status_can_be_used_in_set` |
| symbolic_equivalent: Modern form algebraically equivalent to original under stated conditions; transformation steps verified (hand or SymPy) | AGMAI-READY.md § Verification Vocabulary line 140: `| symbolic_equivalent |` | test_verification.py: `test_symbolic_equivalent_exists`, `test_status_equality` |
| formally_verified: Lean theorem proven under explicitly stated assumptions; validates mathematical equivalence in formal system, not empirical adequacy | AGMAI-READY.md § Verification Vocabulary line 142: `| formally_verified |` | test_verification.py: `test_formally_verified_exists`, `test_formally_verified_documented` |
| historical_interpretation: Human-curated claim about significance, adoption, or historical impact; comes with confidence level and explicit source(s) | AGMAI-READY.md § Verification Vocabulary line 144: `| historical_interpretation |` | test_verification.py: `test_historical_interpretation_exists`, `test_status_has_docstring` |
| visual_verified: Interactive visualization matches mathematical claim; provides different evidence kind: interactive demo (heatmap, phase portrait, slider) correctly represents mathematics | AGMAI-READY.md § Verification Vocabulary line 146: `| visual_verified |` | test_verification.py: `test_visual_verified_exists`, `test_status_value_attribute` |
| Direction: `VerificationStatus` is incoming/local; `CanonicalVerificationStatus` is outgoing/published (record-bundle sidecars and math-trace) | verification crosswalk decision, 2026-12-11 | `tests/unit/test_verification_crosswalk.py` directionality tests; `record_bundle.verification` quarantines unrecognized published names |
| Only `exact` relations may cross the boundary in either direction; related statuses are never coerced | verification crosswalk decision, 2026-12-11 | `require_canonical_status_for_local` / `require_local_status_for_canonical` raise `DisallowedVerificationCoercionError`; tests cover both directions |
| `visual_verified` is a local extension and `numerically_verified` is canonical-only; both are quarantined at the opposite boundary, never silently dropped | verification crosswalk decision, 2026-12-11 | `partition_local_statuses` / `partition_canonical_statuses`; `tests/unit/test_verification_crosswalk.py`, `tests/unit/test_record_bundle.py` unrecognized-status quarantine |
| Published sidecar status names and digests are unchanged by crosswalk adaptation | `contracts/formula_record_ext.schema.json`; `record_bundle.py` digest contract | `tests/unit/test_record_bundle.py` digest and bundle tests |

Canonical vocabulary decision (2026-12-11): the published record-bundle/math-trace names are canonical for
cross-repository artifacts. The equations-history names above remain the local vocabulary, with
`visual_verified` retained as a local extension. Any future renaming of published sidecar fields or digest
migration is a separate schema decision and is deliberately not bundled into this crosswalk slice.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum


class VerificationStatus(StrEnum):
    """Verification categories for equation records.

    Each status independently documents a different kind of verification claim.
    An equation may have multiple statuses; they are not mutually exclusive.

    Reference: AGMAI-READY.md § Verification Vocabulary (contract v1.0, Sep 22 2026)
    """

    SOURCE_CITED = "source_cited"
    """Equation appears in cited work with full bibliographic reference (authors, year, title, DOI/URL).

    Example: "Michaelis-Menten equation (1913), equation (2) in original paper"
    """

    TRANSCRIPTION_VERIFIED = "transcription_verified"
    """Equation faithfully transcribed from cited source; manual check confirms notation matches original.

    This verifies fidelity to the source, not whether the source is correct.
    Example: "Manual check: modern form matches original notation exactly; Briggs-Haldane (1925)"
    """

    SYMBOLIC_EQUIVALENT = "symbolic_equivalent"
    """Modern form is algebraically equivalent to original under stated conditions.

    Transformation steps have been verified (may be by hand or by SymPy).
    Example: "Proven: F=ma ⟺ d(mv)/dt = F under constant m"
    """

    FORMALLY_VERIFIED = "formally_verified"
    """Lean theorem proven under explicitly stated assumptions.

    The Lean proof validates mathematical equivalence in a formal system, not empirical adequacy.
    Example: "Lean: MechanicalOscillator.energyEquals(RLCCircuit.energy) under parameter mapping"
    """

    HISTORICAL_INTERPRETATION = "historical_interpretation"
    """Human-curated claim about significance, adoption, or historical impact.

    These are interpretations, not formal claims. Each comes with a confidence level
    and explicit source(s).
    Example: "This formulation became the standard post-1970 based on textbook adoption survey"
    """

    VISUAL_VERIFIED = "visual_verified"
    """Interactive visualization matches mathematical claim.

    Visual verification provides a different kind of evidence: that an interactive
    demo (heatmap, phase portrait, slider) correctly represents the mathematics.
    Example: "Latent space plot confirms VAE KL divergence decay behavior"
    """


class CanonicalVerificationStatus(StrEnum):
    """Published verification vocabulary shared by record-bundle sidecars and math-trace.

    These are the outgoing names. Do not rename them in this module without a separate
    schema/digest migration decision.
    """

    SOURCE_VERIFIED = "source_verified"
    TRANSCRIPTION_VERIFIED = "transcription_verified"
    SYMBOLIC_VERIFIED = "symbolic_verified"
    NUMERICALLY_VERIFIED = "numerically_verified"
    FORMALLY_VERIFIED = "formally_verified"
    HISTORICAL_INTERPRETATION = "historical_interpretation"


class VerificationRelation(StrEnum):
    """How a local status relates to the canonical published vocabulary."""

    EXACT = "exact"
    RELATED_NON_EQUIVALENT = "related_non_equivalent"
    LOCAL_EXTENSION = "local_extension"
    UNMAPPED = "unmapped"


class DisallowedVerificationCoercionError(ValueError):
    """Raised when a status would have to be coerced across a non-exact boundary."""


@dataclass(frozen=True, slots=True)
class VerificationCrosswalkEntry:
    """One directed vocabulary relationship.

    ``local_status`` is the incoming equations-history side; ``canonical_status`` is the
    outgoing published side. ``None`` is meaningful only for the one-sided relations.
    """

    local_status: VerificationStatus | None
    canonical_status: CanonicalVerificationStatus | None
    relation: VerificationRelation
    notes: str

    def __post_init__(self) -> None:
        if not self.notes.strip():
            raise ValueError("crosswalk entry requires explanatory notes")
        if self.relation is VerificationRelation.EXACT:
            if self.local_status is None or self.canonical_status is None:
                raise ValueError("exact relation requires both local and canonical statuses")
            if self.local_status.value != self.canonical_status.value:
                raise ValueError(
                    "exact relation requires matching names, got "
                    f"{self.local_status.value!r} != {self.canonical_status.value!r}"
                )
        elif self.relation is VerificationRelation.RELATED_NON_EQUIVALENT:
            if self.local_status is None or self.canonical_status is None:
                raise ValueError("related_non_equivalent relation requires both statuses")
            if self.local_status.value == self.canonical_status.value:
                raise ValueError("related_non_equivalent relation requires different names")
        elif self.relation is VerificationRelation.LOCAL_EXTENSION:
            if self.local_status is None or self.canonical_status is not None:
                raise ValueError("local_extension requires a local status and no canonical status")
        elif self.relation is VerificationRelation.UNMAPPED:
            if self.local_status is not None or self.canonical_status is None:
                raise ValueError("unmapped relation requires no local status and a canonical status")


VERIFICATION_CROSSWALK: tuple[VerificationCrosswalkEntry, ...] = (
    VerificationCrosswalkEntry(
        VerificationStatus.TRANSCRIPTION_VERIFIED,
        CanonicalVerificationStatus.TRANSCRIPTION_VERIFIED,
        VerificationRelation.EXACT,
        "Identical transcription-verification semantics on both sides.",
    ),
    VerificationCrosswalkEntry(
        VerificationStatus.FORMALLY_VERIFIED,
        CanonicalVerificationStatus.FORMALLY_VERIFIED,
        VerificationRelation.EXACT,
        "Identical formal-verification semantics on both sides.",
    ),
    VerificationCrosswalkEntry(
        VerificationStatus.HISTORICAL_INTERPRETATION,
        CanonicalVerificationStatus.HISTORICAL_INTERPRETATION,
        VerificationRelation.EXACT,
        "Identical historical-interpretation semantics on both sides.",
    ),
    VerificationCrosswalkEntry(
        VerificationStatus.SOURCE_CITED,
        CanonicalVerificationStatus.SOURCE_VERIFIED,
        VerificationRelation.RELATED_NON_EQUIVALENT,
        "source_cited records citation presence only; source_verified requires inspected-source evidence.",
    ),
    VerificationCrosswalkEntry(
        VerificationStatus.SYMBOLIC_EQUIVALENT,
        CanonicalVerificationStatus.SYMBOLIC_VERIFIED,
        VerificationRelation.RELATED_NON_EQUIVALENT,
        "symbolic_equivalent denotes algebraic equivalence of the modern form; "
        "symbolic_verified covers broader symbolic-identity evidence.",
    ),
    VerificationCrosswalkEntry(
        VerificationStatus.VISUAL_VERIFIED,
        None,
        VerificationRelation.LOCAL_EXTENSION,
        "Local equations-history extension with no published bundle/math-trace counterpart.",
    ),
    VerificationCrosswalkEntry(
        None,
        CanonicalVerificationStatus.NUMERICALLY_VERIFIED,
        VerificationRelation.UNMAPPED,
        "Present in published bundle/math-trace vocabulary, with no equations-history counterpart.",
    ),
)

_BY_LOCAL_STATUS: dict[VerificationStatus, VerificationCrosswalkEntry] = {
    entry.local_status: entry for entry in VERIFICATION_CROSSWALK if entry.local_status is not None
}
_BY_CANONICAL_STATUS: dict[CanonicalVerificationStatus, VerificationCrosswalkEntry] = {
    entry.canonical_status: entry for entry in VERIFICATION_CROSSWALK if entry.canonical_status is not None
}


def crosswalk_entry_for_local(status: VerificationStatus) -> VerificationCrosswalkEntry:
    """The crosswalk entry for an incoming/local status."""
    try:
        return _BY_LOCAL_STATUS[status]
    except KeyError as error:
        raise KeyError(f"no crosswalk entry for local status {status.value!r}") from error


def crosswalk_entry_for_canonical(
    status: CanonicalVerificationStatus,
) -> VerificationCrosswalkEntry:
    """The crosswalk entry for an outgoing/canonical status."""
    try:
        return _BY_CANONICAL_STATUS[status]
    except KeyError as error:
        raise KeyError(f"no crosswalk entry for canonical status {status.value!r}") from error


def canonical_status_for_local(status: VerificationStatus) -> CanonicalVerificationStatus | None:
    """The published status for a local status, only when the relation is exact."""
    entry = crosswalk_entry_for_local(status)
    return entry.canonical_status if entry.relation is VerificationRelation.EXACT else None


def local_status_for_canonical(status: CanonicalVerificationStatus) -> VerificationStatus | None:
    """The local status for a published status, only when the relation is exact."""
    entry = crosswalk_entry_for_canonical(status)
    return entry.local_status if entry.relation is VerificationRelation.EXACT else None


def require_canonical_status_for_local(status: VerificationStatus) -> CanonicalVerificationStatus:
    """Promote a local status to the published vocabulary or fail loudly."""
    canonical = canonical_status_for_local(status)
    if canonical is None:
        entry = crosswalk_entry_for_local(status)
        raise DisallowedVerificationCoercionError(
            f"cannot export local status {status.value!r} as canonical (relation={entry.relation.value}): {entry.notes}"
        )
    return canonical


def require_local_status_for_canonical(status: CanonicalVerificationStatus) -> VerificationStatus:
    """Import a published status into the local vocabulary or fail loudly."""
    local = local_status_for_canonical(status)
    if local is None:
        entry = crosswalk_entry_for_canonical(status)
        raise DisallowedVerificationCoercionError(
            f"cannot import canonical status {status.value!r} as local (relation={entry.relation.value}): {entry.notes}"
        )
    return local


@dataclass(frozen=True, slots=True)
class LocalStatusPartition:
    """Result of adapting incoming local statuses for a published boundary."""

    exported: tuple[CanonicalVerificationStatus, ...]
    quarantined: tuple[tuple[VerificationStatus, VerificationCrosswalkEntry], ...]


@dataclass(frozen=True, slots=True)
class CanonicalStatusPartition:
    """Result of adapting incoming canonical statuses for the local boundary."""

    imported: tuple[VerificationStatus, ...]
    quarantined: tuple[tuple[CanonicalVerificationStatus, VerificationCrosswalkEntry], ...]


def partition_local_statuses(statuses: Iterable[VerificationStatus]) -> LocalStatusPartition:
    """Split local statuses into exactly exportable statuses and quarantined entries.

    Input order is preserved and duplicates collapsed. Nothing is coerced and nothing is
    silently dropped: every non-exportable status remains visible with its rationale.
    """
    exported: list[CanonicalVerificationStatus] = []
    quarantined: list[tuple[VerificationStatus, VerificationCrosswalkEntry]] = []
    seen: set[VerificationStatus] = set()
    for status in statuses:
        if status in seen:
            continue
        seen.add(status)
        entry = crosswalk_entry_for_local(status)
        canonical = canonical_status_for_local(status)
        if canonical is None:
            quarantined.append((status, entry))
        else:
            exported.append(canonical)
    return LocalStatusPartition(tuple(exported), tuple(quarantined))


def partition_canonical_statuses(
    statuses: Iterable[CanonicalVerificationStatus],
) -> CanonicalStatusPartition:
    """Split canonical statuses into exactly importable statuses and quarantined entries."""
    imported: list[VerificationStatus] = []
    quarantined: list[tuple[CanonicalVerificationStatus, VerificationCrosswalkEntry]] = []
    seen: set[CanonicalVerificationStatus] = set()
    for status in statuses:
        if status in seen:
            continue
        seen.add(status)
        entry = crosswalk_entry_for_canonical(status)
        local = local_status_for_canonical(status)
        if local is None:
            quarantined.append((status, entry))
        else:
            imported.append(local)
    return CanonicalStatusPartition(tuple(imported), tuple(quarantined))
