"""Tests for the local-to-canonical verification vocabulary crosswalk."""

from __future__ import annotations

import pytest

from equations_history.record_bundle import STATUSES
from equations_history.verification import (
    CanonicalVerificationStatus,
    DisallowedVerificationCoercionError,
    VerificationCrosswalkEntry,
    VerificationRelation,
    VerificationStatus,
    canonical_status_for_local,
    crosswalk_entry_for_canonical,
    crosswalk_entry_for_local,
    local_status_for_canonical,
    partition_canonical_statuses,
    partition_local_statuses,
    require_canonical_status_for_local,
    require_local_status_for_canonical,
)

pytestmark = pytest.mark.unit

EXACT_PAIRS = (
    (
        VerificationStatus.TRANSCRIPTION_VERIFIED,
        CanonicalVerificationStatus.TRANSCRIPTION_VERIFIED,
    ),
    (
        VerificationStatus.FORMALLY_VERIFIED,
        CanonicalVerificationStatus.FORMALLY_VERIFIED,
    ),
    (
        VerificationStatus.HISTORICAL_INTERPRETATION,
        CanonicalVerificationStatus.HISTORICAL_INTERPRETATION,
    ),
)

RELATED_PAIRS = (
    (
        VerificationStatus.SOURCE_CITED,
        CanonicalVerificationStatus.SOURCE_VERIFIED,
    ),
    (
        VerificationStatus.SYMBOLIC_EQUIVALENT,
        CanonicalVerificationStatus.SYMBOLIC_VERIFIED,
    ),
)


def test_canonical_vocabulary_matches_published_sidecar_names() -> None:
    assert tuple(status.value for status in CanonicalVerificationStatus) == STATUSES


@pytest.mark.parametrize(("local", "canonical"), EXACT_PAIRS)
def test_exact_statuses_promote_in_both_directions(
    local: VerificationStatus,
    canonical: CanonicalVerificationStatus,
) -> None:
    assert crosswalk_entry_for_local(local).relation is VerificationRelation.EXACT
    assert crosswalk_entry_for_canonical(canonical).relation is VerificationRelation.EXACT
    assert canonical_status_for_local(local) is canonical
    assert local_status_for_canonical(canonical) is local
    assert require_canonical_status_for_local(local) is canonical
    assert require_local_status_for_canonical(canonical) is local


@pytest.mark.parametrize(("local", "canonical"), RELATED_PAIRS)
def test_related_statuses_are_never_coerced(
    local: VerificationStatus,
    canonical: CanonicalVerificationStatus,
) -> None:
    assert crosswalk_entry_for_local(local).relation is VerificationRelation.RELATED_NON_EQUIVALENT
    assert crosswalk_entry_for_local(local).canonical_status is canonical
    assert canonical_status_for_local(local) is None
    assert local_status_for_canonical(canonical) is None

    with pytest.raises(DisallowedVerificationCoercionError, match="cannot export"):
        require_canonical_status_for_local(local)
    with pytest.raises(DisallowedVerificationCoercionError, match="cannot import"):
        require_local_status_for_canonical(canonical)


def test_local_extension_and_unmapped_canonical_are_quarantined() -> None:
    visual = crosswalk_entry_for_local(VerificationStatus.VISUAL_VERIFIED)
    numeric = crosswalk_entry_for_canonical(CanonicalVerificationStatus.NUMERICALLY_VERIFIED)

    assert visual.relation is VerificationRelation.LOCAL_EXTENSION
    assert visual.canonical_status is None
    assert canonical_status_for_local(VerificationStatus.VISUAL_VERIFIED) is None
    with pytest.raises(DisallowedVerificationCoercionError, match="local_extension"):
        require_canonical_status_for_local(VerificationStatus.VISUAL_VERIFIED)

    assert numeric.relation is VerificationRelation.UNMAPPED
    assert numeric.local_status is None
    assert local_status_for_canonical(CanonicalVerificationStatus.NUMERICALLY_VERIFIED) is None
    with pytest.raises(DisallowedVerificationCoercionError, match="unmapped"):
        require_local_status_for_canonical(CanonicalVerificationStatus.NUMERICALLY_VERIFIED)


