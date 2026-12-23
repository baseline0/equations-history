"""Tests for attention variant equations.

Two layers: metadata tests (every equation carries name, LaTeX, narrative,
citations and a source line) and mathematical tests that evaluate the SymPy
definitions (rotation identities, slope schedules, head sharing, online softmax).
"""

import math
from collections.abc import Callable

import pytest
import sympy as sp
from source_check import assert_source_is_equation_call

from equations_history.core import Equation
from equations_history.equations.attention import (
    ALIBI_BIAS,
    ALIBI_SLOPE,
    GQA_HEADS_PER_KV,
    GQA_KV_CACHE,
    MQA_KV_CACHE,
    MQA_KV_HEADS,
    ONLINE_ACC,
    ONLINE_MAX,
    ONLINE_SUM,
    QUERY_PROJECTION,
    RELATIVE_POSITION_BIAS,
    ROPE_FREQUENCY,
    ROPE_ROTATION,
    SYMPY_DEFINITIONS,
    AttentionEquations,
    T,
    d_k,
    d_model,
    get_all_equations,
    head,
    key_pos,
    max_distance,
    n_heads,
    n_kv_heads,
    pair_index,
    query_pos,
    running_acc,
    running_max,
    running_sum,
    score,
    value,
)

# ---------------------------------------------------------------------------
# Metadata
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("factory", "expected_name", "expected_citation"),
    [
        (AttentionEquations.qkv_projections, "Query-Key-Value", "Vaswani"),
        (AttentionEquations.relative_position_bias, "Relative Position Bias", "Raffel"),
        (AttentionEquations.alibi_bias, "ALiBi", "Press"),
        (AttentionEquations.rotary_position_embedding, "Rotary", "Su"),
        (AttentionEquations.multi_query_attention, "Multi-Query", "Shazeer"),
        (AttentionEquations.grouped_query_attention, "Grouped-Query", "Ainslie"),
        (AttentionEquations.online_softmax, "Online Softmax", "Dao"),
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


def test_get_all_equations_returns_seven_topics() -> None:
    """All seven attention variant equations are registered under stable keys."""
    assert set(get_all_equations()) == {
        "qkv_projections",
        "relative_position_bias",
        "alibi_bias",
        "rotary_position_embedding",
        "multi_query_attention",
        "grouped_query_attention",
        "online_softmax",
    }


def test_every_equation_has_a_sympy_definition() -> None:
    """The SymPy definition table covers exactly the registered equations."""
    assert set(SYMPY_DEFINITIONS) == set(get_all_equations())


# ---------------------------------------------------------------------------
# QKV projections
# ---------------------------------------------------------------------------


def test_qkv_projection_shapes() -> None:
    """X (T x d_model) times W (d_model x d_k) gives T tokens of width d_k."""
    assert sp.shape(QUERY_PROJECTION) == (T, d_k)


# ---------------------------------------------------------------------------
# RoPE
# ---------------------------------------------------------------------------


def test_rope_rotation_is_orthogonal() -> None:
    """The 2D rotation preserves norms: R^T R = I."""
    assert sp.simplify(ROPE_ROTATION.T * ROPE_ROTATION) == sp.eye(2)


def test_rope_composition_adds_angles() -> None:
    """Rotating by m then n is rotating by m + n."""
    product = ROPE_ROTATION * ROPE_ROTATION.subs(query_pos, key_pos)
    combined = ROPE_ROTATION.subs(query_pos, query_pos + key_pos)
    assert sp.simplify(product - combined) == sp.zeros(2)


def test_rope_dot_product_depends_on_relative_position() -> None:
    """(R_m q)^T (R_n k) = q^T R_{n-m} k, which is why RoPE is relative."""
    q1, q2, k1, k2 = sp.symbols("q_1 q_2 k_1 k_2", real=True)
    q, k = sp.Matrix([q1, q2]), sp.Matrix([k1, k2])
    lhs = ((ROPE_ROTATION * q).T * (ROPE_ROTATION.subs(query_pos, key_pos) * k))[0]
    rhs = (q.T * ROPE_ROTATION.subs(query_pos, key_pos - query_pos) * k)[0]
    assert sp.simplify(lhs - rhs) == 0


def test_rope_frequencies_are_geometric() -> None:
    """theta_i = 10000^(-2i/d): the first frequency is 1 and the ratio is constant."""
    assert ROPE_FREQUENCY.subs(pair_index, 0) == 1
    ratio = sp.simplify(ROPE_FREQUENCY.subs(pair_index, pair_index + 1) / ROPE_FREQUENCY)
    assert sp.simplify(ratio - 10000 ** (-2 / d_model)) == 0


# ---------------------------------------------------------------------------
# ALiBi and relative position bias
# ---------------------------------------------------------------------------


def test_alibi_slopes_are_geometric() -> None:
    """For H heads s_h = 2^(-8h/H): with 8 heads they are 1/2, 1/4, ..., 1/256."""
    slopes = [ALIBI_SLOPE.subs({head: index, n_heads: 8}) for index in range(1, 9)]
    assert slopes == [sp.Rational(1, 2) ** index for index in range(1, 9)]
    ratios = {sp.simplify(slopes[index + 1] / slopes[index]) for index in range(len(slopes) - 1)}
    assert ratios == {sp.Rational(1, 2)}


def test_alibi_bias_penalizes_distance() -> None:
    """The bias is -s_h (m - n): equal distances give equal penalties, and the slope scales it."""
    substitutions = {head: 1, n_heads: 8}
    assert ALIBI_BIAS.subs({**substitutions, query_pos: 5, key_pos: 3}) == -1
    assert ALIBI_BIAS.subs({**substitutions, query_pos: 6, key_pos: 4}) == -1
    assert ALIBI_BIAS.subs({**substitutions, query_pos: 3, key_pos: 5}) == 1


def test_relative_position_bias_clips_distance() -> None:
    """Distances beyond k share the boundary bucket; nearer ones keep their distance."""
    w = sp.Function("w")
    assert RELATIVE_POSITION_BIAS.subs({query_pos: 10, key_pos: 2, max_distance: 4}) == w(4)
    assert RELATIVE_POSITION_BIAS.subs({query_pos: 2, key_pos: 10, max_distance: 4}) == w(-4)
    assert RELATIVE_POSITION_BIAS.subs({query_pos: 5, key_pos: 2, max_distance: 4}) == w(3)


# ---------------------------------------------------------------------------
# Multi-query and grouped-query attention
# ---------------------------------------------------------------------------


def test_mqa_has_one_kv_head() -> None:
    """MQA keeps a single key/value head, so the cache is two vectors per token."""
    assert MQA_KV_HEADS == 1
    assert 2 * d_k == MQA_KV_CACHE


def test_gqa_heads_per_kv_head() -> None:
    """With 32 query heads and 8 KV heads, four query heads share each KV head."""
    assert GQA_HEADS_PER_KV.subs({n_heads: 32, n_kv_heads: 8}) == 4
    assert GQA_HEADS_PER_KV.subs({n_heads: 32, n_kv_heads: 1}) == 32  # MQA
    assert GQA_HEADS_PER_KV.subs({n_heads: 32, n_kv_heads: 32}) == 1  # MHA
    assert GQA_KV_CACHE.subs(n_kv_heads, 8) == 16 * d_k


# ---------------------------------------------------------------------------
# Online softmax
# ---------------------------------------------------------------------------


def _online_softmax(scores: list[float], values: list[float]) -> float:
    """Run the online-softmax recurrence over scores, then normalize the accumulator."""
    state: tuple[sp.Expr, sp.Expr, sp.Expr] = (-sp.oo, sp.Integer(0), sp.Integer(0))
    for x, v in zip(scores, values, strict=True):
        m_old, l_old, a_old = state
        m_new = ONLINE_MAX.subs({running_max: m_old, score: x})
        l_new = ONLINE_SUM.subs({running_max: m_old, running_sum: l_old, score: x})
        a_new = ONLINE_ACC.subs({running_max: m_old, running_acc: a_old, score: x, value: v})
        state = (m_new, l_new, a_new)
    _, normalizer, accumulator = state
    return float(accumulator / normalizer)


def test_online_softmax_matches_exact_softmax() -> None:
    """The single-pass recurrence gives the same weighted average as the exact softmax."""
    scores = [0.5, -1.2, 2.0, 0.3]
    values = [1.0, -2.0, 0.5, 3.0]
    weights = [math.exp(item) for item in scores]
    exact = sum(w * v for w, v in zip(weights, values, strict=True)) / sum(weights)
    assert _online_softmax(scores, values) == pytest.approx(exact)


def test_online_softmax_is_stable_for_large_scores() -> None:
    """Shifting all scores by a large constant does not change the result (no overflow)."""
    scores = [1000.0, 1001.0, 999.0]
    values = [0.2, 0.5, -0.1]
    shifted = [item - 1000.0 for item in scores]
    assert _online_softmax(scores, values) == pytest.approx(_online_softmax(shifted, values))
