"""Question answering over an enterprise database, with and without an ontology.

Reproduces the set-up of Sequeda, Allemang & Jacob (2023, arXiv:2311.07509) on their public
benchmark (an insurance schema, the OMG Property & Casualty model) and the query check of
Allemang & Sequeda (2024, arXiv:2405.11706):

    sql        question + SQL DDL        -> SQL     run on the tables
    kg         question + OWL ontology   -> SPARQL  run on the knowledge graph
    kg_check   kg, then the ontology-based query check; errors go back to the model to
               repair (up to 3 times); still wrong -> "unknown" (the system abstains)

The knowledge graph is the same tables seen through the benchmark's R2RML mapping. The
check uses no language model: it reads the SPARQL's triple patterns and tests them against
the ontology's domains and ranges.

Deviations from the papers (each is why the verdict is COMPARABLE, not LIKE-FOR-LIKE):
- The model: the papers used GPT-4 (2023); the model here is named in the parameters.
- The engines: SQLite and rdflib instead of data.world's SQL and SPARQL processors. A
  reference query that does not run here, or returns no rows, is left out and counted.
- The SPARQL prompt is ours (the SQL prompt is the paper's, Section 4.2.1).
- The check implements the paper's body rules for domain, range and undefined properties
  (Sections 3.1.1, 3.1.2, 3.1.6), not its head (SELECT clause) rules.
- One answer per question; the papers average several runs per question.
"""

from __future__ import annotations

import itertools
import re
import sqlite3

import pandas as pd
import rdflib
from rdflib import RDF, RDFS, Graph, Literal, URIRef
from rdflib.plugins.sparql import prepareQuery
from rdflib.plugins.sparql.parserutils import CompValue

from ontologies.llm.client import ask, query_text

IN = "http://data.world/schema/insurance/"
RR = rdflib.Namespace("http://www.w3.org/ns/r2rml#")
QA = rdflib.Namespace("http://models.data.world/benchmarks/QandA#")
NS = {"rdf": RDF, "rdfs": RDFS, "in": rdflib.Namespace(IN), "xsd": rdflib.XSD}
SQL_PROMPT = (  # Sequeda et al. (2023), Section 4.2.1, "SQL Zero-shot Prompt"
    "Given the database described by the following DDL:\n{context}\nWrite a SQL query that "
    "answers the following question. Do not explain the query. return just the query, so it "
    'can be run verbatim from your response.\nHere\'s the question:\n"{question}"'
)
SPARQL_PROMPT = (  # ours, mirroring the SQL prompt
    "Given the OWL model described in the following TTL file:\n{context}\nWrite a SPARQL "
    "query that answers the question. The data for the query is in the default graph. Do not "
    "explain the query. return just the query, so it can be run verbatim from your response."
    '\nHere\'s the question:\n"{question}"'
)
REPAIR_PROMPT = (
    "{first}\n\nYou answered with this query:\n{query}\n\nIt is wrong for these reasons:\n"
    "{errors}\n\nRewrite the query so that it follows the ontology. Return just the query."
)


# --- the two views of the data -------------------------------------------------------------
def database(tables: dict[str, pd.DataFrame]) -> sqlite3.Connection:
    """The CSV tables as an SQLite database (lower-case table names, as the mapping uses)."""
    con = sqlite3.connect(":memory:")
    for name, table in tables.items():
        table.to_sql(name.lower(), con, index=False)
    return con


def knowledge_graph(r2rml: str, con: sqlite3.Connection) -> Graph:
    """Materialise the R2RML mapping: for every triples map, run its logical table and emit
    a class triple and one triple per predicate-object map for each row. Covers what this
    mapping uses: tableName, sqlQuery, subject templates, classes, column and template
    objects."""
    m, g = Graph().parse(data=r2rml, format="turtle"), Graph()

    def fill(template, row) -> URIRef:
        return URIRef(re.sub(r"\{(\w+)\}", lambda x: str(row[x.group(1).lower()]), str(template)))

    for tm in m.subjects(RDF.type, RR.TriplesMap):
        lt = m.value(tm, RR.logicalTable)
        table, sql = m.value(lt, RR.tableName), m.value(lt, RR.sqlQuery)
        rows = pd.read_sql(str(sql) if sql else f'select * from "{str(table).split(".")[-1]}"', con)
        rows.columns = [c.lower() for c in rows.columns]
        sm = m.value(tm, RR.subjectMap)
        for _, row in rows.iterrows():
            if any(
                pd.isna(row[c.lower()])
                for c in re.findall(r"\{(\w+)\}", str(m.value(sm, RR.template)))
            ):
                continue
            s = fill(m.value(sm, RR.template), row)
            for cls in m.objects(sm, RR["class"]):
                g.add((s, RDF.type, cls))
            for pom in m.objects(tm, RR.predicateObjectMap):
                om = m.value(pom, RR.objectMap)
                col, tpl = m.value(om, RR.column), m.value(om, RR.template)
                if col is not None and pd.notna(row[str(col).lower()]):
                    g.add(
                        (
                            s,
                            m.value(pom, RR.predicate),
                            Literal(
                                row[str(col).lower()].item()
                                if hasattr(row[str(col).lower()], "item")
                                else row[str(col).lower()]
                            ),
                        )
                    )
                elif tpl is not None and not any(
                    pd.isna(row[c.lower()]) for c in re.findall(r"\{(\w+)\}", str(tpl))
                ):
                    g.add((s, m.value(pom, RR.predicate), fill(tpl, row)))
    return g


