"""Rules and constraints: the small Datalog that Helix Foundry's sample ontology uses.

    renewal_due(s) :- Subscription(s), s.status != "canceled", s.current_term_end <= today + 90d.
    violation(t)   :- Ticket(t), t.closed_at < t.opened_at.

One variable, one type atom, then comparisons between a property and a property, a quoted
string, a number, `null`, or `today` plus or minus days. `evaluate` returns the objects that
satisfy the body. Anything outside this fragment raises `Unsupported`: a rule this code
cannot read is reported, never silently skipped. A comparison with a missing value is false
(as SQL's NULL), except the explicit `!= null` and `= null` tests.

`today` is a parameter, so a frozen run gives the same answer on any date.

Actions are the kinetic half of an ontology (Palantir: action types). `apply_action` edits
one object only if no blocking constraint would be violated afterwards: the check a
language-model agent's proposed write goes through before it reaches the data.
"""

from __future__ import annotations

import operator
import re
from datetime import date, timedelta

from ontologies.ontology.graph import Graph, Key
from ontologies.ontology.schema import Logic, Ontology

OPS = {
    "<=": operator.le,
    ">=": operator.ge,
    "!=": operator.ne,
    "<": operator.lt,
    ">": operator.gt,
    "=": operator.eq,
}
HEAD = re.compile(r"^\s*(\w+)\((\w+)\)\s*:-\s*(.*?)\.?\s*$", re.S)
ATOM = re.compile(r"^([A-Z]\w*)\((\w+)\)$")
COMPARE = re.compile(r"^(.+?)\s*(<=|>=|!=|<|>|=)\s*(.+)$")
TODAY = re.compile(r"^today(?:\s*([+-])\s*(\d+)d)?$")


class Unsupported(ValueError):
    """The Datalog text is outside the fragment this evaluator reads."""


def term(text: str, var: str, props: dict, today: date):
    """Value of one side of a comparison for one object."""
    text = text.strip()
    if text == "null":
        return None
    if text.startswith(f"{var}."):
        return props.get(text[len(var) + 1 :])
    if m := TODAY.match(text):
        days = int(m.group(2) or 0) * (-1 if m.group(1) == "-" else 1)
        return (today + timedelta(days=days)).isoformat()
    if re.fullmatch(r'"[^"]*"', text):
        return text[1:-1]
    if re.fullmatch(r"-?\d+(\.\d+)?", text):
        return float(text)
    raise Unsupported(f"cannot read the term {text!r}")


def parse(datalog: str) -> tuple[str, str, list[tuple[str, str, str]]]:
    """(type, variable, [(left, operator, right)]) of a one-variable rule."""
    m = HEAD.match(datalog)
    if not m:
        raise Unsupported(f"not of the form head(x) :- body: {datalog!r}")
    parts = [p.strip() for p in re.split(r",(?=(?:[^\"]*\"[^\"]*\")*[^\"]*$)", m.group(3))]
    atom = ATOM.match(parts[0])
    if not atom or atom.group(2) != m.group(2):
        raise Unsupported(f"the body must start with Type({m.group(2)})")
    tests = []
    for p in parts[1:]:
        c = COMPARE.match(p)
        if not c:
            raise Unsupported(f"cannot read the condition {p!r}")
        tests.append(c.groups())
    return atom.group(1), atom.group(2), tests


def holds(props: dict, var: str, tests: list, today: date) -> bool:
    for left, op, right in tests:
        a, b = term(left, var, props, today), term(right, var, props, today)
        if a is None or b is None:  # NULL: only the explicit null tests can be true
            if not (
                (op == "!=" and (a is None) != (b is None))
                or (op == "=" and a is None and b is None)
            ):
                return False
            continue
        if isinstance(a, str) != isinstance(b, str):
            a, b = str(a), str(b)
        if not OPS[op](a, b):
            return False
    return True


def evaluate(logic: Logic, g: Graph, today: date) -> list[Key]:
    """Objects for which the rule's body holds (for a constraint: the violations)."""
    type_name, var, tests = parse(logic.datalog)
    return [k for k, props in g.of_type(type_name).items() if holds(props, var, tests, today)]


def apply_action(g: Graph, ontology: Ontology, key: Key, edits: dict, today: date) -> dict:
    """Edit one object's properties if the ontology allows it. Checks, in order: the object
    exists, every edited property belongs to its type, and no `severity = "block"`
    constraint is violated by the edited object. The graph changes only when all pass."""
    if key not in g.objects:
        return {"applied": False, "reason": f"{key} does not exist"}
    unknown = sorted(set(edits) - set(ontology.types[key[0]].props))
    if unknown:
        return {"applied": False, "reason": f"{key[0]} has no property {', '.join(unknown)}"}
    after = {**g.objects[key], **edits}
    for c in ontology.constraints.values():
        type_name, var, tests = parse(c.datalog)
        if c.severity == "block" and type_name == key[0] and holds(after, var, tests, today):
            return {"applied": False, "reason": f"blocked by constraint {c.name}: {c.description}"}
    g.objects[key] = after
    return {"applied": True, "reason": ""}


def tools(ontology: Ontology) -> list[dict]:
    """The ontology as tool definitions (JSON Schema) for a language-model agent: one read
    tool per object type, one traversal tool per link type and one guarded edit tool per
    type. The agent can only name types, links and properties that exist."""
    kinds = {
        "string": "string",
        "date": "string",
        "datetime": "string",
        "integer": "integer",
        "float": "number",
        "boolean": "boolean",
    }
    out = []
    for t in ontology.types.values():
        props = {p: {"type": kinds[k]} for p, k in t.props.items()}
        out.append(
            {
                "name": f"get_{t.name}",
                "description": t.description,
                "input_schema": {
                    "type": "object",
                    "properties": {k: props[k] for k in t.key},
                    "required": t.key,
                },
            }
        )
        if t.key:
            out.append(
                {
                    "name": f"edit_{t.name}",
                    "description": f"Edit a {t.name}; refused if a constraint would break.",
                    "input_schema": {"type": "object", "properties": props, "required": t.key},
                }
            )
    for link in ontology.links.values():
        out.append(
            {
                "name": f"follow_{link.name}",
                "description": f"{link.description} ({link.source} -> {link.target})",
                "input_schema": {
                    "type": "object",
                    "properties": {"from": {"type": "string"}},
                    "required": ["from"],
                },
            }
        )
    return out
