"""Concrete taxonomy examples: mechanical oscillator ↔ RLC circuit."""

from .models import (
    EquationTaxonomy,
    MathematicalForm,
    ParameterMapping,
    Relation,
    RelationshipKind,
    RelationshipStrength,
    RelationshipType,
    TaxonomyIdentifier,
)

# ============================================================================
# Identifiers
# ============================================================================

MECHANICAL_OSCILLATOR = TaxonomyIdentifier(
    domain="mechanics", family="damped_oscillator", name="mechanical_damped_oscillator"
)

RLC_CIRCUIT = TaxonomyIdentifier(domain="electrical", family="rlc", name="rlc_circuit")


# ============================================================================
# Taxonomies
# ============================================================================

MECHANICAL_OSCILLATOR_TAXONOMY = EquationTaxonomy(
    identifier=MECHANICAL_OSCILLATOR,
    mathematical_form=MathematicalForm(
        primary="ordinary_differential_equation",
        order=2,
        linearity="linear",
        time_dependence="time_invariant",
        variables="continuous",
    ),
    physical_role=["state_evolution", "forced", "dissipative"],
    structural_features=["energy_storage", "energy_dissipation", "input_output", "feedback_compatible"],
    domain="mechanics",
    structural_families=["LinearTimeInvariantSecondOrder", "DissipativeSystem", "PortHamiltonianSystem"],
    discovered_by="Classical mechanics tradition",
    year_discovered=None,  # Ancient
    references=["Newton's second law (1687)", "Hooke's law (1660s)", "Stokes drag (1845)"],
    notes="Fundamental model in mechanical engineering. Foundation for understanding vibration, shock absorbers, seismic isolation.",
)


RLC_CIRCUIT_TAXONOMY = EquationTaxonomy(
    identifier=RLC_CIRCUIT,
    mathematical_form=MathematicalForm(
        primary="ordinary_differential_equation",
        order=2,
        linearity="linear",
        time_dependence="time_invariant",
        variables="continuous",
    ),
    physical_role=["state_evolution", "forced", "dissipative"],
    structural_features=["energy_storage", "energy_dissipation", "input_output", "feedback_compatible"],
    domain="electrical",
    structural_families=["LinearTimeInvariantSecondOrder", "DissipativeSystem", "PortHamiltonianSystem"],
    discovered_by="Electrical circuit analysis tradition",
    year_discovered=None,
    references=["Ohm's law (1827)", "Faraday's law (1831)", "Circuit analysis (19th century onward)"],
    notes="Fundamental model in electrical engineering. Basis for filters, resonant circuits, oscillators.",
)


# ============================================================================
# Relationship: Parameter Correspondence and State-Space Equivalence
# ============================================================================

MECH_RLC_PARAMETER_MAPPING = {
    "mass_inductance": ParameterMapping(
        source_param="m",
        target_param="L",
        source_name="mass",
        target_name="inductance",
        interpretation="Inertia (mass) corresponds to inductance; both resist change in velocity/current",
        normalized_form="Both enter as coefficient of highest-order derivative",
        units_source="kg",
        units_target="H",
    ),
    "damping_resistance": ParameterMapping(
        source_param="c",
        target_param="R",
        source_name="damping coefficient",
        target_name="resistance",
        interpretation="Mechanical damping (friction) corresponds to resistance; both dissipate energy proportional to velocity/current",
        normalized_form="Both multiplied by first derivative of state variable",
        units_source="N·s/m",
        units_target="Ω",
    ),
    "stiffness_capacitance": ParameterMapping(
        source_param="k",
        target_param="1/C",
        source_name="spring stiffness",
        target_name="inverse capacitance",
        interpretation="Spring stiffness corresponds to 1/C; both provide restoring force/voltage proportional to displacement/charge",
        normalized_form="Both enter without derivative (0th-order term)",
        units_source="N/m",
        units_target="1/F",
    ),
    "forcing_voltage": ParameterMapping(
        source_param="F(t)",
        target_param="V(t)",
        source_name="applied force",
        target_name="applied voltage",
        interpretation="External force input corresponds to voltage input",
        normalized_form="Both appear as forcing term on right-hand side",
        units_source="N",
        units_target="V",
    ),
    "displacement_charge": ParameterMapping(
        source_param="x",
        target_param="q",
        source_name="displacement",
        target_name="charge",
        interpretation="Position of mass corresponds to charge on capacitor",
        normalized_form="Both are the state variable being integrated",
        units_source="m",
        units_target="C",
    ),
    "velocity_current": ParameterMapping(
        source_param="ẋ",
        target_param="q̇ = i",
        source_name="velocity",
        target_name="current",
        interpretation="Velocity of mass corresponds to electrical current",
        normalized_form="Both are first derivative of state",
        units_source="m/s",
        units_target="A",
    ),
}


