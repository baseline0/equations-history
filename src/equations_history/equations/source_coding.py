"""Source coding equations: Kraft's inequality, Huffman code length, arithmetic coding,
the rate-distortion function and the Blahut-Arimoto algorithm.

The first three are lossless compression: which codeword lengths can exist, the
optimal code for a distribution, and encoding a whole message as a number. The
last two are lossy compression: how much information a source must keep to stay
within a distortion level, and the algorithm that computes that trade-off.

Each equation has a SymPy definition in this module (collected in
``SYMPY_DEFINITIONS``), a narrative section and citations.
"""

from typing import Any, cast

import sympy as sp

from equations_history.core import Equation
from equations_history.registry import equation, equations_for

# ---------------------------------------------------------------------------
# Citations
# ---------------------------------------------------------------------------

COVER_THOMAS = "Cover, T. M., & Thomas, J. A. (2006). Elements of Information Theory (2nd ed.). Wiley."
SHANNON_1948 = (
    "Shannon, C. E. (1948). A mathematical theory of communication. "
    "Bell System Technical Journal, 27(3), 379-423; 27(4), 623-656."
)
KRAFT_1949 = (
    "Kraft, L. G. (1949). A Device for Quantizing, Grouping, and Coding Amplitude Modulated Pulses "
    "(M.S. thesis). Massachusetts Institute of Technology. hdl:1721.1/12390."
)
HUFFMAN_1952 = (
    "Huffman, D. A. (1952). A method for the construction of minimum-redundancy codes. "
    "Proceedings of the IRE, 40(9), 1098-1101. doi:10.1109/JRPROC.1952.273898."
)
RISSANEN_LANGDON_1979 = (
    "Rissanen, J., & Langdon, G. G. (1979). Arithmetic coding. "
    "IBM Journal of Research and Development, 23(2), 149-162. doi:10.1147/rd.232.0149."
)
SHANNON_1959 = (
    "Shannon, C. E. (1959). Coding theorems for a discrete source with a fidelity criterion. "
    "IRE National Convention Record, 7(4), 142-163."
)
BLAHUT_1972 = (
    "Blahut, R. E. (1972). Computation of channel capacity and rate-distortion functions. "
    "IEEE Transactions on Information Theory, 18(4), 460-473. doi:10.1109/TIT.1972.1054855."
)
ARIMOTO_1972 = (
    "Arimoto, S. (1972). An algorithm for computing the capacity of arbitrary discrete memoryless channels. "
    "IEEE Transactions on Information Theory, 18(1), 14-20."
)

# ---------------------------------------------------------------------------
# Symbols
# ---------------------------------------------------------------------------

# Kraft inequality and expected code length.
code_base = sp.Symbol("D", positive=True, integer=True)  # Code alphabet size
codeword_index = sp.Symbol("i", positive=True, integer=True)  # Codeword index
codeword_count = sp.Symbol("n", positive=True, integer=True)  # Number of codewords
codeword_length = sp.IndexedBase(r"\ell")  # Length of codeword i
source_probability = sp.IndexedBase("p")  # Probability of source symbol i

# Arithmetic coding.
symbol_index = sp.Symbol("k", positive=True, integer=True)  # Position in the message
message_length = sp.Symbol("N", positive=True, integer=True)  # Symbols in the message

# Rate-distortion.
source_p = sp.Symbol("p", positive=True, real=True)  # Bernoulli source parameter
distortion_level = sp.Symbol("D", nonnegative=True, real=True)  # Allowed Hamming distortion

# Blahut-Arimoto.
reproduction_index = sp.Symbol("j", positive=True, integer=True)  # Reproduction letter index
reproduction_count = sp.Symbol("m", positive=True, integer=True)  # Reproduction alphabet size
slope = sp.Symbol("s", positive=True, real=True)  # Slope of R(D) (Lagrange multiplier)
reproduction_marginal = sp.IndexedBase("q")  # Marginal q(x-hat)
distortion_entry = sp.IndexedBase("d")  # Distortion d(x, x-hat_j)

