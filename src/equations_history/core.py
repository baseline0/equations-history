"""Shared Equation record used by every equations-history topic module.

Callers never pass ``source``. It is captured from the frame that constructed
the record, so it names the ``Equation(`` call site and needs no maintenance
when code moves.

## Specification Map

| AGMAI-READY.md Metadata Schema field | Equation field | Coverage |
|---|---|---|
| `topic: str` | not stored on the record | derivable from `id` prefix `<module>.<name>`; AGMAI-READY.md `topic` field not encoded — gap tracked below |
| `name: str` | `name: str` | `tests/unit/test_core_equation.py` plus per-topic `test_equation_metadata_completeness` |
| `latex: str` | `latex: str` | same as `name` |
| `description: str` | `description: str` | same as `name` |
| `source: Source` (authors, year, title, doi, url) | `citations: list[str]` | partial — structured `{authors,year,title,doi,url}` not encoded; gap |
| `historical_narrative: str` | `history: str` | partial — same intent, different name; gap tracked below |
| `assumptions: List[str]` | none | gap — no field; AGMAI-READY.md:241 `assumptions` not encoded |
| `equivalent_forms: List[str]` | none | gap — no field; AGMAI-READY.md:243 `equivalent_forms` not encoded |
| `transformations: List[str]` | none | gap — no field; AGMAI-READY.md:245 `transformations` not encoded |
| `verification: Dict[str, VerificationRecord]` | none | gap — verification stays in the sidecar/bundle, not on `Equation`; local↔canonical vocabulary is governed by the typed crosswalk in `verification.py` (exact-only promotion, related/local/unmapped quarantined) |
| `related_equations: List[str]` | none | gap — no field; AGMAI-READY.md:254 `related_equations` not encoded |
| `code_link: str` | `source_label: str` | partial — path:line of the `Equation(` call site rather than an explicit link; same intent, different form |

Extra fields on `Equation` not in AGMAI-READY.md Metadata Schema:
- `id: str` — package-unique `<module>.<name>` id, tested in `test_equation_ids_are_unique_across_the_package`
- `year: int | None` — year equation introduced; distinct from corpus timeline date
- `concepts: list[str]` — key concepts/related topics (AGMAI-READY.md `related_equations` neighbor)
- `source: tuple[str, int]` — computed call-site location, absent from `__init__`

Gaps (`source`, `historical_narrative`, `assumptions`, `equivalent_forms`, `transformations`, `verification`, `related_equations`, `code_link` vs `source_label`) are intentional `Equation` fields-as-delivered. Codifying the missing fields is deferred; see the fleet code-as-docs escalation path in fleet-base/docs/code-as-docs-contract.md before extending `Equation` — any change ripples through loaders, CLI, API responses, and catalog snapshots.

Each equation may have multiple independent verification statuses documented by `verification.py` `VerificationStatus`; statuses are not stored on `Equation` itself. Directionality: `VerificationStatus` names are incoming/local, while `CanonicalVerificationStatus` names are outgoing/published. Only exact crosswalk relations cross that boundary; `visual_verified` remains local, and `source_cited`/`symbolic_equivalent` are related to—but not interchangeable with—`source_verified`/`symbolic_verified`.
"""

import sys
from dataclasses import dataclass, field
from pathlib import Path
from types import FrameType

# Frames from this file (__post_init__) and from the dataclass-generated
# __init__ (compiled from "<string>") are skipped when locating the caller.
_INTERNAL_FILENAMES = frozenset({__file__, "<string>"})


@dataclass
class Equation:
    """One equation with its narrative metadata and code location.

    ``id`` is stable and unique across the package, in the form
    ``"<module>.<name>"`` (for example ``"autoencoders.deterministic_encoder"``).
    ``name`` is the display name. ``year`` is the year the equation was introduced. It is None when undocumented, and is
    distinct from the date of a paper in the corpus (which the corpus timeline reports).
    """

    id: str
    name: str
    latex: str
    description: str
    history: str
    citations: list[str]
    concepts: list[str]
    year: int | None = None
    source: tuple[str, int] = field(init=False)

    def __post_init__(self) -> None:
        """Record (filename, lineno) of the code that constructed this equation."""
        frame: FrameType | None = sys._getframe(1)
        while frame is not None and frame.f_code.co_filename in _INTERNAL_FILENAMES:
            frame = frame.f_back
        if frame is None:
            self.source = ("<unknown>", 0)
        else:
            self.source = (frame.f_code.co_filename, frame.f_lineno)

    @property
    def source_label(self) -> str:
        """Location for display, such as ``"autoencoders.py:42"``.

        A source is an absolute path when this package's code defines the equation. A catalog equation's source is a
        relative path into math-trace, such as ``"templates/biochemistry/src/model.py:32"``, and is shown in full, so
        it cannot be mistaken for a file in this repo.
        """
        filename, lineno = self.source
        if not Path(filename).is_absolute():
            return f"{filename}:{lineno}"
        return f"{Path(filename).name}:{lineno}"
