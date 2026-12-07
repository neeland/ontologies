"""Unit tests: each one states a fact the lessons rely on. None calls a language model or
downloads data."""

from __future__ import annotations

import sqlite3
import subprocess
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from ontologies import findings
from ontologies.benchmarks import reconcile
from ontologies.llm import bird, kgqa, mapping
from ontologies.llm.client import query_text
from ontologies.models import gnn, kge
from ontologies.ontology import graph, logic
from ontologies.ontology.schema import Ontology

ROOT = Path(__file__).resolve().parent.parent
TODAY = date(2026, 1, 1)
ONTOLOGY = """
[types.Owner]
props = { owner_id = "string", name = "string" }
key = ["owner_id"]
[types.Pet]
props = { pet_id = "string", born = "date", died = "date", kind = "string" }
key = ["pet_id"]
[links.owned_by]
from = "Pet"
to = "Owner"
cardinality = "one"
required = true
[rules.old]
datalog = "old(p) :- Pet(p), p.born <= today - 3650d."
[constraints.dies_after_birth]
severity = "block"
datalog = "violation(p) :- Pet(p), p.died < p.born."
[cq.Q1]
question = "Which pets does each owner have?"
path = ["Owner", "<owned_by", "Pet"]
"""
MAPPINGS = """
[mappings.pets]
source = "{{table:pets}}"
row_key = ["id"]
links = [{ link = "owned_by", from = "pet", to = "owner" }]
[mappings.pets.bind.pet]
type = "Pet"
key = { pet_id = { field = "id", transform = ["upper"] } }
props = { born = "born", died = "died", kind = "kind" }
missing = "create"
[mappings.pets.bind.owner]
type = "Owner"
key = { owner_id = "owner" }
missing = "report"
[mappings.owners]
source = "{{table:owners}}"
row_key = ["id"]
[mappings.owners.bind.owner]
type = "Owner"
key = { owner_id = "id" }
props = { name = "name" }
missing = "create"
"""
TABLES = {
    "owners": pd.DataFrame({"id": ["o1"], "name": ["Ada"]}),
    "pets": pd.DataFrame(
        {
            "id": ["p1", "p2", "p2", None],
            "owner": ["o1", "o9", "o9", "o1"],
            "kind": ["cat"] * 4,
            "born": ["2010-01-01", "2024-01-01", "2024-01-01", "2020-01-01"],
            "died": [None, "2023-01-01", "2023-01-01", None],
            "colour": ["x"] * 4,
        }
    ),
}


@pytest.fixture
def loaded():
    onto = Ontology.parse(ONTOLOGY)
    return onto, graph.load(MAPPINGS, TABLES, onto)


# --- The ontology as a type system ------------------------------------------------------------
def test_a_sound_definition_has_no_problems_and_a_broken_one_names_them():
    assert Ontology.parse(ONTOLOGY).validate() == []
    broken = Ontology.parse(
        ONTOLOGY.replace('to = "Owner"', 'to = "Person"').replace('"<owned_by"', '"owned_by>"')
    )
    problems = " ".join(broken.validate())
    assert "Person is not a defined type" in problems and "question Q1" in problems


def test_a_path_must_leave_the_type_it_is_on():
    onto = Ontology.parse(ONTOLOGY)
    assert onto.check_path(["Pet", "owned_by>", "Owner"]) == []
    assert onto.check_path(["Owner", "owned_by>", "Pet"])  # the link leaves Pet, not Owner