MECH_RLC_RELATION = Relation(
    source=MECHANICAL_OSCILLATOR,
    target=RLC_CIRCUIT,
    relationship=RelationshipType(
        kind=RelationshipKind.PARAMETER_CORRESPONDENCE,
        definition=(
            "Under the specified variable and parameter substitution, the mechanical damped oscillator "
            "and RLC circuit exhibit identical normalized state-space dynamics. "
            "Both can be written in the form: ξ̈ + 2ζω₀ξ̇ + ω₀²ξ = u, "
            "where ω₀² = k/m or 1/(LC), and ζ = c/(2√(km)) or R√(C/L)/2. "
            "This correspondence is structure-preserving: energy storage, dissipation, and forcing map cleanly across domains."
        ),
        strength=RelationshipStrength.PROVEN_EQUIVALENCE,
        formal_proof="math_trace.theorems.mechanical_rlc_normalized_state_space_equivalence",
        formal_proof_url="https://github.com/baseline0/math-trace/blob/main/src/DynamicalSystem.lean",
        notes="This is a canonical example of domain-independent structure. Both systems are instances of port-Hamiltonian systems.",
    ),
    parameter_mapping=MECH_RLC_PARAMETER_MAPPING,
    normalized_form_source=r"m\ddot{x} + c\dot{x} + kx = F(t)",
    normalized_form_target=r"L\ddot{q} + R\dot{q} + \frac{1}{C}q = V(t)",
    visual_diagram="bond_graph_second_order_system",
    visual_diagram_url=None,
    notes=(
        "A bond-graph diagram is a candidate asset for this example; no hosted image is provided. "
        "This correspondence is one of the most important in systems theory. "
        "It demonstrates that energy-dissipative, second-order linear systems have a common abstract structure "
        "independent of physical domain. Extensions to thermal systems (RC circuits), "
        "hydraulic systems, and even quantum harmonic oscillators follow similar patterns."
    ),
    discovered_by="Systems and control theory tradition",
    year_discovered=1960,  # Approximate; the analogy is much older, but formal state-space theory developed mid-20th century
    references=[
        "Paynter, H. M. (1961). Analysis and design of engineering systems. MIT Press. (Bond graphs)",
        "Kalman, R. E., Falb, P. L., & Arbib, M. A. (1969). Topics in mathematical systems theory. McGraw-Hill. (State-space theory)",
        "van der Schaft, A. (2017). Port-Hamiltonian differential-algebraic systems. Springer. (Unified framework)",
    ],
)


# Add relations to taxonomies
MECHANICAL_OSCILLATOR_TAXONOMY.relations.append(MECH_RLC_RELATION)
RLC_CIRCUIT_TAXONOMY.relations.append(MECH_RLC_RELATION)


# ============================================================================
# Attention variants (deep learning)
# ============================================================================

SOFTMAX_ATTENTION = TaxonomyIdentifier(domain="deep_learning", family="attention", name="softmax_attention")
QKV_PROJECTIONS = TaxonomyIdentifier(domain="deep_learning", family="attention", name="qkv_projections")
RELATIVE_POSITION_BIAS = TaxonomyIdentifier(domain="deep_learning", family="attention", name="relative_position_bias")
ALIBI_BIAS = TaxonomyIdentifier(domain="deep_learning", family="attention", name="alibi_bias")
ROTARY_POSITION_EMBEDDING = TaxonomyIdentifier(
    domain="deep_learning", family="attention", name="rotary_position_embedding"
)
MULTI_QUERY_ATTENTION = TaxonomyIdentifier(domain="deep_learning", family="attention", name="multi_query_attention")
GROUPED_QUERY_ATTENTION = TaxonomyIdentifier(domain="deep_learning", family="attention", name="grouped_query_attention")
ONLINE_SOFTMAX = TaxonomyIdentifier(domain="deep_learning", family="attention", name="online_softmax")


