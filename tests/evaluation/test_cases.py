"""Executable evaluation evidence for the equations-history MCP read surface.

The declarative catalog is ``cases.yaml``; this module carries exactly one test per
case id, and the parity tests at the bottom keep the two in lockstep. Every read tool
the server exposes has at least five cases, plus the addressable resources.

Cases are deterministic and offline. They use this repository's committed records,
catalogs and equation registry, or temp directories seeded from them. A case that
would need a running service is marked blocked in the catalog and skipped here with
its recorded reason, never faked.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
from pathlib import Path
from typing import Any

import pytest
import yaml
from mcp.types import CallToolResult, TextContent

import equations_history.equations  # noqa: F401  importing the package registers every topic
import equations_history.mcp_server as server_module
import equations_history.record_bundle as bundle_module
from equations_history import registry
from equations_history.constants import CATALOG_DIR, FULL_RECORDS_DIR, PUBLIC_RECORDS_DIR
from equations_history.formula_catalog import verify_catalog_snapshot
from equations_history.mcp_server import build_server
from equations_history.record_bundle import build_bundle, read_reviews

pytestmark = pytest.mark.evaluation

CASES_PATH = Path(__file__).with_name("cases.yaml")
READ_TOOL_NAMES = (
    "list_topics",
    "list_equations",
    "get_equation",
    "list_formula_records",
    "get_formula_record",
    "get_record_bundle",
    "get_record_crosswalk",
    "get_narrative_chunk",
    "get_catalog_manifest",
)
OWNED_TOOLS = (*READ_TOOL_NAMES, "resources")
EXPECTED_STATUSES = frozenset({"success", "error", "blocked"})
RESOURCE_URIS = {"equations://topics", "records://index", "records://reviews"}
RESOURCE_TEMPLATES = {
    "equations://equation/{topic}/{name}",
    "records://formula/{record_id}/bundle",
    "records://formula/{record_id}/crosswalk",
    "records://formula/{record_id}/narrative",
    "records://manifest/{catalog}",
}


# ============================================================================
# Catalog
# ============================================================================


def _catalog() -> dict[str, Any]:
    document = yaml.safe_load(CASES_PATH.read_text(encoding="utf-8"))
    assert isinstance(document, dict), "cases.yaml must be a mapping"
    return document


def _cases() -> list[dict[str, Any]]:
    cases = _catalog().get("cases")
    assert isinstance(cases, list), "cases.yaml must declare a cases list"
    return cases


def _case(case_id: str) -> dict[str, Any]:
    matches = [case for case in _cases() if case["id"] == case_id]
    assert len(matches) == 1, f"{case_id}: expected exactly one catalog entry, found {len(matches)}"
    return matches[0]


def _blocked_reason(case_id: str) -> str:
    case = _case(case_id)
    assert case["expected_status"] == "blocked", f"{case_id}: expected a blocked case"
    reason = case["expected"].get("reason")
    assert isinstance(reason, str) and reason, f"{case_id}: a blocked case must record its reason"
    return reason


# ============================================================================
# Fixtures and helpers (mirroring tests/unit/test_mcp_server.py)
# ============================================================================


@pytest.fixture(scope="module")
def mcp() -> Any:
    return build_server()


def _call(mcp: Any, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    result = asyncio.run(mcp.call_tool(name, arguments))
    assert isinstance(result, CallToolResult), f"{name} did not return a tool result: {result!r}"
    assert result.content, f"{name} returned no content"
    block = result.content[0]
    assert isinstance(block, TextContent), f"{name} returned non-text content: {block!r}"
    payload = json.loads(block.text)
    assert isinstance(payload, dict), f"{name} did not return a JSON object"
    return payload


def _resource(mcp: Any, uri: str) -> Any:
    contents = asyncio.run(mcp.read_resource(uri))
    assert len(contents) == 1, f"{uri}: expected one resource payload, got {len(contents)}"
    return contents[0]


def _record(record_id: str = "michaelis-menten", directory: Path = PUBLIC_RECORDS_DIR) -> dict[str, Any]:
    record = json.loads((directory / f"{record_id}.json").read_text(encoding="utf-8"))
    assert isinstance(record, dict)
    return record


def _write(directory: Path, name: str, document: Any) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    text = document if isinstance(document, str) else json.dumps(document, indent=2) + "\n"
    path.write_text(text, encoding="utf-8")
    return path


def _tree_digest(root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            digest.update(path.relative_to(root).as_posix().encode("utf-8"))
            digest.update(path.read_bytes())
    return digest.hexdigest()


def _catalog_names() -> list[str]:
    names = sorted(path.name.removesuffix(".manifest.json") for path in CATALOG_DIR.glob("*.manifest.json"))
    assert names, "no committed catalog manifest to evaluate"
    return names


# ============================================================================
# list_topics
# ============================================================================


def test_case_list_topics_envelope_shape(mcp: Any) -> None:
    reply = _call(mcp, "list_topics", {})

    assert reply["contract"] == "fleet.read-envelope"
    assert reply["version"] == "1.0"
    assert reply["source"] == "equations-history"
    assert reply["view"] == "list_topics"
    assert "error" not in reply
    topics = reply["data"]["topics"]
    assert isinstance(topics, list) and topics


def test_case_list_topics_includes_registered_topics(mcp: Any) -> None:
    topics = set(_call(mcp, "list_topics", {})["data"]["topics"])

    assert {"autoencoders", "bert", "biochemistry", "quantum"} <= topics


def test_case_list_topics_matches_registry(mcp: Any) -> None:
    assert _call(mcp, "list_topics", {})["data"]["topics"] == registry.topics()


def test_case_list_topics_is_deterministic(mcp: Any) -> None:
    assert _call(mcp, "list_topics", {}) == _call(mcp, "list_topics", {})


def test_case_list_topics_is_read_only(mcp: Any) -> None:
    roots = (PUBLIC_RECORDS_DIR, FULL_RECORDS_DIR, CATALOG_DIR)
    before = {root: _tree_digest(root) for root in roots}
    calls = (
        ("list_topics", {}),
        ("list_equations", {"topic": "autoencoders"}),
        ("get_equation", {"topic": "autoencoders", "name": "deterministic_encoder"}),
        ("list_formula_records", {}),
        ("get_formula_record", {"record_id": "michaelis-menten"}),
        ("get_record_bundle", {"record_id": "michaelis-menten"}),
        ("get_record_crosswalk", {"record_id": "michaelis-menten"}),
        ("get_narrative_chunk", {"record_id": "michaelis-menten"}),
        ("get_catalog_manifest", {"catalog": "biochemistry"}),
    )
    for name, arguments in calls:
        _call(mcp, name, arguments)
    for uri in ("equations://topics", "records://index", "records://reviews", "records://manifest/biochemistry"):
        _resource(mcp, uri)

    assert {root: _tree_digest(root) for root in roots} == before


# ============================================================================
# list_equations
# ============================================================================


def test_case_list_equations_known_topic(mcp: Any) -> None:
    reply = _call(mcp, "list_equations", {"topic": "autoencoders"})

    assert reply["view"] == "list_equations"
    data = reply["data"]
    assert data["topic"] == "autoencoders"
    assert data["equations"]
    for item in data["equations"]:
        assert {"name", "title", "description"} <= set(item)
        assert item["name"] and item["title"] and item["description"]


def test_case_list_equations_every_topic_resolves(mcp: Any) -> None:
    for topic in registry.topics():
        reply = _call(mcp, "list_equations", {"topic": topic})
        assert "error" not in reply, topic
        assert reply["data"]["topic"] == topic
        assert reply["data"]["equations"], topic


def test_case_list_equations_unknown_topic_is_envelope_error(mcp: Any) -> None:
    reply = _call(mcp, "list_equations", {"topic": "no-such-topic"})

    assert reply["view"] == "list_equations"
    assert "unknown topic" in reply["error"]
    assert "data" not in reply


def test_case_list_equations_names_and_descriptions_match_registry(mcp: Any) -> None:
    data = _call(mcp, "list_equations", {"topic": "bert"})["data"]
    listed = {item["name"]: item for item in data["equations"]}

    assert set(listed) == set(registry.names("bert"))
    for name, item in listed.items():
        equation = registry.get("bert", name)
        assert item["title"] == equation.name
        assert item["description"] == equation.description


def test_case_list_equations_is_deterministic(mcp: Any) -> None:
    assert _call(mcp, "list_equations", {"topic": "diffusion"}) == _call(mcp, "list_equations", {"topic": "diffusion"})


# ============================================================================
# get_equation
# ============================================================================


def test_case_get_equation_returns_full_record(mcp: Any) -> None:
    reply = _call(mcp, "get_equation", {"topic": "autoencoders", "name": "deterministic_encoder"})

    assert reply["view"] == "get_equation"
    data = reply["data"]
    assert data["topic"] == "autoencoders"
    assert data["name"] == "deterministic_encoder"
    assert {"title", "latex", "description", "history", "citations", "concepts"} <= set(data)
    assert data["latex"]
    assert isinstance(data["citations"], list)


def test_case_get_equation_every_registered_equation_resolves(mcp: Any) -> None:
    for topic in registry.topics():
        for name in registry.names(topic):
            reply = _call(mcp, "get_equation", {"topic": topic, "name": name})
            assert "error" not in reply, (topic, name)
            assert reply["data"]["topic"] == topic
            assert reply["data"]["name"] == name


def test_case_get_equation_unknown_topic_is_envelope_error(mcp: Any) -> None:
    reply = _call(mcp, "get_equation", {"topic": "no-such-topic", "name": "deterministic_encoder"})

    assert reply["view"] == "get_equation"
    assert "unknown equation" in reply["error"]
    assert "data" not in reply


def test_case_get_equation_unknown_name_is_envelope_error(mcp: Any) -> None:
    reply = _call(mcp, "get_equation", {"topic": "autoencoders", "name": "no-such-equation"})

    assert reply["view"] == "get_equation"
    assert "unknown equation" in reply["error"]
    assert "data" not in reply


def test_case_get_equation_matches_registry_metadata(mcp: Any) -> None:
    data = _call(mcp, "get_equation", {"topic": "quantum", "name": "hadamard_unitary"})["data"]
    equation = registry.get("quantum", "hadamard_unitary")

    assert data["title"] == equation.name
    assert data["latex"] == equation.latex
    assert data["history"] == equation.history
    assert data["citations"] == equation.citations
    assert data["concepts"] == equation.concepts


# ============================================================================
# list_formula_records
# ============================================================================


def test_case_list_formula_records_lists_committed_records(mcp: Any) -> None:
    reply = _call(mcp, "list_formula_records", {})

    assert reply["view"] == "list_formula_records"
    assert {"michaelis-menten", "specificity"} <= set(reply["data"]["records"])


def test_case_list_formula_records_envelope_shape(mcp: Any) -> None:
    reply = _call(mcp, "list_formula_records", {})

    assert reply["contract"] == "fleet.read-envelope"
    assert reply["version"] == "1.0"
    assert reply["source"] == "equations-history"
    assert isinstance(reply["data"]["records"], list)
    assert "error" not in reply


def test_case_list_formula_records_ids_are_stable_slugs(mcp: Any) -> None:
    records = _call(mcp, "list_formula_records", {})["data"]["records"]

    assert all(server_module.RECORD_ID_RE.match(record_id) for record_id in records)
    assert {"michaelis-menten", "specificity"} <= set(records)


def test_case_list_formula_records_skips_non_records_in_temp_dirs(
    mcp: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    public = tmp_path / "formula-records"
    full = tmp_path / "formula-records-full"
    public.mkdir()
    full.mkdir()
    _write(public, "michaelis-menten.json", _record())
    _write(public, "notes.json", {"note": "no core block"})
    _write(public, "broken.json", "{not json")
    _write(public, "michaelis-menten.ext.json", {})
    _write(full, "specificity.json", _record("specificity", FULL_RECORDS_DIR))
    monkeypatch.setattr(server_module, "FORMULA_RECORDS_DIR", public)
    monkeypatch.setattr(server_module, "FULL_RECORDS_DIR", full)

    records = _call(mcp, "list_formula_records", {})["data"]["records"]

    assert records == ["michaelis-menten", "specificity"]


def test_case_list_formula_records_empty_when_absent(mcp: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(server_module, "FORMULA_RECORDS_DIR", tmp_path / "absent-public")
    monkeypatch.setattr(server_module, "FULL_RECORDS_DIR", tmp_path / "absent-full")

    assert _call(mcp, "list_formula_records", {})["data"]["records"] == []


def test_case_list_formula_records_is_deterministic(mcp: Any) -> None:
    assert _call(mcp, "list_formula_records", {}) == _call(mcp, "list_formula_records", {})


# ============================================================================
# get_formula_record
# ============================================================================


def test_case_get_formula_record_prefers_the_full_record(mcp: Any) -> None:
    reply = _call(mcp, "get_formula_record", {"record_id": "michaelis-menten"})

    assert reply["view"] == "get_formula_record"
    data = reply["data"]
    assert data["provenance_complete"] is True
    assert data["validation_errors"] == []
    assert data["record"]["provenance"]["code"]["file"] == "templates/biochemistry/src/model.py"


def test_case_get_formula_record_falls_back_to_the_public_view(
    mcp: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    public = tmp_path / "formula-records"
    full = tmp_path / "formula-records-full"
    public.mkdir()
    full.mkdir()
    _write(public, "michaelis-menten.json", _record())
    monkeypatch.setattr(server_module, "FORMULA_RECORDS_DIR", public)
    monkeypatch.setattr(server_module, "FULL_RECORDS_DIR", full)

    data = _call(mcp, "get_formula_record", {"record_id": "michaelis-menten"})["data"]

    assert data["provenance_complete"] is False
    assert data["record"]["provenance"]["code"] == {"repo": "math-trace"}
    assert any("'file' is a required property" in problem for problem in data["validation_errors"])


def test_case_get_formula_record_reports_validation_errors(
    mcp: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    public = tmp_path / "formula-records"
    full = tmp_path / "formula-records-full"
    public.mkdir()
    full.mkdir()
    _write(public, "broken-record.json", {"id": "broken-record", "core": {}})
    monkeypatch.setattr(server_module, "FORMULA_RECORDS_DIR", public)
    monkeypatch.setattr(server_module, "FULL_RECORDS_DIR", full)

    data = _call(mcp, "get_formula_record", {"record_id": "broken-record"})["data"]

    assert data["validation_errors"]


def test_case_get_formula_record_rejects_an_invalid_id(mcp: Any) -> None:
    reply = _call(mcp, "get_formula_record", {"record_id": "Not A Slug"})

    assert reply["view"] == "get_formula_record"
    assert "invalid formula record id" in reply["error"]
    assert "data" not in reply


def test_case_get_formula_record_reports_an_unknown_id(mcp: Any) -> None:
    reply = _call(mcp, "get_formula_record", {"record_id": "no-such-record"})

    assert reply["view"] == "get_formula_record"
    assert "unknown formula record" in reply["error"]
    assert "data" not in reply


def test_case_get_formula_record_reports_unreadable_json(
    mcp: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    public = tmp_path / "formula-records"
    full = tmp_path / "formula-records-full"
    public.mkdir()
    full.mkdir()
    _write(public, "bad-record.json", "{not json")
    monkeypatch.setattr(server_module, "FORMULA_RECORDS_DIR", public)
    monkeypatch.setattr(server_module, "FULL_RECORDS_DIR", full)

    reply = _call(mcp, "get_formula_record", {"record_id": "bad-record"})

    assert reply["view"] == "get_formula_record"
    assert "cannot read formula record" in reply["error"]
    assert "data" not in reply


# ============================================================================
# get_record_bundle
# ============================================================================


def test_case_get_record_bundle_joins_record_identity_and_review(mcp: Any) -> None:
    data = _call(mcp, "get_record_bundle", {"record_id": "michaelis-menten"})["data"]

    assert data["schema_version"] == "1.0"
    assert data["record_id"] == "michaelis-menten"
    assert re.fullmatch(r"[0-9a-f]{64}", data["record_sha256"])
    assert set(data["identity"]) == {
        "record_id",
        "slug",
        "expr_hash",
        "math_trace_id",
        "rag_record_key",
        "knowledge_id",
        "stacks_tag",
    }
    assert data["review"]["current"] is True
    assert data["narrative_text"].startswith("[formula ")


def test_case_get_record_bundle_rejects_an_invalid_id(mcp: Any) -> None:
    reply = _call(mcp, "get_record_bundle", {"record_id": "Not A Slug"})

    assert reply["view"] == "get_record_bundle"
    assert "invalid formula record id" in reply["error"]
    assert "data" not in reply


def test_case_get_record_bundle_reports_an_unknown_record(mcp: Any) -> None:
    reply = _call(mcp, "get_record_bundle", {"record_id": "no-such-record"})

    assert reply["view"] == "get_record_bundle"
    assert "unknown formula record" in reply["error"]
    assert "data" not in reply


def test_case_get_record_bundle_refuses_a_record_that_fails_its_contract(
    mcp: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    public = tmp_path / "formula-records"
    full = tmp_path / "formula-records-full"
    public.mkdir()
    full.mkdir()
    _write(full, "broken-record.json", {"id": "broken-record", "core": {}})
    monkeypatch.setattr(bundle_module, "FULL_RECORDS_DIR", full)
    monkeypatch.setattr(bundle_module, "PUBLIC_RECORDS_DIR", public)

    reply = _call(mcp, "get_record_bundle", {"record_id": "broken-record"})

    assert reply["view"] == "get_record_bundle"
    assert "broken-record" in reply["error"]
    assert "data" not in reply


def test_case_get_record_bundle_refuses_a_malformed_extension(
    mcp: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    public = tmp_path / "formula-records"
    full = tmp_path / "formula-records-full"
    public.mkdir()
    full.mkdir()
    _write(full, "michaelis-menten.json", _record("michaelis-menten", FULL_RECORDS_DIR))
    _write(full, "michaelis-menten.ext.json", {"record_id": "michaelis-menten", "record_sha256": "not-a-digest"})
    monkeypatch.setattr(bundle_module, "FULL_RECORDS_DIR", full)
    monkeypatch.setattr(bundle_module, "PUBLIC_RECORDS_DIR", public)

    reply = _call(mcp, "get_record_bundle", {"record_id": "michaelis-menten"})

    assert reply["view"] == "get_record_bundle"
    assert "ext.json" in reply["error"]
    assert "data" not in reply


def test_case_get_record_bundle_is_deterministic(mcp: Any) -> None:
    first = _call(mcp, "get_record_bundle", {"record_id": "specificity"})
    second = _call(mcp, "get_record_bundle", {"record_id": "specificity"})

    assert first == second


# ============================================================================
# get_record_crosswalk
# ============================================================================


def test_case_get_record_crosswalk_derives_stable_ids(mcp: Any) -> None:
    data = _call(mcp, "get_record_crosswalk", {"record_id": "michaelis-menten"})["data"]

    assert data["record_id"] == "michaelis-menten"
    assert data["slug"] == "michaelis-menten"
    assert data["math_trace_id"] == "math-trace/michaelis_menten"
    assert data["rag_record_key"] == "slug:michaelis-menten"
    assert data["knowledge_id"] == "formula-michaelis-menten"
    assert data["stacks_tag"] is None


def test_case_get_record_crosswalk_matches_the_bundle_identity(mcp: Any) -> None:
    data = _call(mcp, "get_record_crosswalk", {"record_id": "specificity"})["data"]
    identity = build_bundle("specificity")["identity"]

    assert data == {**identity, "record_id": "specificity"}


def test_case_get_record_crosswalk_rejects_an_invalid_id(mcp: Any) -> None:
    reply = _call(mcp, "get_record_crosswalk", {"record_id": "../etc/passwd"})

    assert reply["view"] == "get_record_crosswalk"
    assert "invalid formula record id" in reply["error"]
    assert "data" not in reply


def test_case_get_record_crosswalk_reports_an_unknown_record(mcp: Any) -> None:
    reply = _call(mcp, "get_record_crosswalk", {"record_id": "no-such-record"})

    assert reply["view"] == "get_record_crosswalk"
    assert "unknown formula record" in reply["error"]
    assert "data" not in reply


def test_case_get_record_crosswalk_carries_extension_ids(
    mcp: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    public = tmp_path / "formula-records"
    full = tmp_path / "formula-records-full"
    public.mkdir()
    full.mkdir()
    expr_hash = "sha256:" + "b" * 64
    _write(full, "michaelis-menten.json", _record("michaelis-menten", FULL_RECORDS_DIR))
    _write(
        full,
        "michaelis-menten.ext.json",
        {
            "record_id": "michaelis-menten",
            "record_sha256": "a" * 64,
            "math_trace_id": "math-trace/from-extension",
            "expr_hash": expr_hash,
        },
    )
    monkeypatch.setattr(bundle_module, "FULL_RECORDS_DIR", full)
    monkeypatch.setattr(bundle_module, "PUBLIC_RECORDS_DIR", public)

    data = _call(mcp, "get_record_crosswalk", {"record_id": "michaelis-menten"})["data"]

    assert data["expr_hash"] == expr_hash
    assert data["math_trace_id"] == "math-trace/from-extension"
    assert data["rag_record_key"] == expr_hash


# ============================================================================
# get_narrative_chunk
# ============================================================================


def test_case_get_narrative_chunk_carries_identity_and_text(mcp: Any) -> None:
    data = _call(mcp, "get_narrative_chunk", {"record_id": "michaelis-menten"})["data"]

    assert data["record_id"] == "michaelis-menten"
    assert data["record_key"] == "slug:michaelis-menten"
    assert re.fullmatch(r"[0-9a-f]{64}", data["record_digest"])
    assert data["text"].startswith("[formula slug:michaelis-menten]")
    assert "Equation: " in data["text"]


def test_case_get_narrative_chunk_digest_matches_the_bundle(mcp: Any) -> None:
    data = _call(mcp, "get_narrative_chunk", {"record_id": "specificity"})["data"]

    assert data["record_digest"] == build_bundle("specificity")["record_sha256"]


def test_case_get_narrative_chunk_includes_narrative_context(mcp: Any) -> None:
    text = _call(mcp, "get_narrative_chunk", {"record_id": "michaelis-menten"})["data"]["text"]

    for line in ("Location: ", "Concepts: ", "Context: ", "Citations: "):
        assert line in text, line


def test_case_get_narrative_chunk_rejects_an_invalid_id(mcp: Any) -> None:
    reply = _call(mcp, "get_narrative_chunk", {"record_id": "Not A Slug"})

    assert reply["view"] == "get_narrative_chunk"
    assert "invalid formula record id" in reply["error"]
    assert "data" not in reply


def test_case_get_narrative_chunk_reports_an_unknown_record(mcp: Any) -> None:
    reply = _call(mcp, "get_narrative_chunk", {"record_id": "no-such-record"})

    assert reply["view"] == "get_narrative_chunk"
    assert "unknown formula record" in reply["error"]
    assert "data" not in reply


# ============================================================================
# get_catalog_manifest
# ============================================================================


def test_case_get_catalog_manifest_returns_a_pinned_snapshot(mcp: Any) -> None:
    reply = _call(mcp, "get_catalog_manifest", {"catalog": "biochemistry"})

    assert reply["view"] == "get_catalog_manifest"
    assert reply["data"]["catalog"] == "biochemistry"
    manifest = reply["data"]["manifest"]
    assert manifest["source"]
    assert manifest["source_commit"]
    assert re.fullmatch(r"[0-9a-f]{64}", manifest["sha256"])


def test_case_get_catalog_manifest_every_committed_catalog_resolves(mcp: Any) -> None:
    for catalog in _catalog_names():
        reply = _call(mcp, "get_catalog_manifest", {"catalog": catalog})
        assert "error" not in reply, catalog
        assert reply["data"]["catalog"] == catalog
        assert isinstance(reply["data"]["manifest"], dict)


def test_case_get_catalog_manifest_matches_the_catalog_bytes(mcp: Any) -> None:
    for catalog in _catalog_names():
        manifest = _call(mcp, "get_catalog_manifest", {"catalog": catalog})["data"]["manifest"]
        snapshot = CATALOG_DIR / f"{catalog}.json"
        assert hashlib.sha256(snapshot.read_bytes()).hexdigest() == manifest["sha256"], catalog
        assert verify_catalog_snapshot(snapshot, CATALOG_DIR / f"{catalog}.manifest.json") == manifest


def test_case_get_catalog_manifest_rejects_an_invalid_name(mcp: Any) -> None:
    reply = _call(mcp, "get_catalog_manifest", {"catalog": "../secret"})

    assert reply["view"] == "get_catalog_manifest"
    assert "invalid catalog name" in reply["error"]
    assert "data" not in reply


def test_case_get_catalog_manifest_reports_an_unknown_catalog(mcp: Any) -> None:
    reply = _call(mcp, "get_catalog_manifest", {"catalog": "no-such-catalog"})

    assert reply["view"] == "get_catalog_manifest"
    assert "unknown catalog" in reply["error"]
    assert "data" not in reply


def test_case_get_catalog_manifest_reports_a_malformed_manifest(
    mcp: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    catalogs = tmp_path / "catalogs"
    catalogs.mkdir()
    _write(catalogs, "broken.manifest.json", "{not json")
    monkeypatch.setattr(server_module, "CATALOG_DIR", catalogs)

    reply = _call(mcp, "get_catalog_manifest", {"catalog": "broken"})

    assert reply["view"] == "get_catalog_manifest"
    assert "cannot read manifest" in reply["error"]
    assert "data" not in reply


# ============================================================================
# Resources
# ============================================================================


def test_case_resource_topics_matches_the_tool(mcp: Any) -> None:
    item = _resource(mcp, "equations://topics")

    assert item.mime_type == "application/json"
    assert json.loads(item.content) == _call(mcp, "list_topics", {})


def test_case_resource_records_index_matches_the_tool(mcp: Any) -> None:
    item = _resource(mcp, "records://index")

    assert item.mime_type == "application/json"
    assert json.loads(item.content) == _call(mcp, "list_formula_records", {})


def test_case_resource_reviews_envelope(mcp: Any) -> None:
    payload = json.loads(_resource(mcp, "records://reviews").content)

    assert payload["contract"] == "fleet.read-envelope"
    assert payload["view"] == "reviews"
    assert payload["data"] == read_reviews()


def test_case_resource_equation_template_matches_the_tool(mcp: Any) -> None:
    item = _resource(mcp, "equations://equation/autoencoders/deterministic_encoder")

    assert item.mime_type == "application/json"
    assert json.loads(item.content) == _call(
        mcp, "get_equation", {"topic": "autoencoders", "name": "deterministic_encoder"}
    )


def test_case_resource_bundle_template_matches_the_tool(mcp: Any) -> None:
    item = _resource(mcp, "records://formula/michaelis-menten/bundle")

    assert item.mime_type == "application/json"
    assert json.loads(item.content) == _call(mcp, "get_record_bundle", {"record_id": "michaelis-menten"})


def test_case_resource_crosswalk_template_matches_the_tool(mcp: Any) -> None:
    item = _resource(mcp, "records://formula/michaelis-menten/crosswalk")

    assert item.mime_type == "application/json"
    assert json.loads(item.content) == _call(mcp, "get_record_crosswalk", {"record_id": "michaelis-menten"})


def test_case_resource_narrative_is_plain_text(mcp: Any) -> None:
    item = _resource(mcp, "records://formula/michaelis-menten/narrative")

    assert item.mime_type == "text/plain"
    assert item.content.startswith("[formula ")
    assert "Equation: " in item.content
    with pytest.raises(json.JSONDecodeError):
        json.loads(item.content)


def test_case_resource_narrative_error_stays_machine_readable(mcp: Any) -> None:
    item = _resource(mcp, "records://formula/no-such-record/narrative")
    payload = json.loads(item.content)

    assert item.mime_type == "text/plain"
    assert payload["view"] == "get_narrative_chunk"
    assert "unknown formula record" in payload["error"]


def test_case_resource_manifest_template_matches_the_tool(mcp: Any) -> None:
    item = _resource(mcp, "records://manifest/biochemistry")

    assert item.mime_type == "application/json"
    assert json.loads(item.content) == _call(mcp, "get_catalog_manifest", {"catalog": "biochemistry"})


def test_case_resource_surface_is_complete_and_read_only(mcp: Any) -> None:
    tools = asyncio.run(mcp.list_tools())
    resources = asyncio.run(mcp.list_resources())
    templates = asyncio.run(mcp.list_resource_templates())

    assert {tool.name for tool in tools} == set(READ_TOOL_NAMES)
    for tool in tools:
        assert tool.annotations is not None and tool.annotations.read_only_hint is True, tool.name
    assert {str(resource.uri) for resource in resources} == RESOURCE_URIS
    assert {template.uri_template for template in templates} == RESOURCE_TEMPLATES


def test_case_resource_http_transport_is_blocked() -> None:
    pytest.skip(_blocked_reason("resource-http-transport-is-blocked"))


# ============================================================================
# Catalog invariants: the declaration and the executable cases stay in lockstep
# ============================================================================


def _implemented_case_ids() -> set[str]:
    prefix = "test_case_"
    return {name[len(prefix) :] for name, value in globals().items() if name.startswith(prefix) and callable(value)}


def test_every_catalog_case_has_exactly_one_implementation() -> None:
    declared = {case["id"].replace("-", "_") for case in _cases()}
    implemented = _implemented_case_ids()

    assert declared == implemented, (
        f"declared without a test: {sorted(declared - implemented)}; "
        f"test without a declared case: {sorted(implemented - declared)}"
    )


def test_catalog_case_ids_are_unique_and_cover_the_owned_tools() -> None:
    ids = [case["id"] for case in _cases()]

    assert len(ids) == len(set(ids))
    assert {case["tool"] for case in _cases()} == set(OWNED_TOOLS)


def test_every_owned_tool_declares_at_least_five_cases() -> None:
    counts = dict.fromkeys(OWNED_TOOLS, 0)
    for case in _cases():
        counts[case["tool"]] += 1

    assert counts == {tool: count for tool, count in counts.items() if count >= 5}, counts


def test_every_case_carries_the_central_evidence_fields() -> None:
    for case in _cases():
        assert case["tool"] in OWNED_TOOLS, case["id"]
        assert isinstance(case["description"], str) and case["description"].strip(), case["id"]
        assert isinstance(case["input"], dict), case["id"]
        assert isinstance(case["expected"], dict) and case["expected"], case["id"]
        assert case["expected_status"] in EXPECTED_STATUSES, case["id"]
        assert isinstance(case["rationale"], str) and case["rationale"].strip(), case["id"]


def test_blocked_cases_record_a_reason_instead_of_a_result() -> None:
    blocked = [case for case in _cases() if case["expected_status"] == "blocked"]

    assert blocked, "a service-bound surface always has at least one blocked case"
    for case in blocked:
        reason = case["expected"].get("reason")
        assert isinstance(reason, str) and reason.strip(), case["id"]