# --- Loading tables through mappings: the migration audit -------------------------------------
def test_load_reports_every_row_it_could_not_place(loaded):
    onto, g = loaded
    assert set(g.of_type("Pet")) == {
        ("Pet", ("P1",)),
        ("Pet", ("P2",)),
    }  # key upper-cased, duplicate merged
    assert len(g.rejected) == 1  # the pet with no id
    assert {o["missing"] for o in g.orphans} == {("Owner", ("o9",))}  # an owner nobody created
    assert g.links == {("owned_by", ("Pet", ("P1",)), ("Owner", ("o1",)))}
    audit = graph.reconcile(g, MAPPINGS, TABLES, onto).set_index("mapping")
    assert audit.loc["pets", ["rows_in", "objects_out", "rejected", "duplicates"]].tolist() == [
        4,
        2,
        1,
        1,
    ]
    assert audit.loc["pets", "left_out"] == "colour" and not audit.loc["pets", "complete"]
    assert audit.loc["owners", "complete"]
    assert graph.cardinality_breaks(g, onto) == [
        "('Pet', ('P2',)) has no owned_by link, one is required"
    ]
    assert len(g.walk(["Owner", "<owned_by", "Pet"], onto)) == 1


# --- Rules, constraints and guarded edits -----------------------------------------------------
def test_rules_and_constraints_select_the_right_objects(loaded):
    onto, g = loaded
    assert logic.evaluate(onto.rules["old"], g, TODAY) == [("Pet", ("P1",))]
    assert logic.evaluate(onto.constraints["dies_after_birth"], g, TODAY) == [("Pet", ("P2",))]
    with pytest.raises(logic.Unsupported):
        logic.parse("bad(p) :- Pet(p), Owner(o).")


def test_an_edit_is_applied_only_if_the_ontology_allows_it(loaded):
    onto, g = loaded
    key = ("Pet", ("P1",))
    assert logic.apply_action(g, onto, key, {"kind": "dog"}, TODAY)["applied"]
    blocked = logic.apply_action(g, onto, key, {"died": "2000-01-01"}, TODAY)
    assert not blocked["applied"] and "dies_after_birth" in blocked["reason"]
    assert g.objects[key]["died"] is None  # a refused edit changes nothing
    assert "no property" in logic.apply_action(g, onto, key, {"weight": 3}, TODAY)["reason"]
    assert {t["name"] for t in logic.tools(onto)} >= {"get_Pet", "edit_Pet", "follow_owned_by"}


# --- Graph models -----------------------------------------------------------------------------
def test_normalised_adjacency_is_symmetric_with_self_loops():
    A = gnn.normalised_adjacency(np.array([[0, 1], [1, 0], [1, 2]]), 3).to_dense()
    assert np.allclose(A, A.T) and np.allclose(A[0, 0], 1 / 2) and np.allclose(A[1, 1], 1 / 3)
    assert A[0, 2] == 0


def test_type_constraints_are_the_tails_seen_in_training():
    train = np.array([[0, 0, 1], [2, 0, 1], [0, 1, 3]])
    ranges = kge.type_constraints(train, n_rel=2)
    assert set(ranges[0]) == {1} and set(ranges[2]) == {0, 2}  # relation 0 and its reciprocal
    assert kge.summary(np.array([1, 2, 10]))["hits10"] == 1.0


# --- Scoring and checking generated queries ---------------------------------------------------
def test_answers_match_whatever_the_column_order_or_extra_columns():
    want = [(1, "a"), (2, "b")]
    assert kgqa.same_answer([("b", 2.0, "x"), ("a", 1.0, "y")], want)
    assert not kgqa.same_answer([("a", 2), ("b", 1)], want)  # same columns, wrong pairing
    assert not kgqa.same_answer(None, want) and not kgqa.same_answer([(1, "a")], want)
    assert query_text("thinking\n```sql\nselect 1\n```\nthen\n```sql\nselect 2\n```") == "select 2"