def questions(ttl: str) -> pd.DataFrame:
    """The benchmark's inquiries: prompt, quadrant (from the reference query's title, e.g.
    "LQHS" = low question, high schema complexity) and the reference SQL and SPARQL."""
    g, rows = Graph().parse(data=ttl, format="turtle"), []
    for inquiry in g.subjects(RDF.type, QA.Inquiry):
        row = {"question": str(g.value(inquiry, QA.prompt))}
        for q in g.objects(inquiry, QA.expects):
            lang = "sql" if g.value(q, QA.inLanguage) == QA.SQL else "sparql"
            row[lang] = str(g.value(q, QA.queryText))
            row["quadrant"] = str(g.value(q, rdflib.DCTERMS.title)).split(":")[0]
        rows.append(row)
    return pd.DataFrame(rows).sort_values("question", ignore_index=True)


# --- running and scoring -------------------------------------------------------------------
def strip_service(sparql: str) -> str:
    """Remove data.world's `SERVICE <graph> { ... }` wrapper, keeping what is inside."""
    while m := re.search(r"SERVICE\s+\S+\s*\{", sparql, re.I):
        depth, i = 1, m.end()
        while depth:
            depth += {"{": 1, "}": -1}.get(sparql[i], 0)
            i += 1
        sparql = sparql[: m.start()] + sparql[m.end() : i - 1] + sparql[i:]
    return sparql


def run(query: str, lang: str, con: sqlite3.Connection, kg: Graph) -> list[tuple] | None:
    """Rows of the answer, or None if the query does not run."""
    try:
        if lang == "sql":
            return [tuple(r) for r in con.execute(query).fetchall()]
        res = kg.query(strip_service(query), initNs=NS)
        return [tuple(None if v is None else v.toPython() for v in r) for r in res]
    except Exception:  # noqa: BLE001 - any failure of a generated query is a wrong answer
        return None


def norm(v) -> str:
    """A cell as comparable text: numbers to 4 decimals, everything else as a string."""
    try:
        return f"{float(v):.4f}"
    except (TypeError, ValueError):
        return "" if v is None else str(v).strip()


def same_answer(got: list[tuple] | None, want: list[tuple]) -> bool:
    """Execution accuracy as the paper defines it (Section 3.4, after Spider): the result
    matches the reference result; the order and labels of columns do not count. Extra
    columns in the answer are allowed (ours): some choice of its columns must equal the
    reference columns as a multiset of rows."""
    if got is None or len(got) != len(want) or (want and len(got[0]) < len(want[0])):
        return False
    if not want:
        return True
    cols = lambda rows: [sorted(norm(r[i]) for r in rows) for i in range(len(rows[0]))]  # noqa: E731
    g, w = cols(got), cols(want)
    options = [[i for i, c in enumerate(g) if c == wc] for wc in w]
    target = sorted(tuple(norm(v) for v in r) for r in want)
    for pick in itertools.islice(itertools.product(*options), 5000):
        if (
            len(set(pick)) == len(pick)
            and sorted(tuple(norm(r[i]) for i in pick) for r in got) == target
        ):
            return True
    return False


# --- the ontology-based query check ----------------------------------------------------------
def schema(ontology_ttl: str) -> dict:
    """Domains, ranges and subclass closure of the OWL ontology."""
    o = Graph().parse(data=ontology_ttl, format="turtle")
    up = lambda c: set(o.transitive_objects(c, RDFS.subClassOf))  # noqa: E731
    props = set(o.subjects(RDF.type, rdflib.OWL.ObjectProperty)) | set(
        o.subjects(RDF.type, rdflib.OWL.DatatypeProperty)
    )
    return {
        "props": props,
        "classes": set(o.subjects(RDF.type, rdflib.OWL.Class)),
        "up": up,
        "domain": {p: set(o.objects(p, RDFS.domain)) for p in props},
        "range": {p: {c for c in o.objects(p, RDFS.range) if str(c).startswith(IN)} for p in props},
    }


