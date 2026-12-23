"""Tests for source coding equations.

Two layers: metadata tests (every equation carries name, LaTeX, narrative,
citations and a source line) and mathematical tests that evaluate the SymPy
definitions (Kraft feasibility, Huffman optimality, arithmetic intervals,
rate-distortion bounds, Blahut-Arimoto convergence).
"""

import heapq
import itertools
import math
from collections.abc import Callable, Sequence
from typing import Any, cast

import pytest
import sympy as sp
from source_check import assert_source_is_equation_call

from equations_history.core import Equation
from equations_history.equations.source_coding import (
    ARITH_CODE_LENGTH,
    ARITH_INTERVAL_WIDTH,
    BA_NORMALIZER,
    BA_UPDATE,
    BINARY_RATE_DISTORTION,
    EXPECTED_CODE_LENGTH,
    KRAFT_SUM,
    SYMPY_DEFINITIONS,
    SourceCodingEquations,
    code_base,
    codeword_count,
    codeword_length,
    distortion_entry,
    distortion_level,
    get_all_equations,
    message_length,
    reproduction_count,
    reproduction_index,
    reproduction_marginal,
    slope,
    source_p,
    source_probability,
)

# ---------------------------------------------------------------------------
# Metadata
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("factory", "expected_name", "expected_citation"),
    [
        (SourceCodingEquations.kraft_inequality, "Kraft", "Kraft"),
        (SourceCodingEquations.huffman_code_length, "Huffman", "Huffman"),
        (SourceCodingEquations.arithmetic_coding, "Arithmetic", "Rissanen"),
        (SourceCodingEquations.rate_distortion, "Rate-Distortion", "Shannon"),
        (SourceCodingEquations.blahut_arimoto, "Blahut-Arimoto", "Blahut"),
    ],
)
def test_equation_metadata(factory: Callable[[], Equation], expected_name: str, expected_citation: str) -> None:
    """Every equation has a name, LaTeX, narrative, citation, concepts and a source line."""
    eq = factory()
    assert expected_name in eq.name
    assert eq.latex
    assert eq.description
    assert eq.history
    assert eq.concepts
    assert eq.year is not None
    assert any(expected_citation in citation for citation in eq.citations)
    assert_source_is_equation_call(eq)


def test_get_all_equations_returns_five_topics() -> None:
    """All five Phase 5b equations are registered under stable keys."""
    assert set(get_all_equations()) == {
        "kraft_inequality",
        "huffman_code_length",
        "arithmetic_coding",
        "rate_distortion",
        "blahut_arimoto",
    }


def test_every_equation_has_a_sympy_definition() -> None:
    """The SymPy definition table covers exactly the registered equations."""
    assert set(SYMPY_DEFINITIONS) == set(get_all_equations())


# ---------------------------------------------------------------------------
# Kraft inequality
# ---------------------------------------------------------------------------


def indexed(base: Any, index: int) -> Any:
    """Index a SymPy base; SymPy's ``__getitem__`` is untyped, so the result is Any."""
    return base[index]


def kraft_value(lengths: list[int], base: int) -> sp.Expr:
    """Evaluate sum D^(-ell_i) for a concrete length vector."""
    expanded = KRAFT_SUM.subs({code_base: base, codeword_count: len(lengths)}).doit()
    return cast(
        sp.Expr, expanded.subs({indexed(codeword_length, index + 1): length for index, length in enumerate(lengths)})
    )


def canonical_code(lengths: list[int]) -> list[str]:
    """Shortest binary words for sorted lengths: the canonical prefix code."""
    words: list[str] = []
    code = 0
    previous = 0
    for length in sorted(lengths):
        code <<= length - previous
        words.append(format(code, f"0{length}b"))
        code += 1
        previous = length
    return words


def test_kraft_valid_lengths_fit_the_budget() -> None:
    """A binary length vector [1, 2, 3] spends 7/8, and a complete code spends exactly 1."""
    assert kraft_value([1, 2, 3], 2) == sp.Rational(7, 8)
    assert kraft_value([2, 2, 2, 2], 2) == 1
    assert kraft_value([1, 1], 3) == sp.Rational(2, 3)


def test_kraft_violating_lengths_exceed_the_budget() -> None:
    """Three one-bit binary words cannot be prefix-free: the sum is 3/2."""
    assert kraft_value([1, 1, 1], 2) == sp.Rational(3, 2)


def test_kraft_is_sufficient_for_a_prefix_code() -> None:
    """Whenever the sum is at most one, the canonical code is prefix-free."""
    lengths = [2, 2, 3, 3, 4]
    assert kraft_value(lengths, 2) <= 1
    code = canonical_code(lengths)
    assert all(not other.startswith(word) for word in code for other in code if other != word)


# ---------------------------------------------------------------------------
# Huffman code length
# ---------------------------------------------------------------------------