def test_partition_local_statuses_preserves_order_and_deduplicates() -> None:
    result = partition_local_statuses(
        [
            VerificationStatus.VISUAL_VERIFIED,
            VerificationStatus.TRANSCRIPTION_VERIFIED,
            VerificationStatus.SOURCE_CITED,
            VerificationStatus.TRANSCRIPTION_VERIFIED,
            VerificationStatus.SYMBOLIC_EQUIVALENT,
        ]
    )

    assert result.exported == (CanonicalVerificationStatus.TRANSCRIPTION_VERIFIED,)
    assert [status for status, _entry in result.quarantined] == [
        VerificationStatus.VISUAL_VERIFIED,
        VerificationStatus.SOURCE_CITED,
        VerificationStatus.SYMBOLIC_EQUIVALENT,
    ]
    assert [entry.relation for _status, entry in result.quarantined] == [
        VerificationRelation.LOCAL_EXTENSION,
        VerificationRelation.RELATED_NON_EQUIVALENT,
        VerificationRelation.RELATED_NON_EQUIVALENT,
    ]


def test_partition_canonical_statuses_preserves_order_and_deduplicates() -> None:
    result = partition_canonical_statuses(
        [
            CanonicalVerificationStatus.NUMERICALLY_VERIFIED,
            CanonicalVerificationStatus.FORMALLY_VERIFIED,
            CanonicalVerificationStatus.SOURCE_VERIFIED,
            CanonicalVerificationStatus.SYMBOLIC_VERIFIED,
            CanonicalVerificationStatus.FORMALLY_VERIFIED,
        ]
    )

    assert result.imported == (VerificationStatus.FORMALLY_VERIFIED,)
    assert [status for status, _entry in result.quarantined] == [
        CanonicalVerificationStatus.NUMERICALLY_VERIFIED,
        CanonicalVerificationStatus.SOURCE_VERIFIED,
        CanonicalVerificationStatus.SYMBOLIC_VERIFIED,
    ]


def test_every_status_is_covered_exactly_once() -> None:
    from equations_history.verification import VERIFICATION_CROSSWALK

    local_covered = [entry.local_status for entry in VERIFICATION_CROSSWALK if entry.local_status is not None]
    canonical_covered = [
        entry.canonical_status for entry in VERIFICATION_CROSSWALK if entry.canonical_status is not None
    ]

    assert set(local_covered) == set(VerificationStatus)
    assert len(local_covered) == len(set(local_covered))
    assert set(canonical_covered) == set(CanonicalVerificationStatus)
    assert len(canonical_covered) == len(set(canonical_covered))


@pytest.mark.parametrize(
    ("local", "canonical", "relation"),
    [
        (
            VerificationStatus.SOURCE_CITED,
            CanonicalVerificationStatus.SOURCE_VERIFIED,
            VerificationRelation.EXACT,
        ),
        (
            VerificationStatus.TRANSCRIPTION_VERIFIED,
            CanonicalVerificationStatus.TRANSCRIPTION_VERIFIED,
            VerificationRelation.RELATED_NON_EQUIVALENT,
        ),
        (
            VerificationStatus.VISUAL_VERIFIED,
            CanonicalVerificationStatus.FORMALLY_VERIFIED,
            VerificationRelation.LOCAL_EXTENSION,
        ),
        (VerificationStatus.FORMALLY_VERIFIED, None, VerificationRelation.UNMAPPED),
        (None, CanonicalVerificationStatus.FORMALLY_VERIFIED, VerificationRelation.EXACT),
    ],
)
def test_invalid_crosswalk_entries_are_rejected(
    local: VerificationStatus | None,
    canonical: CanonicalVerificationStatus | None,
    relation: VerificationRelation,
) -> None:
    with pytest.raises(ValueError):
        VerificationCrosswalkEntry(local, canonical, relation, "Invalid test entry.")