SOFTMAX_ATTENTION_TAXONOMY = EquationTaxonomy(
    identifier=SOFTMAX_ATTENTION,
    mathematical_form=MathematicalForm(primary="algebraic", linearity="nonlinear", variables="discrete"),
    physical_role=["representation_learning", "sequence_mixing"],
    structural_features=["input_output", "context_dependent"],
    domain="deep_learning",
    structural_families=["SoftmaxAttention"],
    discovered_by="Vaswani et al.",
    year_discovered=2017,
    references=["Vaswani, A., et al. (2017). Attention is All You Need. NeurIPS. arXiv:1706.03762."],
    notes="The scaled dot-product attention that every variant in this family specializes.",
)

QKV_PROJECTIONS_TAXONOMY = EquationTaxonomy(
    identifier=QKV_PROJECTIONS,
    mathematical_form=MathematicalForm(primary="algebraic", linearity="linear", variables="discrete"),
    physical_role=["representation_learning", "feature_projection"],
    structural_features=["input_output", "learned_parameters"],
    domain="deep_learning",
    structural_families=["LearnedLinearProjection", "SoftmaxAttention"],
    discovered_by="Vaswani et al.",
    year_discovered=2017,
    references=["Vaswani, A., et al. (2017). Attention is All You Need. NeurIPS. arXiv:1706.03762."],
    notes="Three dense projections of the same token sequence into query, key and value spaces.",
)

RELATIVE_POSITION_BIAS_TAXONOMY = EquationTaxonomy(
    identifier=RELATIVE_POSITION_BIAS,
    mathematical_form=MathematicalForm(primary="algebraic", linearity="nonlinear", variables="discrete"),
    physical_role=["representation_learning", "sequence_mixing"],
    structural_features=["input_output", "translation_equivariant", "learned_parameters"],
    domain="deep_learning",
    structural_families=["SoftmaxAttention", "AdditivePositionBias"],
    discovered_by="Shaw et al.; Raffel et al.",
    year_discovered=2018,
    references=[
        "Shaw, P., Uszkoreit, J., & Vaswani, A. (2018). Self-Attention with Relative Position Representations. NAACL.",
        "Raffel, C., et al. (2020). Exploring the Limits of Transfer Learning with a Unified Text-to-Text Transformer. JMLR.",
    ],
    notes="A learned scalar per clipped relative distance, added to the attention logits.",
)

ALIBI_BIAS_TAXONOMY = EquationTaxonomy(
    identifier=ALIBI_BIAS,
    mathematical_form=MathematicalForm(primary="algebraic", linearity="nonlinear", variables="discrete"),
    physical_role=["representation_learning", "sequence_mixing"],
    structural_features=["input_output", "translation_equivariant", "fixed_parameters"],
    domain="deep_learning",
    structural_families=["SoftmaxAttention", "AdditivePositionBias"],
    discovered_by="Press et al.",
    year_discovered=2021,
    references=["Press, O., Smith, N. A., & Lewis, M. (2021). Train Short, Test Long. ICLR 2022. arXiv:2108.12409."],
    notes="A fixed linear distance penalty with head-specific geometric slopes; no position embedding.",
)

ROTARY_POSITION_EMBEDDING_TAXONOMY = EquationTaxonomy(
    identifier=ROTARY_POSITION_EMBEDDING,
    mathematical_form=MathematicalForm(primary="algebraic", linearity="linear", variables="discrete"),
    physical_role=["representation_learning", "feature_projection"],
    structural_features=["input_output", "translation_equivariant", "fixed_parameters"],
    domain="deep_learning",
    structural_families=["SoftmaxAttention", "RotaryPositionEncoding"],
    discovered_by="Su et al.",
    year_discovered=2021,
    references=[
        "Su, J., et al. (2021). RoFormer: Enhanced Transformer with Rotary Position Embedding. arXiv:2104.09864."
    ],
    notes="Pairwise 2D rotations by position times a geometric frequency; the dot product becomes relative.",
)