def test_sparql_check_finds_domain_errors_and_unknown_properties():
    ttl = """@prefix in: <http://data.world/schema/insurance/> . @prefix owl: <http://www.w3.org/2002/07/owl#> .
    @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
    in:Policy a owl:Class . in:Agent a owl:Class . in:Claim a owl:Class .
    in:soldByAgent a owl:ObjectProperty ; rdfs:domain in:Policy ; rdfs:range in:Agent .
    in:policyNumber a owl:DatatypeProperty ; rdfs:domain in:Policy ."""
    s = kgqa.schema(ttl)
    good = "select ?n where { ?p a in:Policy ; in:policyNumber ?n ; in:soldByAgent ?a . ?a a in:Agent }"
    assert kgqa.check(good, s) == []
    wrong = "select ?n where { ?a a in:Agent ; in:soldByAgent ?p . ?p in:policyNumber ?n ; in:hasClaim ?c }"
    errors = " ".join(kgqa.check(wrong, s))
    assert "incompatible" in errors and "in:hasClaim isn't defined" in errors
    union = "select ?x where { ?p a in:Policy . { ?p in:soldByAgent ?x } union { ?p in:policyNumber ?x } }"
    assert kgqa.check(union, s) == []  # one name in two branches is two things, not one
    assert "not valid SPARQL" in kgqa.check("select where", s)[0]
    assert "SERVICE" not in kgqa.strip_service("select * where { SERVICE :m { ?s ?p ?o } }")


def test_sql_check_finds_values_a_column_never_has(tmp_path):
    path = str(tmp_path / "db.sqlite")
    con = sqlite3.connect(path)
    con.executescript("""create table owner (id integer primary key, sex text);
        create table pet (id integer primary key, owner_id integer references owner (id), name text);
        insert into owner values (1, 'F'), (2, 'M'); insert into pet values (1, 1, 'Rex'), (2, 2, 'Tom');""")
    con.commit()
    onto = bird.profile(path, max_values=5)
    assert onto["values"][("owner", "sex")] == {"F", "M"}
    ok = "select p.name from pet p join owner o on p.owner_id = o.id where o.sex = 'F'"
    assert bird.check(ok, onto, path) == []
    errors = " ".join(bird.check(ok.replace("'F'", "'Female'"), onto, path))
    assert "never has the value 'Female'" in errors and "returns no rows" in errors
    assert "not a declared link" in " ".join(
        bird.check(ok.replace("p.owner_id = o.id", "p.id = o.id"), onto, path)
    )
    assert "does not run" in bird.check("select nothing from pet", onto, path)[0]


def test_a_drafted_mapping_is_scored_per_column_and_invalid_targets_are_dropped():
    onto = Ontology.parse(ONTOLOGY)
    want = mapping.gold(MAPPINGS, onto)
    assert want[("pets", "owner")] == {"Owner.owner_id"} and ("pets", "colour") not in want
    assert (
        mapping.by_name("born", onto, 0.6) == ["Pet.born"]
        and mapping.by_name("zzz", onto, 0.6) == []
    )
    keep, errors = mapping.valid(["Pet.kind", "Pet.weight", "Dog.name"], onto)
    assert keep == ["Pet.kind"] and len(errors) == 2


# --- Reconciliation and findings --------------------------------------------------------------
def test_reconcile_tolerances():
    m = {"x": 1.02, "x_sd": 0.02, "n_runs": 3}
    assert reconcile(m, {"expected": {"x": 1.0}, "tolerance": 0.05}, True, "m").status[0] == "PASS"
    assert reconcile(m, {"expected": {"x": 1.0}, "tolerance": 0.01}, True, "m").status[0] == "FAIL"
    assert reconcile(m, {"expected": {"x": 1.0}, "tolerance": "2sd"}, True, "m").status[0] == "PASS"
    pub = {"expected": {"x": 1.0}, "tolerance": "2se", "sd": {"x": 0.02}, "n": 10}
    assert reconcile(m, pub, True, "m").status[0] == "PASS"
    assert (
        reconcile(m, {"expected": {"x": 1.0}, "tolerance": 0.05}, False, "m")
        .status[0]
        .startswith("SKIPPED")
    )
    assert len(reconcile(m, None, True, "m")) == 0  # no benchmark: no rows, never a false PASS


