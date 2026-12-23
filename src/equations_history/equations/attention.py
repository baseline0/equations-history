"""Attention variant equations: projections, position biases, RoPE, KV sharing and online softmax.

The original scaled dot-product and multi-head attention live in ``bert.py``.
This module covers what modern architectures add on top: how queries, keys and
values are projected, how position enters as an additive bias (relative
buckets, ALiBi) or as a rotation (RoPE), how key/value heads are shared (MQA,
GQA), and the online-softmax recurrence that makes exact attention
memory-efficient (FlashAttention).

Each equation has a SymPy definition in this module (collected in
``SYMPY_DEFINITIONS``), a narrative section and citations.
"""

import sympy as sp

from equations_history.core import Equation
from equations_history.registry import equation, equations_for

# ---------------------------------------------------------------------------
# Symbols
# ---------------------------------------------------------------------------

d_model = sp.Symbol("d_model", positive=True, integer=True)  # Model width
d_k = sp.Symbol("d_k", positive=True, integer=True)  # Per-head width
T = sp.Symbol("T", positive=True, integer=True)  # Sequence length
n_heads = sp.Symbol("H", positive=True, integer=True)  # Query heads
n_kv_heads = sp.Symbol("H_{kv}", positive=True, integer=True)  # Key/value heads
head = sp.Symbol("h", positive=True, integer=True)  # Head index
pair_index = sp.Symbol("i", nonnegative=True, integer=True)  # RoPE dimension pair
query_pos = sp.Symbol("m", integer=True)  # Query position
key_pos = sp.Symbol("n", integer=True)  # Key position
theta = sp.Symbol(r"\theta_i", positive=True, real=True)  # RoPE frequency
max_distance = sp.Symbol("k", positive=True, integer=True)  # Relative-bias clipping

# ---------------------------------------------------------------------------
# SymPy definitions, one per equation
# ---------------------------------------------------------------------------

# 1. QKV projections: X is T x d_model, each weight is d_model x d_k.
X = sp.MatrixSymbol("X", T, d_model)
W_Q = sp.MatrixSymbol("W_Q", d_model, d_k)
W_K = sp.MatrixSymbol("W_K", d_model, d_k)
W_V = sp.MatrixSymbol("W_V", d_model, d_k)
QUERY_PROJECTION = X * W_Q
KEY_PROJECTION = X * W_K
VALUE_PROJECTION = X * W_V

# 2. Relative position bias: a learned weight per clipped relative distance.
CLIPPED_DISTANCE = sp.Max(-max_distance, sp.Min(max_distance, query_pos - key_pos))
RELATIVE_POSITION_BIAS = sp.Function("w")(CLIPPED_DISTANCE)

# 3. ALiBi: a head-specific geometric slope times the (negative) distance.
ALIBI_SLOPE = 2 ** (-8 * head / n_heads)
ALIBI_BIAS = -ALIBI_SLOPE * (query_pos - key_pos)

# 4. RoPE: a 2D rotation by position times a geometric frequency.
ROPE_FREQUENCY = 10000 ** (-2 * pair_index / d_model)
rope_angle = query_pos * theta
ROPE_ROTATION = sp.Matrix(
    [
        [sp.cos(rope_angle), -sp.sin(rope_angle)],
        [sp.sin(rope_angle), sp.cos(rope_angle)],
    ]
)

# 5. Multi-query attention: one shared key/value head.
MQA_KV_HEADS = sp.Integer(1)
MQA_KV_CACHE = 2 * MQA_KV_HEADS * d_k  # K and V entries per token per layer

# 6. Grouped-query attention: query heads per key/value head, and the cache size.
GQA_HEADS_PER_KV = n_heads / n_kv_heads
GQA_KV_CACHE = 2 * n_kv_heads * d_k

# 7. Online softmax: running max, normalizer and weighted accumulator.
score = sp.Symbol("x", real=True)  # New score
value = sp.Symbol("v", real=True)  # New value
running_max = sp.Symbol(r"m", real=True)  # Previous max
running_sum = sp.Symbol(r"\ell", positive=True, real=True)  # Previous normalizer
running_acc = sp.Symbol("a", real=True)  # Previous weighted accumulator
ONLINE_MAX = sp.Max(running_max, score)
ONLINE_SUM = sp.exp(running_max - ONLINE_MAX) * running_sum + sp.exp(score - ONLINE_MAX)
ONLINE_ACC = sp.exp(running_max - ONLINE_MAX) * running_acc + sp.exp(score - ONLINE_MAX) * value
ONLINE_WEIGHT = ONLINE_ACC / ONLINE_SUM

