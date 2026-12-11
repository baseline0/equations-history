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
"""

from enum import Enum, auto


class VerificationStatus(Enum):
    """Verification categories for equation records.

    Each status independently documents a different kind of verification claim.
    An equation may have multiple statuses; they are not mutually exclusive.

    Reference: AGMAI-READY.md § Verification Vocabulary (contract v1.0, Sep 22 2026)
    """

    SOURCE_CITED = auto()
    """Equation appears in cited work with full bibliographic reference (authors, year, title, DOI/URL).

    Example: "Michaelis-Menten equation (1913), equation (2) in original paper"
    """

    TRANSCRIPTION_VERIFIED = auto()
    """Equation faithfully transcribed from cited source; manual check confirms notation matches original.

    This verifies fidelity to the source, not whether the source is correct.
    Example: "Manual check: modern form matches original notation exactly; Briggs-Haldane (1925)"
    """

    SYMBOLIC_EQUIVALENT = auto()
    """Modern form is algebraically equivalent to original under stated conditions.

    Transformation steps have been verified (may be by hand or by SymPy).
    Example: "Proven: F=ma ⟺ d(mv)/dt = F under constant m"
    """

    FORMALLY_VERIFIED = auto()
    """Lean theorem proven under explicitly stated assumptions.

    The Lean proof validates mathematical equivalence in a formal system, not empirical adequacy.
    Example: "Lean: MechanicalOscillator.energyEquals(RLCCircuit.energy) under parameter mapping"
    """

    HISTORICAL_INTERPRETATION = auto()
    """Human-curated claim about significance, adoption, or historical impact.

    These are interpretations, not formal claims. Each comes with a confidence level
    and explicit source(s).
    Example: "This formulation became the standard post-1970 based on textbook adoption survey"
    """

    VISUAL_VERIFIED = auto()
    """Interactive visualization matches mathematical claim.

    Visual verification provides a different kind of evidence: that an interactive
    demo (heatmap, phase portrait, slider) correctly represents the mathematics.
    Example: "Latent space plot confirms VAE KL divergence decay behavior"
    """