# ---------------------------------------------------------------------------
# SymPy definitions, one per equation
# ---------------------------------------------------------------------------


def _indexed(base: Any, index: sp.Expr) -> sp.Expr:
    """Index a SymPy base; the type stubs do not model ``IndexedBase.__getitem__``."""
    return cast(sp.Expr, base[index])


# 1. Kraft: the exponential "budget" spent by a D-ary prefix code.
KRAFT_SUM = sp.Sum(code_base ** (-_indexed(codeword_length, codeword_index)), (codeword_index, 1, codeword_count))

# 2. Expected code length of a prefix code.
EXPECTED_CODE_LENGTH = sp.Sum(
    _indexed(source_probability, codeword_index) * _indexed(codeword_length, codeword_index),
    (codeword_index, 1, codeword_count),
)

# 3. Arithmetic coding: the interval left after encoding N symbols, and its bit cost.
ARITH_INTERVAL_WIDTH = sp.Product(_indexed(source_probability, symbol_index), (symbol_index, 1, message_length))
ARITH_CODE_LENGTH = sp.ceiling(-sp.log(ARITH_INTERVAL_WIDTH, 2))

# 4. Rate-distortion for a binary source with Hamming distortion.


def _binary_entropy(q: sp.Expr) -> sp.Expr:
    """Entropy of a Bernoulli(q) variable in bits, with the endpoints defined by continuity."""
    return sp.Piecewise(
        (sp.Integer(0), q <= 0),
        (sp.Integer(0), q >= 1),
        (-q * sp.log(q, 2) - (1 - q) * sp.log(1 - q, 2), True),
    )


BINARY_RATE_DISTORTION = sp.Max(sp.Integer(0), _binary_entropy(source_p) - _binary_entropy(distortion_level))

# 5. Blahut-Arimoto: the tilted conditional and its normalizer.
BA_WEIGHT = _indexed(reproduction_marginal, reproduction_index) * sp.exp(
    -slope * _indexed(distortion_entry, reproduction_index)
)
BA_NORMALIZER = sp.Sum(BA_WEIGHT, (reproduction_index, 1, reproduction_count))
BA_UPDATE = BA_WEIGHT / BA_NORMALIZER

SYMPY_DEFINITIONS: dict[str, sp.Basic] = {
    "kraft_inequality": KRAFT_SUM,
    "huffman_code_length": EXPECTED_CODE_LENGTH,
    "arithmetic_coding": ARITH_INTERVAL_WIDTH,
    "rate_distortion": BINARY_RATE_DISTORTION,
    "blahut_arimoto": BA_UPDATE,
}