def test_gaps_real_and_noise():
    rng = np.random.default_rng(0)
    base = rng.normal(1, 0.1, 200)
    t = findings.gaps({"a": base + 0.5, "b": base, "c": base + rng.normal(0, 0.001, 200)})
    row = t[(t.worse == "a") & (t.better == "b")].iloc[0]
    assert row.verdict == findings.REAL and row.gap == pytest.approx(0.5)
    assert (t[t.worse.isin(["b", "c"]) & t.better.isin(["b", "c"])].verdict == findings.NOISE).all()


def test_benchmarks_name_their_source():
    conf = yaml.safe_load(
        (ROOT / "conf/base/parameters_benchmarks.yml").read_text(encoding="utf-8")
    )
    for domain, models in conf["benchmarks"].items():
        for name, b in models.items():
            for entry in b if isinstance(b, list) else [b] if b else []:
                assert entry["source"] and entry["expected"], f"{domain}.{name}"
    for name, p in conf["published"].items():
        assert p["verdict"].split(":")[0] in {
            "LIKE-FOR-LIKE",
            "COMPARABLE",
            "NOT REPRODUCIBLE YET",
        }, name


def test_the_repo_ontology_type_checks():
    text = (ROOT / "conf/base/ontologies/thrombosis_ontology.toml").read_text()
    assert Ontology.parse(text).validate() == []


# --- Hugging Face ------------------------------------------------------------------------------
def test_hf_backend_asks_a_hub_model_with_our_system_prompt(tmp_path, monkeypatch):
    import types

    import huggingface_hub

    from ontologies.llm import client

    seen = {}

    class Stub:
        def __init__(self, provider):
            seen["provider"] = provider

        def chat_completion(self, messages, model, max_tokens):
            seen.update(messages=messages, model=model)
            msg = types.SimpleNamespace(content="```sql\nselect 1\n```")
            return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg)])

    monkeypatch.setattr(huggingface_hub, "InferenceClient", Stub)
    monkeypatch.setattr(client, "CACHE", tmp_path)
    monkeypatch.setenv("ONT_LLM", "hf")
    monkeypatch.setenv("ONT_LLM_MODEL", "org/model")
    assert client.query_text(client.ask("q", "haiku")) == "select 1"
    assert seen["model"] == "org/model" and seen["provider"] == "auto"
    assert [m["role"] for m in seen["messages"]] == ["system", "user"]
    client.ask("q2", "haiku", system=None)  # BIRD's arms send no system prompt of ours
    assert [m["role"] for m in seen["messages"]] == ["user"]
    monkeypatch.setenv("ONT_LLM_MODEL", "haiku")  # not a Hub id: refused, not guessed
    with pytest.raises(ValueError):
        client.ask("q3", "haiku")


def test_hub_pins_and_the_reference_card_name_every_source():
    sys.path.insert(0, str(ROOT / "scripts"))
    import hf_sources
    import publish_reference

    repos = {repo for repo, _ in hf_sources.pins()}
    assert repos == {
        "genghaobuaa/ogbn-arxiv",
        "KGraph/FB15k-237",
        "birdsql/bird_mini_dev",
        "birdsql/bird-critic-1.0-sqlite",
    }  # GitHub sources pin a `commit` and are not Hub datasets
    if not (ROOT / "reference" / "environment.json").exists():
        pytest.skip("no frozen reference run yet")
    card = publish_reference.card(None)
    for pid in hf_sources.ARXIV.findall((ROOT / "Papers and Data.md").read_text()):
        assert f"arXiv:{pid}" in card  # cited, so the Hub lists the run on its paper page
    for f in (ROOT / "reference").glob("*.csv"):
        assert f"data_files: {f.name}" in card
    assert "\nlicense:" not in card  # no licence is chosen for the maintainer


# --- Lessons and README agree with the frozen reference run -----------------------------------
def test_lessons_and_readme_agree_with_reference():
    if not (ROOT / "reference" / "metrics.csv").exists():
        pytest.skip("no frozen reference run yet")
    out = subprocess.run(
        [sys.executable, str(ROOT / "scripts/fill_results.py"), "--check"],
        capture_output=True,
        text=True,
    )
    assert out.returncode == 0, out.stdout
