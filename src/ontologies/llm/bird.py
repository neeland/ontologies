"""Text-to-SQL on real, dirty databases (BIRD mini-dev), with an ontology-based query check.

    base    the benchmark's published prompt (schema with column notes, question, evidence)
    check   base, then a deterministic check of the SQL against an ontology profiled from
            the database; errors go back to the model to repair (up to `max_repairs` times)

The ontology here is induced from the database, as a link type's range is induced from
triples in `models/kge.py`: object types are tables, properties are columns, link types are
foreign keys, and a categorical property's domain is the set of values it actually takes.
The check then asks three things of a query, none of which needs a language model:

    1. does it run, and return at least one row?        (SQLite's own error otherwise)
    2. is every literal compared with a categorical property one of its values?
       (dirty data: 'F' not 'Female', '+' not 'admitted', 'POPLATEK MESICNE' not 'monthly')
    3. does every join between two tables follow a declared link?

This carries Allemang & Sequeda's (2024) check and repair from SPARQL over a curated OWL
ontology to SQL over a profiled one. Rule 1's "at least one row" is ours and is a
heuristic: a correct answer can be empty, and the check then asks for a repair it should
not. `gold_flagged` records, per question, whether the check flags the gold query: its
false alarms.

Deviations from the benchmark's baseline: three of the eleven databases (the parameters
name them), so the published all-database accuracy is COMPARABLE, not LIKE-FOR-LIKE; the
model is called through `llm/client.py`; one answer per question.
"""

from __future__ import annotations

import sqlite3

import pandas as pd
import sqlglot
from sqlglot import exp
from sqlglot.optimizer.qualify import qualify

from ontologies.llm.client import ask, query_text
from ontologies.llm.kgqa import same_answer

REPAIR = (
    "{first}\n\nYou answered with this query:\n```sql\n{query}\n```\n\nA check of the query "
    "against the database's ontology found these problems:\n{errors}\n\nRewrite the query. "
    "Enclose it in a ```sql code block."
)


def profile(path: str, max_values: int) -> dict:
    """The ontology a database implies: columns per table, foreign-key links, and the value
    set of every text column with at most `max_values` distinct values."""
    con = sqlite3.connect(path)
    tables = [r[0] for r in con.execute("select name from sqlite_master where type = 'table'")]
    cols, links, values = {}, set(), {}
    for t in tables:
        cols[t.lower()] = {
            r[1].lower(): r[2].upper() for r in con.execute(f'pragma table_info("{t}")')
        }
        for fk in con.execute(f'pragma foreign_key_list("{t}")'):
            links.add(
                frozenset([(t.lower(), fk[3].lower()), (fk[2].lower(), (fk[4] or fk[3]).lower())])
            )
        for c, kind in cols[t.lower()].items():
            if "TEXT" in kind or "CHAR" in kind:
                found = [
                    r[0]
                    for r in con.execute(
                        f'select distinct "{c}" from "{t}" where "{c}" is not null '
                        f"limit {max_values + 1}"
                    )
                ]
                if len(found) <= max_values:
                    values[(t.lower(), c)] = set(found)
    return {"columns": cols, "links": links, "values": values}


def execute(path: str, sql: str, limit: int = 1_000_000) -> tuple[list[tuple] | None, str]:
    """(rows, "") or (None, SQLite's error). A query still running after `limit` thousand
    virtual-machine steps is stopped: a generated query must not hang the run."""
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    ticks = [0]

    def tick() -> int:
        ticks[0] += 1
        return int(ticks[0] > limit)

    con.set_progress_handler(tick, 1000)
    try:
        return [tuple(r) for r in con.execute(sql).fetchall()], ""
    except sqlite3.Error as e:
        return None, "the query ran too long" if "interrupted" in str(e) else str(e)
    finally:
        con.close()


