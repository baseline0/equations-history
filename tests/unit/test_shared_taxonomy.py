"""Tests for shared_taxonomy module."""

import pytest

from equations_history.shared_taxonomy.examples import (
    ALIBI_BIAS,
    ATTENTION_TAXONOMIES,
    BLAHUT_ARIMOTO,
    GROUPED_QUERY_ATTENTION,
    HUFFMAN_CODING,
    KRAFT_INEQUALITY,
    MECH_RLC_RELATION,
    MECHANICAL_OSCILLATOR,
    MECHANICAL_OSCILLATOR_TAXONOMY,
    MULTI_QUERY_ATTENTION,
    RATE_DISTORTION,
    RELATIVE_POSITION_BIAS,
    RLC_CIRCUIT,
    RLC_CIRCUIT_TAXONOMY,
    ROTARY_POSITION_EMBEDDING,
    SOFTMAX_ATTENTION,
    SOURCE_CODING,
    SOURCE_CODING_TAXONOMIES,
)
from equations_history.shared_taxonomy.models import (
    EquationTaxonomy,
    MathematicalForm,
    Relation,
    RelationshipKind,
    RelationshipStrength,
    RelationshipType,
    TaxonomyIdentifier,
)
from equations_history.shared_taxonomy.registry import (
    find_shortest_path,
    get_equation,
    get_related_equations,
    get_relations,
    list_all_relations,
    list_equations,
    list_equations_by_domain,
    list_equations_by_family,
    register_equation,
    unregister_equation,
)


class TestTaxonomyIdentifier:
    """Test equation identifiers."""

    def test_identifier_full_id(self) -> None:
        """Test full_id() generates correct string."""
        assert MECHANICAL_OSCILLATOR.full_id() == "mechanics.damped_oscillator.mechanical_damped_oscillator"
        assert RLC_CIRCUIT.full_id() == "electrical.rlc.rlc_circuit"

    def test_identifier_string_representation(self) -> None:
        """Test string representation."""
        assert str(MECHANICAL_OSCILLATOR) == MECHANICAL_OSCILLATOR.full_id()


class TestParameterMapping:
    """Test parameter correspondences."""

    def test_mapping_completeness(self) -> None:
        """Test that mapping has required fields."""
        mapping = MECH_RLC_RELATION.parameter_mapping["mass_inductance"]
        assert mapping.source_param == "m"
        assert mapping.target_param == "L"
        assert mapping.source_name == "mass"
        assert mapping.target_name == "inductance"
        assert mapping.interpretation
        assert mapping.normalized_form

    def test_all_mappings_present(self) -> None:
        """Test that all expected mappings exist."""
        expected_keys = {
            "mass_inductance",
            "damping_resistance",
            "stiffness_capacitance",
            "forcing_voltage",
            "displacement_charge",
            "velocity_current",
        }
        assert set(MECH_RLC_RELATION.parameter_mapping.keys()) == expected_keys


class TestRelationship:
    """Test relationships between equations."""

    def test_relationship_kind(self) -> None:
        """Test relationship kind is correctly specified."""
        assert MECH_RLC_RELATION.relationship.kind == RelationshipKind.PARAMETER_CORRESPONDENCE

    def test_relationship_strength(self) -> None:
        """Test relationship strength reflects level of formalization."""
        assert MECH_RLC_RELATION.relationship.strength == RelationshipStrength.PROVEN_EQUIVALENCE

    def test_relationship_formal_proof_reference(self) -> None:
        """Test that formal proof is referenced."""
        assert MECH_RLC_RELATION.relationship.formal_proof
        assert "mechanical_rlc" in MECH_RLC_RELATION.relationship.formal_proof.lower()

    def test_normalized_forms_present(self) -> None:
        """Test that normalized forms are documented."""
        assert MECH_RLC_RELATION.normalized_form_source
        assert MECH_RLC_RELATION.normalized_form_target