def huffman_lengths(probabilities: list[float]) -> list[int]:
    """Codeword lengths from Huffman's merge procedure."""
    heap: list[tuple[float, int, list[int]]] = [
        (probability, index, [index]) for index, probability in enumerate(probabilities)
    ]
    heapq.heapify(heap)
    lengths = [0] * len(probabilities)
    tie = len(probabilities)
    while len(heap) > 1:
        weight_a, _, symbols_a = heapq.heappop(heap)
        weight_b, _, symbols_b = heapq.heappop(heap)
        for index in symbols_a + symbols_b:
            lengths[index] += 1
        heapq.heappush(heap, (weight_a + weight_b, tie, symbols_a + symbols_b))
        tie += 1
    return lengths


def expected_length(probabilities: list[float], lengths: Sequence[int]) -> float:
    """sum p_i ell_i."""
    return sum(p * length for p, length in zip(probabilities, lengths, strict=True))


def entropy(probabilities: list[float]) -> float:
    """Shannon entropy in bits."""
    return -sum(p * math.log2(p) for p in probabilities if p > 0)


@pytest.mark.parametrize(
    "probabilities",
    [
        [0.2, 0.2, 0.2, 0.2, 0.2],
        [0.5, 0.25, 0.125, 0.125],
        [0.4, 0.3, 0.2, 0.1],
    ],
)
def test_huffman_length_is_within_one_bit_of_entropy(probabilities: list[float]) -> None:
    """The source coding theorem sandwich: H(X) <= L < H(X) + 1."""
    lengths = huffman_lengths(probabilities)
    average = expected_length(probabilities, lengths)
    source_entropy = entropy(probabilities)
    assert source_entropy <= average + 1e-12
    assert average < source_entropy + 1

    expanded = EXPECTED_CODE_LENGTH.subs({codeword_count: len(probabilities)}).doit()
    substituted = expanded.subs({indexed(source_probability, index + 1): p for index, p in enumerate(probabilities)})
    substituted = substituted.subs(
        {indexed(codeword_length, index + 1): length for index, length in enumerate(lengths)}
    )
    assert float(cast(Any, substituted)) == pytest.approx(average)


def test_huffman_is_optimal_among_prefix_codes() -> None:
    """No length vector satisfying Kraft beats Huffman's expected length."""
    probabilities = [0.4, 0.3, 0.2, 0.1]
    huffman = expected_length(probabilities, huffman_lengths(probabilities))
    candidates = (
        lengths
        for lengths in itertools.product(range(1, 4), repeat=len(probabilities))
        if sum(2.0**-length for length in lengths) <= 1
    )
    best = min(expected_length(probabilities, lengths) for lengths in candidates)
    assert huffman == pytest.approx(best)


# ---------------------------------------------------------------------------
# Arithmetic coding
# ---------------------------------------------------------------------------

MESSAGE = {1: sp.Rational(1, 2), 2: sp.Rational(1, 4), 3: sp.Rational(1, 4)}


def test_arithmetic_interval_width_is_the_message_probability() -> None:
    """The final interval width is the product of the symbol probabilities."""
    width = (
        ARITH_INTERVAL_WIDTH.subs({message_length: len(MESSAGE)})
        .doit()
        .subs({indexed(source_probability, k): v for k, v in MESSAGE.items()})
    )
    assert width == sp.Rational(1, 32)


def test_arithmetic_code_length_is_ceiling_of_self_information() -> None:
    """The bit cost is the ceiling of -log2 of the message probability."""
    bits = (
        ARITH_CODE_LENGTH.subs({message_length: len(MESSAGE)})
        .doit()
        .subs({indexed(source_probability, k): v for k, v in MESSAGE.items()})
    )
    ideal = -math.log2(math.prod(float(v) for v in MESSAGE.values()))
    assert float(cast(Any, bits)) == math.ceil(ideal) == 5


# ---------------------------------------------------------------------------
# Rate-distortion
# ---------------------------------------------------------------------------


def binary_entropy(q: float) -> float:
    """Bernoulli(q) entropy in bits, with endpoints by continuity."""
    if q <= 0 or q >= 1:
        return 0.0
    return -q * math.log2(q) - (1 - q) * math.log2(1 - q)


def rate_distortion(distortion: float, probability: float = 0.25) -> float:
    """Evaluate the SymPy binary rate-distortion definition."""
    return float(BINARY_RATE_DISTORTION.subs({source_p: probability, distortion_level: distortion}))


def mutual_information_and_distortion(p: float, q0_given_0: float, q0_given_1: float) -> tuple[float, float]:
    """I(X; X-hat) in bits and Hamming distortion for a binary source and channel."""
    source = {0: 1 - p, 1: p}
    channel = {(0, 0): q0_given_0, (0, 1): 1 - q0_given_0, (1, 0): q0_given_1, (1, 1): 1 - q0_given_1}
    reproduction = {x_hat: sum(source[x] * channel[(x, x_hat)] for x in (0, 1)) for x_hat in (0, 1)}
    information = 0.0
    distortion = 0.0
    for x in (0, 1):
        for x_hat in (0, 1):
            joint = source[x] * channel[(x, x_hat)]
            distortion += joint * (x != x_hat)
            if joint > 0:
                information += joint * math.log2(channel[(x, x_hat)] / reproduction[x_hat])
    return information, distortion


