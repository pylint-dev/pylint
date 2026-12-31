# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

"""Check that match statements cover all members of an enum."""

from __future__ import annotations

from collections.abc import Iterator
from typing import TYPE_CHECKING

from astroid import nodes

from pylint.checkers import BaseChecker, utils
from pylint.interfaces import INFERENCE

if TYPE_CHECKING:
    from pylint.lint import PyLinter


_MEMBER_TYPES = {
    ("enum.Enum",): object,
    ("enum.IntEnum",): int,
    ("enum.StrEnum",): str,
    ("builtins.str", "enum.Enum"): str,
    ("builtins.int", "enum.Enum"): int,
}


def _parameter_type(subject: nodes.Name) -> nodes.ClassDef | None:
    """Use only an unambiguous parameter annotation, not a guessed value."""
    _, bindings = subject.lookup(subject.name)
    match bindings:
        case [nodes.AssignName(parent=nodes.Arguments() as args) as parameter]:
            for names, hints in (
                (args.posonlyargs, args.posonlyargs_annotations),
                (args.args, args.annotations),
                (args.kwonlyargs, args.kwonlyargs_annotations),
            ):
                for name, hint in zip(names or (), hints, strict=False):
                    if name is not parameter or hint is None:
                        continue
                    # A local binding can shadow the type in the annotation.
                    if any(
                        n.name in parameter.scope().locals
                        for n in hint.nodes_of_class(nodes.Name)
                    ):
                        return None
                    match utils.infer_all(hint):
                        case [nodes.ClassDef() as cls]:
                            return cls
    return None


def _enum_members(cls: nodes.ClassDef) -> dict[str, str]:
    """Map each member to its first name, or skip enums with uncertain values."""
    bases = tuple(
        base.qname()
        for expr in cls.bases
        for base in utils.infer_all(expr)
        if isinstance(base, nodes.ClassDef)
    )
    member_type = _MEMBER_TYPES.get(bases)
    if (
        member_type is None
        or len(bases) != len(cls.bases)
        or cls.decorators
        or cls.declared_metaclass()
    ):
        return {}

    members: dict[str, str] = {}
    literals: dict[object, str] = {}
    automatic: dict[str, str] = {}
    for statement in cls.body:
        match statement:
            case nodes.Assign(
                targets=[nodes.AssignName(name=name)], value=value
            ) | nodes.AnnAssign(target=nodes.AssignName(name=name), value=value):
                if name.startswith("_"):
                    return {}
            case nodes.FunctionDef(decorators=None) if not statement.name.startswith(
                "_"
            ):
                continue
            case _:
                return {}

        match value:
            case nodes.Name() if value.name in members:
                members[name] = members[value.name]
            case nodes.Const() if isinstance(value.value, member_type):
                members[name] = literals.setdefault(value.value, name)
            case nodes.Call(args=[], keywords=[]):
                match utils.infer_all(value.func):
                    case [nodes.ClassDef() as factory] if (
                        factory.qname() == "enum.auto"
                    ):
                        key = name.lower() if bases == ("enum.StrEnum",) else name
                        members[name] = automatic.setdefault(key, name)
                    case _:
                        return {}
            case _:
                return {}

    # An explicit value could alias a generated one.
    return {} if literals and automatic else members


def _pattern_values(pattern: nodes.Pattern) -> Iterator[nodes.Attribute | None]:
    """Yield value patterns, or None for a catch-all or unsupported pattern."""
    match pattern:
        case nodes.MatchOr():
            for alternative in pattern.patterns:
                yield from _pattern_values(alternative)
        case nodes.MatchAs(pattern=inner) if inner is not None:
            yield from _pattern_values(inner)
        case nodes.MatchValue(value=nodes.Attribute() as value):
            yield value
        case _:
            yield None


class EnumMatchChecker(BaseChecker):
    """Check matches on parameters annotated with an enum."""

    name = "enum-match"
    msgs = {
        "W3801": (
            "Match does not cover %s",
            "non-exhaustive-enum-match",
            "Used when a match on an enum parameter omits one or more members.",
        )
    }

    @utils.only_required_for_messages("non-exhaustive-enum-match")
    def visit_match(self, node: nodes.Match) -> None:
        if not isinstance(node.subject, nodes.Name) or any(
            case.guard for case in node.cases
        ):
            return
        cls = _parameter_type(node.subject)
        if cls is None or not (members := _enum_members(cls)):
            return

        covered = set()
        for case in node.cases:
            for value in _pattern_values(case.pattern):
                if value is None or value.attrname not in members:
                    return
                owner = value.expr
                if not (
                    isinstance(owner, nodes.Name) and owner.name == node.subject.name
                ) and utils.infer_all(owner) != [cls]:
                    return
                covered.add(members[value.attrname])

        missing = [
            f"{cls.name}.{name}"
            for name in dict.fromkeys(members.values())
            if name not in covered
        ]
        if missing:
            self.add_message(
                "non-exhaustive-enum-match",
                node=node,
                args=(", ".join(missing),),
                confidence=INFERENCE,
            )


def register(linter: PyLinter) -> None:
    linter.register_checker(EnumMatchChecker(linter))