class TestEquationTaxonomy:
    """Test equation taxonomies."""

    def test_mechanical_taxonomy_classification(self) -> None:
        """Test mechanical oscillator taxonomy."""
        tax = MECHANICAL_OSCILLATOR_TAXONOMY
        assert tax.domain == "mechanics"
        assert tax.mathematical_form.order == 2
        assert tax.mathematical_form.linearity == "linear"
        assert "energy_storage" in tax.structural_features
        assert "energy_dissipation" in tax.structural_features

    def test_rlc_taxonomy_classification(self) -> None:
        """Test RLC circuit taxonomy."""
        tax = RLC_CIRCUIT_TAXONOMY
        assert tax.domain == "electrical"
        assert tax.mathematical_form.order == 2
        assert tax.mathematical_form.linearity == "linear"
        assert "energy_storage" in tax.structural_features

    def test_taxonomies_in_same_families(self) -> None:
        """Test that both equations are in common structural families."""
        mech_families = set(MECHANICAL_OSCILLATOR_TAXONOMY.structural_families)
        rlc_families = set(RLC_CIRCUIT_TAXONOMY.structural_families)
        common = mech_families & rlc_families
        assert "LinearTimeInvariantSecondOrder" in common
        assert "DissipativeSystem" in common

    def test_relations_bidirectional(self) -> None:
        """Test that relations are recorded in both taxonomies."""
        mech_related = get_related_equations(MECHANICAL_OSCILLATOR)
        rlc_related = get_related_equations(RLC_CIRCUIT)
        assert RLC_CIRCUIT in mech_related
        assert MECHANICAL_OSCILLATOR in rlc_related

    def test_get_relations_by_kind(self) -> None:
        """Test filtering relations by kind."""
        tax = MECHANICAL_OSCILLATOR_TAXONOMY
        param_corr = tax.get_relations_by_kind(RelationshipKind.PARAMETER_CORRESPONDENCE)
        assert len(param_corr) > 0
        assert MECH_RLC_RELATION in param_corr

    def test_get_relations_by_strength(self) -> None:
        """Test filtering relations by strength."""
        tax = MECHANICAL_OSCILLATOR_TAXONOMY
        proven = tax.get_relations_by_strength(RelationshipStrength.PROVEN_EQUIVALENCE)
        assert len(proven) > 0
        assert MECH_RLC_RELATION in proven


class TestRegistry:
    """Test the equation registry."""

    def test_get_equation(self) -> None:
        """Test retrieving equation from registry."""
        mech = get_equation(MECHANICAL_OSCILLATOR)
        assert mech is not None
        assert mech.domain == "mechanics"

    def test_get_equation_not_found(self) -> None:
        """Test that missing equation returns None."""
        fake_id = TaxonomyIdentifier("unknown", "unknown", "unknown")
        assert get_equation(fake_id) is None

    def test_get_relations(self) -> None:
        """Test retrieving relations for an equation."""
        relations = get_relations(MECHANICAL_OSCILLATOR)
        assert len(relations) > 0
        assert MECH_RLC_RELATION in relations

    def test_list_equations(self) -> None:
        """Test listing all equations."""
        equations = list_equations()
        assert len(equations) >= 2
        assert MECHANICAL_OSCILLATOR_TAXONOMY in equations
        assert RLC_CIRCUIT_TAXONOMY in equations

    def test_list_equations_by_domain(self) -> None:
        """Test filtering equations by domain."""
        mech_eqs = list_equations_by_domain("mechanics")
        assert len(mech_eqs) >= 1
        assert MECHANICAL_OSCILLATOR_TAXONOMY in mech_eqs

        elec_eqs = list_equations_by_domain("electrical")
        assert len(elec_eqs) >= 1
        assert RLC_CIRCUIT_TAXONOMY in elec_eqs

    def test_list_all_relations(self) -> None:
        """Test listing all relations."""
        relations = list_all_relations()
        assert len(relations) > 0
        # The relation should appear in the list (possibly twice if bidirectional)
        assert any(r.source == MECHANICAL_OSCILLATOR and r.target == RLC_CIRCUIT for r in relations)


