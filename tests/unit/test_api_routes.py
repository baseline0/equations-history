"""Every registered topic is reachable over HTTP, and the routes agree with the registry."""

import pytest
from fastapi.testclient import TestClient

from equations_history import registry
from equations_history.api import API_ROUTES, app

client = TestClient(app)


def test_every_registered_topic_has_a_route() -> None:
    assert set(API_ROUTES) == set(registry.topics())


@pytest.mark.parametrize("topic", sorted(API_ROUTES))
def test_list_route_returns_exactly_the_registry_equations(topic: str) -> None:
    route = API_ROUTES[topic]

    response = client.get(f"/api/equations/{route.segment}")

    assert response.status_code == 200
    assert list(response.json()) == registry.names(topic)


@pytest.mark.parametrize("topic", sorted(API_ROUTES))
def test_single_equation_route_returns_the_named_equation(topic: str) -> None:
    route = API_ROUTES[topic]
    name = registry.names(topic)[0]

    response = client.get(f"/api/equations/{route.segment}/{name}")

    assert response.status_code == 200
    assert response.json()["name"] == registry.get(topic, name).name


def test_an_unknown_equation_is_a_404() -> None:
    response = client.get("/api/equations/quantum/no_such_equation")

    assert response.status_code == 404


def test_a_catalog_equation_reports_its_math_trace_source() -> None:
    body = client.get("/api/equations/biochemistry/michaelis_menten").json()

    assert body["source"] == "templates/biochemistry/src/model.py:32"


def test_the_response_carries_the_year_placeholder() -> None:
    body = client.get("/api/equations/biochemistry/michaelis_menten").json()

    assert "year" in body
    assert body["year"] is None


@pytest.mark.parametrize(
    ("topic", "key", "year"),
    [
        ("entropy", "entropy", 1948),
        ("autoencoder", "vae_elbo", 2013),
        ("bert", "scaled_dot_product_attention", 2017),
        ("bert", "masked_language_modeling_loss", 2018),
    ],
)
def test_timeline_milestones_report_the_same_year_in_list_and_detail(topic: str, key: str, year: int) -> None:
    url = f"/api/equations/{topic}"

    assert client.get(url).json()[key]["year"] == year
    assert client.get(f"{url}/{key}").json()["year"] == year


def test_the_attention_taxonomy_is_served() -> None:
    """A registered attention taxonomy is reachable and lists its related equations."""
    response = client.get("/api/taxonomy/deep_learning/attention/rotary_position_embedding")

    assert response.status_code == 200
    body = response.json()
    assert body["domain"] == "deep_learning"
    assert any(related["target_name"] == "softmax_attention" for related in body["related_equations"])


def test_the_source_coding_taxonomy_is_served() -> None:
    """A registered source-coding taxonomy is reachable and lists its related equations."""
    response = client.get("/api/taxonomy/information_theory/source_coding/kraft_inequality")

    assert response.status_code == 200
    body = response.json()
    assert body["domain"] == "information_theory"
    assert any(related["target_name"] == "huffman_coding" for related in body["related_equations"])


def test_an_unknown_taxonomy_is_a_404() -> None:
    response = client.get("/api/taxonomy/deep_learning/attention/no_such_equation")

    assert response.status_code == 404