def check(sql: str, onto: dict, path: str) -> list[str]:
    """Problems of a query against the profiled ontology, in words the model can act on."""
    rows, error = execute(path, sql)
    if rows is None:
        return [f"The query does not run: {error}"]
    errors = (
        [] if rows else ["The query returns no rows; a filter value or a join is probably wrong."]
    )
    try:
        schema = {t: dict.fromkeys(c, "TEXT") for t, c in onto["columns"].items()}
        tree = qualify(
            sqlglot.parse_one(sql, read="sqlite"),
            schema=schema,
            dialect="sqlite",
            validate_qualify_columns=False,
            quote_identifiers=False,
        )
    except Exception:  # noqa: BLE001 - SQLite ran it; a parser gap is not the model's error
        return errors
    alias = {t.alias_or_name.lower(): t.name.lower() for t in tree.find_all(exp.Table)}
    where = lambda col: (alias.get(col.table.lower(), col.table.lower()), col.name.lower())  # noqa: E731
    for node in tree.find_all(exp.EQ, exp.In):
        col = node.this
        literals = [node.expression] if isinstance(node, exp.EQ) else node.expressions
        if (
            isinstance(node, exp.EQ)
            and isinstance(node.expression, exp.Column)
            and isinstance(col, exp.Literal)
        ):
            col, literals = node.expression, [node.this]
        if isinstance(col, exp.Column) and where(col) in onto["values"]:
            allowed = onto["values"][where(col)]
            for lit in literals:
                if isinstance(lit, exp.Literal) and lit.is_string and lit.this not in allowed:
                    t, c = where(col)
                    errors.append(
                        f"{t}.{c} never has the value '{lit.this}'. Its values are: "
                        f"{', '.join(repr(v) for v in sorted(allowed, key=str))}."
                    )
    for eq in tree.find_all(exp.EQ):
        a, b = eq.this, eq.expression
        if isinstance(a, exp.Column) and isinstance(b, exp.Column) and where(a)[0] != where(b)[0]:
            if (
                all(w[0] in onto["columns"] for w in (where(a), where(b)))
                and frozenset([where(a), where(b)]) not in onto["links"]
            ):
                declared = sorted(
                    " = ".join(f"{t}.{c}" for t, c in sorted(link))
                    for link in onto["links"]
                    if {where(a)[0], where(b)[0]} == {t for t, _ in link}
                )
                hint = f" Declared links between them: {'; '.join(declared)}." if declared else ""
                errors.append(
                    f"The join {where(a)[0]}.{where(a)[1]} = {where(b)[0]}.{where(b)[1]} "
                    f"is not a declared link.{hint}"
                )
    return sorted(set(errors))


def answer(q: pd.Series, arm: dict, ctx: dict) -> dict:
    """Ask, (check and repair), run and score one question."""
    path = ctx["databases"][q.db_id]
    block = f"{q.question}\nEvidence: {q.evidence}" if q.evidence else q.question
    first = ctx["template"].format(
        engine="SQLite", schema=ctx["schemas"][q.db_id], question_block=block
    )
    query, repairs, errors, found = query_text(ask(first, arm["model"], system=None)), 0, [], []
    first_correct = bool(same_answer(execute(path, query)[0], ctx["gold"][q.question_id]))
    gold_flagged = False
    if arm.get("check"):
        gold_flagged = bool(check(q.SQL, ctx["ontologies"][q.db_id], path))  # a false alarm
        errors = found = check(query, ctx["ontologies"][q.db_id], path)
        while errors and repairs < arm["max_repairs"]:
            repairs += 1
            prompt = REPAIR.format(
                first=first, query=query, errors="\n".join(f"- {e}" for e in errors)
            )
            query = query_text(ask(prompt, arm["model"], system=None))
            errors = check(query, ctx["ontologies"][q.db_id], path)
    return {
        "question": q.question,
        "quadrant": f"{q.db_id}",
        "query": query,
        "repairs": repairs,
        "unknown": False,
        "flagged": bool(errors),
        "first_errors": " | ".join(found),
        "gold_flagged": gold_flagged,
        "first_correct": first_correct,
        "correct": bool(same_answer(execute(path, query)[0], ctx["gold"][q.question_id])),
    }