class TestRegistryMutationAndPaths:
    """Registration, family filtering and BFS over the global registry, always restored afterwards."""

    THROWAWAY = TaxonomyIdentifier("mechanics", "throwaway_family", "throwaway_equation")

    @classmethod
    def _throwaway(cls, relations: list[Relation] | None = None) -> EquationTaxonomy:
        return EquationTaxonomy(
            identifier=cls.THROWAWAY,
            mathematical_form=MathematicalForm(primary="algebraic"),
            domain="mechanics",
            relations=relations or [],
        )

    def test_register_and_unregister_round_trip(self) -> None:
        taxonomy = self._throwaway()
        try:
            register_equation(taxonomy)
            assert get_equation(self.THROWAWAY) is taxonomy
            assert taxonomy in list_equations_by_family("throwaway_family")
        finally:
            unregister_equation(self.THROWAWAY)

        assert get_equation(self.THROWAWAY) is None
        assert list_equations_by_family("throwaway_family") == []

    def test_unregistering_an_unknown_identifier_is_a_no_op(self) -> None:
        unregister_equation(TaxonomyIdentifier("none", "none", "none"))

    def test_unknown_equation_has_no_relations(self) -> None:
        assert get_relations(TaxonomyIdentifier("none", "none", "none")) == []

    def test_shortest_path_between_related_equations(self) -> None:
        assert find_shortest_path(MECHANICAL_OSCILLATOR, RLC_CIRCUIT) == [MECHANICAL_OSCILLATOR, RLC_CIRCUIT]
        assert find_shortest_path(RLC_CIRCUIT, MECHANICAL_OSCILLATOR) == [RLC_CIRCUIT, MECHANICAL_OSCILLATOR]

    def test_shortest_path_to_itself_is_the_single_node(self) -> None:
        assert find_shortest_path(MECHANICAL_OSCILLATOR, MECHANICAL_OSCILLATOR) == [MECHANICAL_OSCILLATOR]

    def test_no_path_between_unconnected_equations(self) -> None:
        assert find_shortest_path(MECHANICAL_OSCILLATOR, TaxonomyIdentifier("none", "none", "none")) is None

    def test_max_depth_limits_the_search(self) -> None:
        relation = Relation(
            source=self.THROWAWAY,
            target=MECHANICAL_OSCILLATOR,
            relationship=RelationshipType(
                kind=RelationshipKind.ANALOGY,
                definition="Test relation.",
                strength=RelationshipStrength.INFORMAL,
            ),
        )
        taxonomy = self._throwaway([relation])
        try:
            register_equation(taxonomy)
            assert find_shortest_path(self.THROWAWAY, RLC_CIRCUIT, max_depth=1) is None
            assert find_shortest_path(self.THROWAWAY, RLC_CIRCUIT, max_depth=2) == [
                self.THROWAWAY,
                MECHANICAL_OSCILLATOR,
                RLC_CIRCUIT,
            ]
        finally:
            unregister_equation(self.THROWAWAY)


class TestPrerequisiteAndApplicationKinds:
    """Test the prerequisite and application relation kinds.

    Uses a throwaway taxonomy rather than the registry so global state is untouched.
    """

    @staticmethod
    def _relation_with_kind(kind: str) -> Relation:
        """Build a relation between the two example equations with the given kind string."""
        return Relation(
            source=MECHANICAL_OSCILLATOR,
            target=RLC_CIRCUIT,
            relationship=RelationshipType(
                kind=RelationshipKind(kind),
                definition="Test relation.",
                strength=RelationshipStrength.INFORMAL,
            ),
        )

    @staticmethod
    def _taxonomy_with(relation: Relation) -> EquationTaxonomy:
        """Build an unregistered taxonomy holding one relation."""
        return EquationTaxonomy(
            identifier=MECHANICAL_OSCILLATOR,
            mathematical_form=MathematicalForm(primary="ordinary_differential_equation"),
            relations=[relation],
        )

    @pytest.mark.parametrize(
        ("kind_value", "expected"),
        [
            ("prerequisite", RelationshipKind.PREREQUISITE),
            ("application", RelationshipKind.APPLICATION),
        ],
    )
    def test_valid_kind_is_accepted(self, kind_value: str, expected: RelationshipKind) -> None:
        """A valid prerequisite or application relation is accepted and filterable by kind."""
        relation = self._relation_with_kind(kind_value)
        assert relation.relationship.kind == expected
        assert relation.relationship.kind.value == kind_value

        taxonomy = self._taxonomy_with(relation)
        assert taxonomy.get_relations_by_kind(expected) == [relation]

    @pytest.mark.parametrize("bad_kind", ["prerequisit", "Prerequisite", "applications", ""])
    def test_invalid_kind_is_rejected(self, bad_kind: str) -> None:
        """Misspelled or unknown kinds fail at the boundary instead of falling through."""
        with pytest.raises(ValueError):
            self._relation_with_kind(bad_kind)


