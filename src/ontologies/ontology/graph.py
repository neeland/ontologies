"""From source tables to a typed object graph, through Helix Foundry's mappings.toml.

    source tables (SQL) --mappings--> objects (typed, keyed) + links (typed)

A mapping reads one table. Each `bind` turns a row into an object of one type: its key and
properties come from named fields, each optionally transformed (`upper`, `lower`,
`collapse_ws`). `missing = "create"` makes the object; `missing = "report"` only refers to
one that another mapping must create, and reports the reference if nothing does (an
orphan). `links` connect the objects bound from the same row.

This is also what a data migration is: the mapping is the migration specification, the
graph is the target, and `reconcile` is the proof that nothing was lost on the way.
"""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass, field

import pandas as pd
import tomllib

from ontologies.ontology.schema import STEP, Ontology

TRANSFORMS = {
    "upper": lambda v: v.upper(),
    "lower": lambda v: v.lower(),
    "collapse_ws": lambda v: re.sub(r"\s+", " ", v).strip(),
}
Key = tuple[str, tuple]  # (type name, key values)


def source_tables(sql: str) -> dict[str, pd.DataFrame]:
    """Run a SQL dump (CREATE TABLE, INSERT) in an in-memory SQLite and return its tables.
    PostgreSQL's access statements (CREATE ROLE, GRANT) have no meaning here and are dropped."""
    con = sqlite3.connect(":memory:")
    con.executescript(re.sub(r"^(CREATE ROLE|GRANT)\b[^;]*;", "", sql, flags=re.M))
    names = [r[0] for r in con.execute("select name from sqlite_master where type = 'table'")]
    return {n: pd.read_sql(f'select * from "{n}"', con) for n in names}


@dataclass
class Graph:
    objects: dict[Key, dict] = field(default_factory=dict)  # key -> properties
    links: set[tuple[str, Key, Key]] = field(default_factory=set)  # (link, from, to)
    orphans: list[dict] = field(default_factory=list)  # references to objects nobody created
    lineage: dict[Key, tuple[str, tuple]] = field(default_factory=dict)  # key -> (table, row key)
    rejected: list[dict] = field(default_factory=list)  # rows whose key is missing
    _index: dict = field(default_factory=dict, repr=False)  # (link, key, direction) -> keys

    def of_type(self, name: str) -> dict[Key, dict]:
        return {k: v for k, v in self.objects.items() if k[0] == name}

    def neighbours(self, key: Key, step: str) -> list[Key]:
        """Objects one path step away: "link>" follows the link, "<link" walks it backwards."""
        if self._index.get("n") != len(self.links):  # rebuilt when links were added
            self._index = {"n": len(self.links)}
            for n, a, b in self.links:
                self._index.setdefault((n, a, ">"), []).append(b)
                self._index.setdefault((n, b, "<"), []).append(a)
        back, name, _ = STEP.match(step).groups()
        return self._index.get((name, key, "<" if back else ">"), [])

    def walk(self, path: list[str], ontology: Ontology) -> list[list[Key]]:
        """Every instance path that follows a competency question's path through the graph."""
        walks = [[k] for k in self.of_type(path[0])]
        for step in path[1:]:
            if step in ontology.types:
                continue
            walks = [w + [n] for w in walks for n in self.neighbours(w[-1], step)]
        return walks


def value(row: pd.Series, spec) -> object:
    """A field value, with the mapping's transforms applied. None stays None."""
    name, transforms = (
        (spec, []) if isinstance(spec, str) else (spec["field"], spec.get("transform", []))
    )
    v = row[name]
    if pd.isna(v):
        return None
    for t in transforms:
        v = TRANSFORMS[t](str(v))
    return v