MULTI_QUERY_ATTENTION_TAXONOMY = EquationTaxonomy(
    identifier=MULTI_QUERY_ATTENTION,
    mathematical_form=MathematicalForm(primary="algebraic", linearity="nonlinear", variables="discrete"),
    physical_role=["representation_learning", "sequence_mixing"],
    structural_features=["input_output", "parameter_sharing", "memory_bound"],
    domain="deep_learning",
    structural_families=["SoftmaxAttention", "MultiHeadAttention"],
    discovered_by="Shazeer",
    year_discovered=2019,
    references=["Shazeer, N. (2019). Fast Transformer Decoding: One Write-Head is All You Need. arXiv:1911.02150."],
    notes="All query heads share one key head and one value head, shrinking the KV cache by a factor of H.",
)

GROUPED_QUERY_ATTENTION_TAXONOMY = EquationTaxonomy(
    identifier=GROUPED_QUERY_ATTENTION,
    mathematical_form=MathematicalForm(primary="algebraic", linearity="nonlinear", variables="discrete"),
    physical_role=["representation_learning", "sequence_mixing"],
    structural_features=["input_output", "parameter_sharing", "memory_bound"],
    domain="deep_learning",
    structural_families=["SoftmaxAttention", "MultiHeadAttention"],
    discovered_by="Ainslie et al.",
    year_discovered=2023,
    references=[
        "Ainslie, J., et al. (2023). GQA: Training Generalized Multi-Query Transformer Models from Multi-Head Checkpoints. EMNLP."
    ],
    notes="Groups of query heads share a key/value head; H_kv = H is multi-head, H_kv = 1 is multi-query.",
)

ONLINE_SOFTMAX_TAXONOMY = EquationTaxonomy(
    identifier=ONLINE_SOFTMAX,
    mathematical_form=MathematicalForm(primary="algebraic", linearity="nonlinear", variables="discrete"),
    physical_role=["representation_learning", "numerical_algorithm"],
    structural_features=["streaming", "numerically_stable", "memory_bound"],
    domain="deep_learning",
    structural_families=["SoftmaxAttention", "StreamingReduction"],
    discovered_by="Milakov & Gimelshein; Dao et al.",
    year_discovered=2018,
    references=[
        "Milakov, M., & Gimelshein, N. (2018). Online normalizer calculation for softmax. arXiv:1805.02867.",
        "Dao, T., et al. (2022). FlashAttention. NeurIPS. arXiv:2205.14135.",
    ],
    notes="Running max, normalizer and weighted accumulator updated in one pass over the scores.",
)


# ============================================================================
# Attention relations
# ============================================================================

QKV_PREREQUISITE_ATTENTION = Relation(
    source=QKV_PROJECTIONS,
    target=SOFTMAX_ATTENTION,
    relationship=RelationshipType(
        kind=RelationshipKind.PREREQUISITE,
        definition="The projections supply the Q, K and V matrices that softmax attention consumes.",
        strength=RelationshipStrength.STRUCTURAL,
    ),
    normalized_form_source=r"Q = XW_Q,\ K = XW_K,\ V = XW_V",
    normalized_form_target=r"\mathrm{softmax}(QK^\top/\sqrt{d_k})V",
)

RELATIVE_BIAS_APPLIED_TO_ATTENTION = Relation(
    source=RELATIVE_POSITION_BIAS,
    target=SOFTMAX_ATTENTION,
    relationship=RelationshipType(
        kind=RelationshipKind.APPLICATION,
        definition="The relative-position bias is added to the attention logits before the softmax.",
        strength=RelationshipStrength.STRUCTURAL,
    ),
    normalized_form_source=r"B_{mn} = w_{\mathrm{clip}(m-n,\,k)}",
    normalized_form_target=r"\mathrm{softmax}(QK^\top/\sqrt{d_k} + B)V",
)

ALIBI_INSTANCE_OF_RELATIVE_BIAS = Relation(
    source=ALIBI_BIAS,
    target=RELATIVE_POSITION_BIAS,
    relationship=RelationshipType(
        kind=RelationshipKind.APPLICATION,
        definition="ALiBi is the fixed, non-learned instance of an additive position bias: B_{mn} = -s_h (m-n).",
        strength=RelationshipStrength.STRUCTURAL,
    ),
    normalized_form_source=r"B_{mn} = -s_h (m-n)",
    normalized_form_target=r"B_{mn} = w_{\mathrm{clip}(m-n,\,k)}",
)