def scopes(node, cap: int = 64) -> list[list[tuple]]:
    """The triple patterns of a parsed query, as alternatives: each inner list is one set of
    patterns that must hold together. A UNION contributes its branches as alternatives, so a
    variable reused in two branches is not read as one object with two types."""
    if isinstance(node, CompValue):
        if node.name == "Union":
            return (scopes(node["p1"], cap) + scopes(node["p2"], cap))[:cap]
        own = [t for t in (node.get("triples") or []) if len(t) == 3]
        parts = [[own]] + [scopes(v, cap) for k, v in node.items() if k != "triples"]
    elif isinstance(node, (list, tuple)):
        parts = [scopes(v, cap) for v in node]
    else:
        return [[]]
    out = [[]]
    for alternatives in parts:  # the patterns of sibling parts hold together: combine them
        out = [a + b for a in out for b in alternatives][:cap]
    return out


def check(sparql: str, s: dict) -> list[str]:
    """Errors of a SPARQL query against the ontology, in words the model can act on.
    A variable's classes are those it is given by `a`, by being the subject of a property
    (its domain) or the object of one (its range); two that are unrelated is an error."""
    try:
        alternatives = scopes(prepareQuery(strip_service(sparql), initNs=NS).algebra)
    except Exception as e:  # noqa: BLE001
        return [f"The query is not valid SPARQL: {str(e)[:200]}"]

    def short(u) -> str:
        return f"in:{str(u)[len(IN) :]}"

    def related(a, b) -> bool:
        return a in s["up"](b) or b in s["up"](a)

    errors = []
    for pats in alternatives:
        typed = {}
        for sub, p, obj in pats:
            if p == RDF.type and isinstance(obj, URIRef):
                if obj not in s["classes"]:
                    errors.append(f"The class {short(obj)} isn't defined in the ontology.")
                typed.setdefault(sub, []).append((obj, f"is declared a {short(obj)}"))
            elif isinstance(p, URIRef) and str(p).startswith(IN):
                if p not in s["props"]:
                    errors.append(f"The property {short(p)} isn't defined in the ontology.")
                    continue
                for c in s["domain"][p]:
                    why = f"is the subject of {short(p)}, whose domain is {short(c)}"
                    typed.setdefault(sub, []).append((c, why))
                for c in s["range"][p]:
                    why = f"is the object of {short(p)}, whose range is {short(c)}"
                    typed.setdefault(obj, []).append((c, why))
        for node, uses in typed.items():
            for (a, why_a), (b, why_b) in itertools.combinations(uses, 2):
                if not related(a, b):
                    errors.append(
                        f"{node.n3()} {why_a}, but it also {why_b}; these are incompatible."
                    )
    return sorted(set(errors))


# --- one arm over every question -----------------------------------------------------------
def answer(q: pd.Series, arm: dict, ctx: dict) -> dict:
    """Ask, (check and repair), run and score one question."""
    lang = arm["language"]
    first = (SQL_PROMPT if lang == "sql" else SPARQL_PROMPT).format(
        context=ctx["ddl"] if lang == "sql" else ctx["ontology"], question=q.question
    )
    query, repairs, errors = query_text(ask(first, arm["model"])), 0, []
    found, gold_flagged = [], False
    first_correct = bool(same_answer(run(query, lang, ctx["con"], ctx["kg"]), q[f"{lang}_rows"]))
    if arm.get("check"):
        gold_flagged = bool(check(q.sparql, ctx["schema"]))  # a false alarm
        errors = found = check(query, ctx["schema"])
        while errors and repairs < arm["max_repairs"]:
            repairs += 1
            prompt = REPAIR_PROMPT.format(
                first=first, query=query, errors="\n".join(f"- {e}" for e in errors)
            )
            query = query_text(ask(prompt, arm["model"]))
            errors = check(query, ctx["schema"])
    unknown = bool(errors)  # the check still fails: abstain rather than answer
    correct = (not unknown) and same_answer(
        run(query, lang, ctx["con"], ctx["kg"]), q[f"{lang}_rows"]
    )
    return {
        "question": q.question,
        "quadrant": q.quadrant,
        "query": query,
        "repairs": repairs,
        "unknown": unknown,
        "flagged": bool(errors),
        "first_errors": " | ".join(found),
        "gold_flagged": gold_flagged,
        "first_correct": first_correct,
        "correct": bool(correct),
    }