# One representative SymPy definition per registered equation name.
SYMPY_DEFINITIONS: dict[str, sp.Basic] = {
    "qkv_projections": QUERY_PROJECTION,
    "relative_position_bias": RELATIVE_POSITION_BIAS,
    "alibi_bias": ALIBI_BIAS,
    "rotary_position_embedding": ROPE_ROTATION,
    "multi_query_attention": MQA_KV_CACHE,
    "grouped_query_attention": GQA_KV_CACHE,
    "online_softmax": ONLINE_WEIGHT,
}


class AttentionEquations:
    """Modern attention variants: projections, position schemes, KV sharing, online softmax."""

    @staticmethod
    @equation("attention")
    def qkv_projections() -> Equation:
        """Query, key and value projections.

        SymPy: ``QUERY_PROJECTION = X * W_Q`` (and the K, V analogues); each
        maps T tokens of width d_model to T tokens of width d_k.

        Source: attention.py
        """
        return Equation(
            id="attention.qkv_projections",
            year=2017,
            name="Query-Key-Value Projections",
            latex=r"Q = XW_Q, \quad K = XW_K, \quad V = XW_V",
            description=(
                "Learned linear maps from the model width d_model to the per-head width d_k. "
                "Every token becomes a query, a key and a value: attention compares queries "
                "with keys and aggregates the matching values."
            ),
            history=(
                "The query/key/value vocabulary comes from attention in neural machine translation "
                "(Bahdanau et al., 2015), where a decoder query selects among encoder states. "
                "Vaswani et al. (2017) turned it into three learned projections of the same sequence, "
                "which is what makes self-attention a small set of dense matrix products and lets "
                "every position attend to every other in parallel."
            ),
            citations=[
                "Vaswani, A., Shazeer, N., Parmar, N., Uszkoreit, J., Jones, L., Gomez, A. N., "
                "Kaiser, L., & Polosukhin, I. (2017). Attention is All You Need. NeurIPS. arXiv:1706.03762.",
                "Bahdanau, D., Cho, K., & Bengio, Y. (2015). Neural Machine Translation by Jointly "
                "Learning to Align and Translate. ICLR. arXiv:1409.0473.",
            ],
            concepts=["attention", "projection", "query", "key", "value"],
        )

    @staticmethod
    @equation("attention")
    def relative_position_bias() -> Equation:
        """Learned relative-position bias added to the attention logits.

        SymPy: ``RELATIVE_POSITION_BIAS = w(clip(m - n, -k, k))``.

        Source: attention.py
        """
        return Equation(
            id="attention.relative_position_bias",
            year=2020,
            name="Relative Position Bias",
            latex=(
                r"B_{mn} = w_{\mathrm{clip}(m-n,\,k)}, \quad "
                r"\mathrm{Attention}(Q,K,V) = \mathrm{softmax}\left(\frac{QK^\top}{\sqrt{d_k}} + B\right)V"
            ),
            description=(
                "Add a learned scalar to every attention logit, indexed by the clipped "
                "relative distance between query and key. Unlike absolute embeddings, the "
                "same weight applies wherever the pair occurs, so the pattern transfers "
                "across positions and sequence lengths."
            ),
            history=(
                "Shaw et al. (2018) introduced relative position representations in self-attention, "
                "replacing absolute position embeddings inside the attention computation. "
                "T5 (Raffel et al., 2020) simplified this to a per-head bias added to the logits, "
                "with logarithmically bucketed distances so nearby positions get fine resolution "
                "and far positions share buckets. The bias is cheap: it is a lookup table, not a "
                "matrix product, and it is now common in speech and long-context models."
            ),
            citations=[
                "Raffel, C., Shazeer, N., Roberts, A., Lee, K., Narang, S., Matena, M., Zhou, Y., "
                "Li, W., & Liu, P. J. (2020). Exploring the Limits of Transfer Learning with a "
                "Unified Text-to-Text Transformer. JMLR, 21(140). arXiv:1910.10683.",
                "Shaw, P., Uszkoreit, J., & Vaswani, A. (2018). Self-Attention with Relative "
                "Position Representations. NAACL. arXiv:1803.02155.",
            ],
            concepts=["position bias", "relative position", "attention logits", "T5"],
        )

    @staticmethod
    @equation("attention")
    def alibi_bias() -> Equation:
        """ALiBi: linear distance penalty with head-specific geometric slopes.

        SymPy: ``ALIBI_BIAS = -2**(-8*h/H) * (m - n)``.

        Source: attention.py
        """
        return Equation(
            id="attention.alibi_bias",
            year=2021,
            name="ALiBi Attention Bias",
            latex=(
                r"\mathrm{score}(m,n) = \frac{q_m k_n^\top}{\sqrt{d_k}} - s_h (m-n), \quad "
                r"s_h = 2^{-8h/H} \quad (n \le m)"
            ),
            description=(
                "Attention with Linear Biases adds no position embedding at all: it penalizes "
                "the logit by a head-specific slope times the query-key distance. The penalty is "
                "static (not learned), and it biases attention toward recent tokens."
            ),
            history=(
                "Press et al. (2021) observed that causal attention already knows where it is "
                "going: the softmax over past keys is easier when recency is favored. ALiBi "
                "encodes that with one multiplication, and because the bias depends only on "
                "distance it extrapolates to sequence lengths unseen in training. The slopes form "
                "a geometric sequence across heads, from 1/2 to 1/256 for eight heads, so "
                "different heads attend at different effective ranges. This made ALiBi a popular "
                "drop-in alternative to rotary embeddings for length generalization."
            ),
            citations=[
                "Press, O., Smith, N. A., & Lewis, M. (2021). Train Short, Test Long: Attention "
                "with Linear Biases Enables Input Length Extrapolation. ICLR 2022. arXiv:2108.12409.",
            ],
            concepts=["ALiBi", "linear bias", "length extrapolation", "position", "causal attention"],
        )

    @staticmethod
    @equation("attention")
    def rotary_position_embedding() -> Equation:
        """RoPE: rotate query/key pairs by position times a geometric frequency.

        SymPy: ``ROPE_ROTATION = [[cos(m*theta), -sin(m*theta)], [sin(m*theta), cos(m*theta)]]``
        and ``ROPE_FREQUENCY = 10000**(-2*i/d_model)``.

        Source: attention.py
        """
        return Equation(
            id="attention.rotary_position_embedding",
            year=2021,
            name="Rotary Position Embedding (RoPE)",
            latex=(
                r"\begin{pmatrix} x'_{2i} \\ x'_{2i+1} \end{pmatrix} = "
                r"\begin{pmatrix} \cos m\theta_i & -\sin m\theta_i \\ "
                r"\sin m\theta_i & \cos m\theta_i \end{pmatrix}"
                r"\begin{pmatrix} x_{2i} \\ x_{2i+1} \end{pmatrix}, \quad "
                r"\theta_i = 10000^{-2i/d}"
            ),
            description=(
                "Rotate each adjacent pair of query/key dimensions by an angle proportional "
                "to the token position, with a different frequency per pair. Because rotations "
                "compose, the dot product of a rotated query and key depends only on their "
                "relative position."
            ),
            history=(
                "Su et al. (2021) proposed RoPE to encode position in the attention dot product "
                "rather than adding it to the embeddings. The construction reuses the complex-number "
                "picture of a 2D rotation: pairing dimensions and rotating by m*theta_i makes "
                "q_m^T k_n a function of m-n. The geometric frequency schedule (10000^(-2i/d)) mirrors "
                "the sinusoidal encoding of Vaswani et al. (2017). RoPE became the default in open "
                "decoder-only models (Llama, Mistral, Qwen), and its frequency layout is the knob "
                "tuned by long-context methods such as position interpolation and YaRN."
            ),
            citations=[
                "Su, J., Lu, Y., Pan, S., Murtadha, A., Wen, B., & Liu, Y. (2021). RoFormer: "
                "Enhanced Transformer with Rotary Position Embedding. arXiv:2104.09864.",
                "Vaswani, A., Shazeer, N., Parmar, N., Uszkoreit, J., Jones, L., Gomez, A. N., "
                "Kaiser, L., & Polosukhin, I. (2017). Attention is All You Need. NeurIPS. arXiv:1706.03762.",
            ],
            concepts=["RoPE", "rotary embedding", "position", "relative position", "complex rotation"],
        )

    @staticmethod
    @equation("attention")
    def multi_query_attention() -> Equation:
        """Multi-query attention: all query heads share one key/value head.

        SymPy: ``MQA_KV_HEADS = 1`` and ``MQA_KV_CACHE = 2 * MQA_KV_HEADS * d_k``.

        Source: attention.py
        """
        return Equation(
            id="attention.multi_query_attention",
            year=2019,
            name="Multi-Query Attention (MQA)",
            latex=(
                r"Q = XW_Q \in \mathbb{R}^{T \times H d_k}, \quad "
                r"K = XW_K \in \mathbb{R}^{T \times d_k}, \quad "
                r"V = XW_V \in \mathbb{R}^{T \times d_k}"
            ),
            description=(
                "Keep H independent query heads but a single shared key head and value head. "
                "The key/value cache shrinks by a factor of H, which is the memory bottleneck "
                "during autoregressive decoding."
            ),
            history=(
                "Shazeer (2019) noted that incremental decoding is memory-bandwidth bound: every "
                "generated token must reload the cached keys and values, and with H heads that cache "
                "is H times larger than it needs to be. Sharing one key/value head across all query "
                "heads cuts the cache and its traffic by H, at a small quality cost. The tradeoff was "
                "widely adopted (PaLM, Falcon) and motivated grouped-query attention as a middle ground."
            ),
            citations=[
                "Shazeer, N. (2019). Fast Transformer Decoding: One Write-Head is All You Need. arXiv:1911.02150.",
            ],
            concepts=["multi-query attention", "KV cache", "inference efficiency", "head sharing"],
        )

    @staticmethod
    @equation("attention")
    def grouped_query_attention() -> Equation:
        """Grouped-query attention: groups of query heads share a key/value head.

        SymPy: ``GQA_HEADS_PER_KV = H / H_kv`` and ``GQA_KV_CACHE = 2 * H_kv * d_k``.

        Source: attention.py
        """
        return Equation(
            id="attention.grouped_query_attention",
            year=2023,
            name="Grouped-Query Attention (GQA)",
            latex=(
                r"G = \frac{H}{H_{kv}}, \quad K, V \in \mathbb{R}^{T \times H_{kv} d_k}, \quad "
                r"\text{KV cache} \propto H_{kv}"
            ),
            description=(
                "Interpolate between multi-head and multi-query attention: partition the H query "
                "heads into H_kv groups, and let each group share one key head and one value head. "
                "H_kv = H recovers multi-head attention; H_kv = 1 recovers multi-query attention."
            ),
            history=(
                "Ainslie et al. (2023) introduced GQA as a way to get most of MQA's inference speedup "
                "without its quality loss, and showed that an existing multi-head checkpoint can be "
                "'uptrained' into a grouped-query model by mean-pooling its key/value heads. The "
                "parameter G controls the tradeoff directly. GQA is now standard in open "
                "decoder-only models (Llama 2 and 3, Mistral), where H_kv is typically 8 for 32 query heads."
            ),
            citations=[
                "Ainslie, J., Lee-Thorp, J., de Jong, Z., Zemlyanskiy, Y., Lebron, F., & Sanghai, S. "
                "(2023). GQA: Training Generalized Multi-Query Transformer Models from Multi-Head "
                "Checkpoints. EMNLP. arXiv:2305.13245.",
            ],
            concepts=["grouped-query attention", "KV cache", "inference efficiency", "head sharing", "uptraining"],
        )

    @staticmethod
    @equation("attention")
    def online_softmax() -> Equation:
        """Online softmax: update the max, normalizer and accumulator in one pass.

        SymPy: ``ONLINE_SUM = exp(m - max(m, x)) * l + exp(x - max(m, x))`` (and the
        accumulator analogue), with ``ONLINE_WEIGHT = ONLINE_ACC / ONLINE_SUM``.

        Source: attention.py
        """
        return Equation(
            id="attention.online_softmax",
            year=2022,
            name="Online Softmax",
            latex=(
                r"m' = \max(m, x), \quad \ell' = e^{m-m'}\ell + e^{x-m'}, \quad "
                r"a' = e^{m-m'}a + e^{x-m'}v"
            ),
            description=(
                "Incremental softmax: absorb one new score x and value v into a running maximum m, "
                "normalizer l and weighted accumulator a. Rescaling by exp(m - m') keeps the "
                "result numerically stable and identical to the exact softmax, without ever "
                "materializing or re-reading all scores."
            ),
            history=(
                "Milakov & Gimelshein (2018) showed that the softmax normalizer can be computed "
                "online with the running-max rescaling used here, avoiding a two-pass maximum. "
                "Dao et al. (2022) built FlashAttention on the same recurrence: tile the query, key "
                "and value matrices through on-chip memory, update (m, l, a) per tile, and never "
                "write the T x T score matrix to high-bandwidth memory. The result is exact "
                "attention with memory linear in T rather than quadratic, which is what made "
                "long-context training practical."
            ),
            citations=[
                "Dao, T., Fu, D. Y., Ermon, S., Rudra, A., & Re, C. (2022). FlashAttention: Fast and "
                "Memory-Efficient Exact Attention with IO-Awareness. NeurIPS. arXiv:2205.14135.",
                "Milakov, M., & Gimelshein, N. (2018). Online normalizer calculation for softmax. arXiv:1805.02867.",
            ],
            concepts=["online softmax", "FlashAttention", "numerical stability", "memory efficiency"],
        )


# Convenience exports
def get_all_equations() -> dict[str, Equation]:
    """Return all attention variant equations."""
    return equations_for("attention")