def test_rate_distortion_endpoints() -> None:
    """R(0) is the source entropy and R(D) is zero once D reaches min(p, 1-p)."""
    assert rate_distortion(0.0) == pytest.approx(binary_entropy(0.25))
    assert rate_distortion(0.25) == pytest.approx(0.0)
    assert rate_distortion(0.5) == pytest.approx(0.0)


def test_rate_distortion_is_decreasing() -> None:
    """R(D) decreases over the useful range of distortion levels."""
    values = [rate_distortion(k / 20) for k in range(0, 6)]
    assert all(later < earlier for earlier, later in itertools.pairwise(values))


def test_no_channel_beats_rate_distortion() -> None:
    """Converse check on a grid of binary test channels: I(X;X-hat) >= R(D)."""
    p = 0.25
    for step_a, step_b in itertools.product(range(21), repeat=2):
        information, distortion = mutual_information_and_distortion(p, step_a / 20, step_b / 20)
        bound = max(0.0, binary_entropy(p) - binary_entropy(distortion))
        assert information >= bound - 1e-9


def test_a_channel_achieves_rate_distortion() -> None:
    """The best grid channel at D <= 0.1 gets within a grid step of R(0.1)."""
    p = 0.25
    limit = 0.1
    best = min(
        mutual_information_and_distortion(p, step_a / 200, step_b / 200)[0]
        for step_a, step_b in itertools.product(range(201), repeat=2)
        if mutual_information_and_distortion(p, step_a / 200, step_b / 200)[1] <= limit
    )
    assert best == pytest.approx(binary_entropy(p) - binary_entropy(limit), abs=1e-2)


# ---------------------------------------------------------------------------
# Blahut-Arimoto
# ---------------------------------------------------------------------------


def test_blahut_arimoto_update_is_the_tilted_distribution() -> None:
    """With q = (1/2, 1/2), d = (0, 1) and s = 1, the update is 1/(1 + e^-1)."""
    value = (
        BA_UPDATE.subs(reproduction_index, 1)
        .subs({reproduction_count: 2})
        .doit()
        .subs(
            {
                slope: 1,
                indexed(reproduction_marginal, 1): sp.Rational(1, 2),
                indexed(reproduction_marginal, 2): sp.Rational(1, 2),
                indexed(distortion_entry, 1): 0,
                indexed(distortion_entry, 2): 1,
            }
        )
    )
    assert sp.simplify(value - 1 / (1 + sp.exp(-1))) == 0


def test_blahut_arimoto_normalizer_sums_the_weights() -> None:
    """The normalizer is q_1 e^(-s d_1) + q_2 e^(-s d_2), so the update sums to one."""
    normalizer = (
        BA_NORMALIZER.subs({reproduction_count: 2})
        .doit()
        .subs(
            {
                slope: 1,
                indexed(reproduction_marginal, 1): sp.Rational(1, 2),
                indexed(reproduction_marginal, 2): sp.Rational(1, 2),
                indexed(distortion_entry, 1): 0,
                indexed(distortion_entry, 2): 1,
            }
        )
    )
    assert sp.simplify(normalizer - (1 + sp.exp(-1)) / 2) == 0


def test_blahut_arimoto_converges_to_the_rate_distortion_curve() -> None:
    """Iterating the update at slope s lands on R(D) = H_b(p) - H_b(D) at the achieved D."""
    p = 0.25
    slope_value = 5.0
    conditional = [[0.5, 0.5], [0.5, 0.5]]  # conditional[x_hat][x]
    for _ in range(2000):
        marginal = [sum((1 - p if x == 0 else p) * conditional[x_hat][x] for x in (0, 1)) for x_hat in (0, 1)]
        for x in (0, 1):
            weights = [marginal[x_hat] * math.exp(-slope_value * (x != x_hat)) for x_hat in (0, 1)]
            total = sum(weights)
            for x_hat in (0, 1):
                conditional[x_hat][x] = weights[x_hat] / total
    marginal = [sum((1 - p if x == 0 else p) * conditional[x_hat][x] for x in (0, 1)) for x_hat in (0, 1)]
    distortion = sum(
        (1 - p if x == 0 else p) * conditional[x_hat][x] * (x != x_hat) for x in (0, 1) for x_hat in (0, 1)
    )
    rate = sum(
        (1 - p if x == 0 else p) * conditional[x_hat][x] * math.log2(conditional[x_hat][x] / marginal[x_hat])
        for x in (0, 1)
        for x_hat in (0, 1)
        if conditional[x_hat][x] > 0
    )
    assert 0 < distortion < min(p, 1 - p)
    assert rate == pytest.approx(binary_entropy(p) - binary_entropy(distortion))