def load(mappings_toml: str, tables: dict[str, pd.DataFrame], ontology: Ontology) -> Graph:
    """Apply every table mapping. Objects are created first, then references are resolved,
    so the order of the mappings does not matter."""
    g = Graph()
    refs = []  # (mapping, row key, alias -> key, binds) resolved after every create
    for mname, m in tomllib.loads(mappings_toml).get("mappings", {}).items():
        table = tables[re.fullmatch(r"\{\{table:([\w ]+)\}\}", m["source"]).group(1)]
        for _, row in table.iterrows():
            bound, row_key = {}, tuple(row[c] for c in m["row_key"])
            for alias, b in m["bind"].items():
                t = ontology.types[b["type"]]
                ident = b["key"] if "key" in b else {"name": b["name"]}  # keyless types: by name
                key = (t.name, tuple(value(row, ident[k]) for k in (t.key or ["name"])))
                if any(v is None for v in key[1]):  # no identity: the row cannot become an object
                    g.rejected.append(
                        {"mapping": mname, "row": row_key, "bind": alias, "type": t.name}
                    )
                    continue
                bound[alias] = key
                if b.get("missing") == "create":
                    props = {p: value(row, spec) for p, spec in b.get("props", {}).items()}
                    props.update(dict(zip(t.key or ["name"], key[1])))
                    g.objects.setdefault(key, {}).update(props)
                    g.lineage.setdefault(key, (mname, row_key))
            refs.append((mname, row_key, bound, m))
    for mname, row_key, bound, m in refs:
        for alias, key in bound.items():
            if key not in g.objects:
                g.orphans.append({"mapping": mname, "row": row_key, "bind": alias, "missing": key})
        for link in m.get("links", []):
            a, b = bound.get(link["from"]), bound.get(link["to"])
            if a in g.objects and b in g.objects:
                g.links.add((link["link"], a, b))
    return g


def mapped_fields(mappings_toml: str) -> dict[str, set[str]]:
    """Source fields each mapping reads, per table: the gold standard a drafted mapping is
    scored against, and the complement of what the migration leaves behind."""
    out = {}
    for m in tomllib.loads(mappings_toml).get("mappings", {}).values():
        fields = out.setdefault(
            re.fullmatch(r"\{\{table:([\w ]+)\}\}", m["source"]).group(1), set()
        )
        for b in m["bind"].values():
            for spec in [*b.get("key", {}).values(), *b.get("props", {}).values(), b.get("name")]:
                if spec is not None:
                    fields.add(spec if isinstance(spec, str) else spec["field"])
    return out


def reconcile(
    g: Graph, mappings_toml: str, tables: dict[str, pd.DataFrame], ontology: Ontology
) -> pd.DataFrame:
    """The migration audit, one row per table mapping: rows read, objects made, whether every
    row can be traced to its object and back (lineage), references that found nothing
    (orphans), rows with no key (rejected), rows that share a key (duplicates), and the
    source columns the ontology leaves out."""
    fields = mapped_fields(mappings_toml)
    rows = []
    for mname, m in tomllib.loads(mappings_toml).get("mappings", {}).items():
        tname = re.fullmatch(r"\{\{table:([\w ]+)\}\}", m["source"]).group(1)
        table = tables[tname]
        made = [k for k, (src, _) in g.lineage.items() if src == mname]
        own = lambda b: {s if isinstance(s, str) else s["field"] for s in b.get("key", {}).values()}  # noqa: E731
        primary = next(
            b["type"]
            for b in m["bind"].values()  # the bind keyed by the row's own key
            if b.get("missing") == "create" and own(b) == set(m["row_key"])
        )
        rows.append(
            {
                "mapping": mname,
                "table": tname,
                "rows_in": len(table),
                "objects_out": sum(k[0] == primary for k in made),
                "primary_type": primary,
                "rejected": sum(r["mapping"] == mname and r["type"] == primary for r in g.rejected),
                "orphans": sum(o["mapping"] == mname for o in g.orphans),
                "columns": len(table.columns),
                "columns_mapped": len(fields[tname] & set(table.columns)),
                "left_out": ", ".join(sorted(set(table.columns) - fields[tname])),
            }
        )
    out = pd.DataFrame(rows)
    out["duplicates"] = out.rows_in - out.objects_out - out.rejected  # rows sharing one key
    out["complete"] = (out.rows_in == out.objects_out) & (out.orphans == 0)
    return out


def cardinality_breaks(g: Graph, ontology: Ontology) -> list[str]:
    """Links declared `cardinality = "one"` with more than one target, and `required` links
    that an object does not have."""
    problems = []
    for link in ontology.links.values():
        if link.cardinality != "one" and not link.required:
            continue
        for key in g.of_type(link.source):
            n = len(g.neighbours(key, f"{link.name}>"))
            if link.cardinality == "one" and n > 1:
                problems.append(f"{key} has {n} {link.name} links, at most one allowed")
            if link.required and n == 0:
                problems.append(f"{key} has no {link.name} link, one is required")
    return problems