ROPE_APPLIED_TO_ATTENTION = Relation(
    source=ROTARY_POSITION_EMBEDDING,
    target=SOFTMAX_ATTENTION,
    relationship=RelationshipType(
        kind=RelationshipKind.APPLICATION,
        definition="RoPE rotates queries and keys before the dot product, so attention sees relative positions.",
        strength=RelationshipStrength.STRUCTURAL,
    ),
    normalized_form_source=r"q_m' = R_m q_m,\ k_n' = R_n k_n",
    normalized_form_target=r"q_m'^\top k_n' = q_m^\top R_{n-m} k_n",
)

MQA_SHARED_STRUCTURE_ATTENTION = Relation(
    source=MULTI_QUERY_ATTENTION,
    target=SOFTMAX_ATTENTION,
    relationship=RelationshipType(
        kind=RelationshipKind.SHARED_STRUCTURE,
        definition="MQA is softmax attention with the key and value heads shared across every query head.",
        strength=RelationshipStrength.STRUCTURAL,
    ),
    parameter_mapping={
        "query_heads": ParameterMapping(
            source_param="H",
            target_param="H",
            source_name="query heads",
            target_name="query heads",
            interpretation="The query side keeps H independent heads in both.",
        ),
        "kv_heads": ParameterMapping(
            source_param="1",
            target_param="H",
            source_name="shared KV head",
            target_name="KV heads",
            interpretation="MQA collapses the H key/value heads to one.",
        ),
    },
)

GQA_GENERALIZES_MQA = Relation(
    source=GROUPED_QUERY_ATTENTION,
    target=MULTI_QUERY_ATTENTION,
    relationship=RelationshipType(
        kind=RelationshipKind.SHARED_STRUCTURE,
        definition="GQA reduces to MQA when there is one key/value group (H_kv = 1), and to MHA when H_kv = H.",
        strength=RelationshipStrength.STRUCTURAL,
    ),
    parameter_mapping={
        "kv_groups": ParameterMapping(
            source_param="H_{kv}",
            target_param="1",
            source_name="KV heads",
            target_name="shared KV head",
            interpretation="Setting H_kv = 1 recovers multi-query attention.",
        ),
    },
)

ONLINE_SOFTMAX_IMPLEMENTS_ATTENTION = Relation(
    source=ONLINE_SOFTMAX,
    target=SOFTMAX_ATTENTION,
    relationship=RelationshipType(
        kind=RelationshipKind.APPLICATION,
        definition="The online-softmax recurrence computes exactly the softmax weights of attention, tile by tile.",
        strength=RelationshipStrength.STRUCTURAL,
    ),
    normalized_form_source=r"a'/\ell' \ \text{after each tile}",
    normalized_form_target=r"\mathrm{softmax}(QK^\top/\sqrt{d_k})V",
)

ATTENTION_RELATIONS = [
    QKV_PREREQUISITE_ATTENTION,
    RELATIVE_BIAS_APPLIED_TO_ATTENTION,
    ALIBI_INSTANCE_OF_RELATIVE_BIAS,
    ROPE_APPLIED_TO_ATTENTION,
    MQA_SHARED_STRUCTURE_ATTENTION,
    GQA_GENERALIZES_MQA,
    ONLINE_SOFTMAX_IMPLEMENTS_ATTENTION,
]

ATTENTION_TAXONOMIES = {
    taxonomy.identifier.full_id(): taxonomy
    for taxonomy in (
        SOFTMAX_ATTENTION_TAXONOMY,
        QKV_PROJECTIONS_TAXONOMY,
        RELATIVE_POSITION_BIAS_TAXONOMY,
        ALIBI_BIAS_TAXONOMY,
        ROTARY_POSITION_EMBEDDING_TAXONOMY,
        MULTI_QUERY_ATTENTION_TAXONOMY,
        GROUPED_QUERY_ATTENTION_TAXONOMY,
        ONLINE_SOFTMAX_TAXONOMY,
    )
}

# Like the mechanical/RLC pair, a relation is recorded on both endpoints so lookup works from either side.
for _relation in ATTENTION_RELATIONS:
    ATTENTION_TAXONOMIES[_relation.source.full_id()].relations.append(_relation)
    ATTENTION_TAXONOMIES[_relation.target.full_id()].relations.append(_relation)