class TestAttentionTaxonomies:
    """The attention-variant taxonomies are registered, filterable and related on both endpoints."""

    def test_every_attention_taxonomy_is_registered(self) -> None:
        for full_id, taxonomy in ATTENTION_TAXONOMIES.items():
            assert get_equation(taxonomy.identifier) is taxonomy, full_id

    def test_deep_learning_domain_filter_returns_them(self) -> None:
        registered = {tax.domain + "|" + tax.identifier.full_id() for tax in list_equations_by_domain("deep_learning")}
        assert registered == {"deep_learning|" + full_id for full_id in ATTENTION_TAXONOMIES}

    @pytest.mark.parametrize(
        ("source", "target"),
        [
            (ROTARY_POSITION_EMBEDDING, SOFTMAX_ATTENTION),
            (ALIBI_BIAS, RELATIVE_POSITION_BIAS),
            (GROUPED_QUERY_ATTENTION, MULTI_QUERY_ATTENTION),
        ],
    )
    def test_relations_are_reachable_from_both_endpoints(
        self, source: TaxonomyIdentifier, target: TaxonomyIdentifier
    ) -> None:
        assert target in get_related_equations(source)
        assert source in get_related_equations(target)

    def test_relation_kinds_cover_the_attention_family(self) -> None:
        kinds = {
            relation.relationship.kind for relation in list_all_relations() if relation.source.domain == "deep_learning"
        }
        assert kinds == {
            RelationshipKind.PREREQUISITE,
            RelationshipKind.APPLICATION,
            RelationshipKind.SHARED_STRUCTURE,
        }


class TestSourceCodingTaxonomies:
    """The source-coding taxonomies are registered, filterable and related on both endpoints."""

    def test_every_source_coding_taxonomy_is_registered(self) -> None:
        for full_id, taxonomy in SOURCE_CODING_TAXONOMIES.items():
            assert get_equation(taxonomy.identifier) is taxonomy, full_id

    def test_information_theory_domain_filter_returns_them(self) -> None:
        registered = {tax.identifier.full_id() for tax in list_equations_by_domain("information_theory")}
        assert registered == set(SOURCE_CODING_TAXONOMIES)

    @pytest.mark.parametrize(
        ("source", "target"),
        [
            (KRAFT_INEQUALITY, HUFFMAN_CODING),
            (RATE_DISTORTION, SOURCE_CODING),
            (BLAHUT_ARIMOTO, RATE_DISTORTION),
        ],
    )
    def test_relations_are_reachable_from_both_endpoints(
        self, source: TaxonomyIdentifier, target: TaxonomyIdentifier
    ) -> None:
        assert target in get_related_equations(source)
        assert source in get_related_equations(target)

    def test_relation_kinds_cover_the_source_coding_family(self) -> None:
        kinds = {
            relation.relationship.kind
            for relation in list_all_relations()
            if relation.source.domain == "information_theory"
        }
        assert kinds == {
            RelationshipKind.PREREQUISITE,
            RelationshipKind.SHARED_STRUCTURE,
            RelationshipKind.APPLICATION,
        }
