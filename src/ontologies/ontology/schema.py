"""The ontology type system, in Helix Foundry's open format (ontology.toml).

    [types.Account]   props, key, names, identifiers     Palantir: object type + properties
    [links.contact_at] from, to, cardinality, required   Palantir: link type
    [rules.x]         datalog                            derived facts (Palantir: functions)
    [constraints.x]   datalog, severity                  what must never hold
    [cq.CQ1]          question, path                     competency questions the ontology serves

`Ontology.parse` reads a definition; `validate` reports every broken reference in words a
person can fix, as Helix Foundry's Go validator (`backend/ontology/ontology.go`) does for
its JSON form. A definition that validates is a type system: every link, rule, constraint
and question is checked against the types before a single row is loaded.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import tomllib

PROPERTY_TYPES = {"string", "integer", "float", "date", "datetime", "boolean"}
CARDINALITIES = {"one", "many"}  # of the `to` side; Helix omits it for "many"
STEP = re.compile(r"^(<?)(\w+)(>?)$")  # "<link" walks a link backwards, "link>" forwards


@dataclass
class ObjectType:
    name: str
    description: str = ""
    props: dict[str, str] = field(default_factory=dict)
    key: list[str] = field(default_factory=list)
    names: list[str] = field(default_factory=list)
    identifiers: dict[str, str] = field(default_factory=dict)


@dataclass
class LinkType:
    name: str
    source: str  # `from` in the TOML
    target: str  # `to`
    description: str = ""
    cardinality: str = "many"
    required: bool = False


@dataclass
class Logic:
    """A rule or a constraint: a name, what it means and its Datalog text."""

    name: str
    description: str
    datalog: str
    severity: str = ""


@dataclass
class Question:
    name: str
    question: str
    path: list[str]


@dataclass
class Ontology:
    types: dict[str, ObjectType]
    links: dict[str, LinkType]
    rules: dict[str, Logic]
    constraints: dict[str, Logic]
    questions: dict[str, Question]

    @classmethod
    def parse(cls, toml: str, items: dict | None = None) -> Ontology:
        """Read ontology.toml. Competency questions are `[cq.*]` tables, either in the file
        or, in Helix Foundry's agent bundle, in its item list (`items`), one fragment each."""
        d = tomllib.loads(toml)
        cq = dict(d.get("cq", {}))
        for key, item in (items or {}).items():
            if key.startswith("cq."):
                cq.update(tomllib.loads(item["toml"])["cq"])

        def logic(block: str) -> dict[str, Logic]:
            return {
                n: Logic(n, v.get("description", ""), v["datalog"], v.get("severity", ""))
                for n, v in d.get(block, {}).items()
            }

        return cls(
            types={n: ObjectType(n, **v) for n, v in d.get("types", {}).items()},
            links={
                n: LinkType(
                    n,
                    v["from"],
                    v["to"],
                    v.get("description", ""),
                    v.get("cardinality", "many"),
                    v.get("required", False),
                )
                for n, v in d.get("links", {}).items()
            },
            rules=logic("rules"),
            constraints=logic("constraints"),
            questions={n: Question(n, v["question"], v["path"]) for n, v in cq.items()},
        )

    def validate(self) -> list[str]:
        """Every broken reference, in words. An empty list means the definition type-checks."""
        problems = []
        for t in self.types.values():
            for p, kind in t.props.items():
                if kind not in PROPERTY_TYPES:
                    problems.append(f"type {t.name}: property {p} has unknown type {kind}")
            for p in [*t.key, *t.names, *t.identifiers]:
                if p not in t.props:
                    problems.append(f"type {t.name}: {p} is not one of its properties")
        for link in self.links.values():
            for role, name in (("from", link.source), ("to", link.target)):
                if name not in self.types:
                    problems.append(f"link {link.name}: {role} {name} is not a defined type")
            if link.cardinality not in CARDINALITIES:
                problems.append(
                    f"link {link.name}: cardinality {link.cardinality} is not one or many"
                )
        for q in self.questions.values():
            problems += [f"question {q.name}: {p}" for p in self.check_path(q.path)]
        for logic in [*self.rules.values(), *self.constraints.values()]:
            for name in re.findall(r"\b([A-Z]\w*)\(", logic.datalog):
                if name not in self.types:
                    problems.append(f"{logic.name}: {name} is not a defined type")
        return problems

    def step(self, current: str, step: str) -> tuple[str | None, str]:
        """Type reached from `current` by one path step, or (None, the reason it is wrong)."""
        m = STEP.match(step)
        if not m or bool(m.group(1)) == bool(m.group(3)):
            return None, f"{step} is not '<link' or 'link>'"
        link = self.links.get(m.group(2))
        if link is None:
            return None, f"{m.group(2)} is not a defined link"
        here, there = (link.target, link.source) if m.group(1) else (link.source, link.target)
        if here != current:
            return None, f"{step} leaves {here}, not {current}"
        return there, ""

    def check_path(self, path: list[str]) -> list[str]:
        """Type-check a path [Type, step, Type, step, ...]: each step must leave the type the
        walk is on and arrive at the type the path names next."""
        if not path or path[0] not in self.types:
            return [f"path starts at {path[:1]}, which is not a defined type"]
        problems, current = [], path[0]
        for item in path[1:]:
            if item in self.types:  # a type name asserts where the walk is
                if item != current:
                    problems.append(f"path names {item} but the walk is at {current}")
                continue
            nxt, why = self.step(current, item)
            if nxt is None:
                return [*problems, why]
            current = nxt
        return problems

    def describe(self) -> str:
        """The ontology as compact text: what a language model is given as context."""
        lines = []
        for t in self.types.values():
            props = ", ".join(f"{p}: {k}" for p, k in t.props.items())
            lines.append(f"type {t.name} ({props}) key {t.key}. {t.description}")
        for link in self.links.values():
            lines.append(
                f"link {link.name}: {link.source} -> {link.target} [{link.cardinality}]. "
                f"{link.description}"
            )
        return "\n".join(lines)