class SourceCodingEquations:
    """Lossless and lossy source coding: prefix codes, entropy bounds, rate-distortion."""

    @staticmethod
    @equation("source_coding")
    def kraft_inequality() -> Equation:
        """Kraft inequality: codeword lengths of a prefix code fit an exponential budget.

        SymPy: ``KRAFT_SUM = Sum(D**(-ell[i]), (i, 1, n))``; a prefix code exists
        exactly when it is at most one.

        Source: source_coding.py
        """
        return Equation(
            id="source_coding.kraft_inequality",
            year=1949,
            name="Kraft Inequality",
            latex=r"\sum_{i=1}^{n} D^{-\ell_i} \le 1",
            description=(
                "Necessary and sufficient condition for a set of codeword lengths to be realizable by "
                "a prefix code over a D-ary alphabet. Equality means the code is complete: no free "
                "codeword can be added. Violating the inequality means the lengths cannot be prefix-free."
            ),
            history=(
                "Kraft (1949) established the condition in his MIT master's thesis on quantizing and "
                "coding amplitude-modulated pulses. It converts a combinatorial question (can these "
                "lengths form a prefix tree?) into a single arithmetic inequality, which is why it is "
                "the starting point for optimal code design: minimizing expected length subject to it "
                "is exactly what Huffman's algorithm solves. Cover & Thomas (2006) treat it as the "
                "foundation of the source coding theorem."
            ),
            citations=[KRAFT_1949, COVER_THOMAS],
            concepts=["Kraft inequality", "prefix code", "complete code", "source coding", "codeword length"],
        )

    @staticmethod
    @equation("source_coding")
    def huffman_code_length() -> Equation:
        """Huffman code: expected length L = sum p_i ell_i, bounded by entropy.

        SymPy: ``EXPECTED_CODE_LENGTH = Sum(p[i] * ell[i], (i, 1, n))``.

        Source: source_coding.py
        """
        return Equation(
            id="source_coding.huffman_code_length",
            year=1952,
            name="Huffman Code Length",
            latex=r"L = \sum_{i=1}^{n} p_i \ell_i, \qquad H(X) \le L < H(X) + 1",
            description=(
                "Average number of code symbols per source symbol. Huffman's code is optimal among "
                "prefix codes, and its length sits between the entropy H(X) and H(X) + 1: the lower "
                "bound is the source coding theorem, the upper bound is what a code tree costs in "
                "fractional bits. The gap H(X) + 1 - L is the redundancy."
            ),
            history=(
                "Huffman (1952) gave a constructive optimum: repeatedly merge the two least probable "
                "messages into a composite whose probability is their sum, and read the codeword off "
                "the merge tree. The paper defines a minimum-redundancy code as one minimizing average "
                "message length and proves the merge procedure attains it. Shannon (1948) had already "
                "bounded the best possible average length by the source entropy, so Huffman's "
                "contribution closed the gap between the bound and an algorithm that nearly meets it."
            ),
            citations=[HUFFMAN_1952, SHANNON_1948, COVER_THOMAS],
            concepts=["Huffman coding", "optimal prefix code", "expected length", "redundancy", "source coding"],
        )

    @staticmethod
    @equation("source_coding")
    def arithmetic_coding() -> Equation:
        """Arithmetic coding: nested intervals whose width is the message probability.

        SymPy: ``ARITH_INTERVAL_WIDTH = Product(p[k], (k, 1, N))`` and
        ``ARITH_CODE_LENGTH = ceiling(-log2(ARITH_INTERVAL_WIDTH))``.

        Source: source_coding.py
        """
        return Equation(
            id="source_coding.arithmetic_coding",
            year=1979,
            name="Arithmetic Coding",
            latex=(
                r"w_{k+1} = w_k \, p(x_{k+1}), \quad "
                r"\mathrm{low}_{k+1} = \mathrm{low}_k + w_k \sum_{a < x_{k+1}} p(a), \quad "
                r"\text{bits} = \left\lceil -\log_2 w_N \right\rceil"
            ),
            description=(
                "Encode a whole message as one number inside a nested interval. Each symbol narrows the "
                "interval by its probability and places it according to the cumulative distribution, so "
                "the final width is the message probability and about -log2 of it bits identify the "
                "message. Unlike Huffman coding, no symbol wastes a whole bit: the length tracks the "
                "self-information of the message, not of each symbol."
            ),
            history=(
                "Shannon (1948) already described the direct ancestor: order the messages by probability, "
                "expand the cumulative probability as a binary number, and use the first m_s bits. "
                "Rissanen & Langdon (1979) generalized the idea into a flexible variable-rate technique "
                "that needs no alphabet extension and includes the known noiseless codes as special cases. "
                "The priority of the original idea before 1979 is UNVERIFIED_GAP: the 1979 paper says only "
                "that it was 'earlier introduced' and this repo has not checked its sources."
            ),
            citations=[RISSANEN_LANGDON_1979, SHANNON_1948, COVER_THOMAS],
            concepts=[
                "arithmetic coding",
                "interval subdivision",
                "entropy coding",
                "source coding",
                "self-information",
            ],
        )

    @staticmethod
    @equation("source_coding")
    def rate_distortion() -> Equation:
        """Rate-distortion function: minimum information at a distortion level.

        SymPy: ``BINARY_RATE_DISTORTION = Max(0, H_b(p) - H_b(D))`` for a binary
        source with Hamming distortion, where ``H_b`` is the binary entropy.

        Source: source_coding.py
        """
        return Equation(
            id="source_coding.rate_distortion",
            year=1959,
            name="Rate-Distortion Function",
            latex=(r"R(D) = \min_{p(\hat{x} \mid x):\ \mathbb{E}[d(X,\hat{X})] \le D} I(X;\hat{X})"),
            description=(
                "The smallest amount of information a reproduction must share with the source to keep "
                "expected distortion at most D. It is the lossy analogue of the entropy: R(0) is the "
                "lossless rate and R(D) decreases to zero as D reaches the distortion of a constant "
                "reproduction. For a Bernoulli(p) source with Hamming distortion, "
                "R(D) = H_b(p) - H_b(D) on 0 <= D <= min(p, 1-p)."
            ),
            history=(
                "Shannon (1959) introduced R(D) and proved the matching coding theorems: rates above R(D) "
                "can achieve distortion D in the limit of long blocks, and no code can do better. This "
                "extended his 1948 noiseless source coding theorem to a fidelity criterion, where the "
                "receiver accepts a lossy reproduction. The function is a convex program over test "
                "channels, which is what later motivated Blahut's and Arimoto's iterative algorithms. "
                "The binary Hamming closed form is a standard worked example in Cover & Thomas (2006); "
                "the unit test also verifies it against the underlying minimization."
            ),
            citations=[SHANNON_1959, COVER_THOMAS],
            concepts=["rate-distortion", "lossy compression", "mutual information", "fidelity criterion", "distortion"],
        )

    @staticmethod
    @equation("source_coding")
    def blahut_arimoto() -> Equation:
        """Blahut-Arimoto: alternating optimization of the rate-distortion Lagrangian.

        SymPy: ``BA_UPDATE = q[j] * exp(-s*d[j]) / Sum(q[j'] * exp(-s*d[j']), (j', 1, m))``.

        Source: source_coding.py
        """
        return Equation(
            id="source_coding.blahut_arimoto",
            year=1972,
            name="Blahut-Arimoto Algorithm",
            latex=(
                r"q_{t+1}(\hat{x} \mid x) = \frac{q_t(\hat{x}) \, e^{-s \, d(x,\hat{x})}}"
                r"{\sum_{\hat{x}'} q_t(\hat{x}') \, e^{-s \, d(x,\hat{x}')}}, \quad "
                r"q_t(\hat{x}) = \sum_x p(x) \, q_t(\hat{x} \mid x)"
            ),
            description=(
                "Alternately maximize a variational lower bound on mutual information over the "
                "reproduction marginal and minimize over the conditional. The update is the tilted "
                "distribution q(x-hat) exp(-s d(x, x-hat)), renormalized; the slope s traces the R(D) "
                "curve, and the resulting distortion is the expected d under q. Each step increases the "
                "objective, so the iterates converge to a point on the rate-distortion curve."
            ),
            history=(
                "Blahut (1972) wrote mutual information as a double maximum for capacity and a double "
                "minimum for rate-distortion, turning both into simple fixed-point iterations. Arimoto "
                "(1972) had applied the same variational trick to channel capacity in the same journal "
                "earlier that year; Blahut's paper credits the editor for pointing out Arimoto's prior "
                "paper. The algorithm made R(D) computable for real alphabets instead of only for "
                "examples with closed forms, and it is still the reference method for small channels."
            ),
            citations=[BLAHUT_1972, ARIMOTO_1972, COVER_THOMAS],
            concepts=[
                "Blahut-Arimoto",
                "rate-distortion",
                "alternating optimization",
                "mutual information",
                "fixed point",
            ],
        )


# Convenience exports
def get_all_equations() -> dict[str, Equation]:
    """Return all source coding equations."""
    return equations_for("source_coding")
