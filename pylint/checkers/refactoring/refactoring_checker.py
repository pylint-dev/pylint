# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

# Errors to fix: remove a line once the file is clean for it
# pyright: reportArgumentType=false
# pyright: reportAttributeAccessIssue=false
# pyright: reportOperatorIssue=false
# pyright: reportReturnType=false

from __future__ import annotations

import collections
import copy
import itertools
import tokenize
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from functools import cached_property, reduce
from re import Pattern
from typing import TYPE_CHECKING, Any, TypeAlias, cast

import astroid
from astroid import bases, nodes, objects
from astroid.util import UninferableBase

from pylint import checkers
from pylint.checkers import utils
from pylint.checkers.base.basic_error_checker import _loop_exits_early
from pylint.checkers.utils import node_frame_class, truncated_dict_suggestion
from pylint.constants import WarningScope
from pylint.graph import get_cycles, get_paths
from pylint.interfaces import HIGH, INFERENCE, Confidence

if TYPE_CHECKING:
    from pylint.lint import PyLinter


NodesWithNestedBlocks: TypeAlias = nodes.Try | nodes.While | nodes.For | nodes.If

# An operand of a comparison we can reason about. A number is held as itself,
# because ``_link_constants`` needs to order it. Everything else is held as the
# text it was written with: ``a``, ``obj.MAX``, ``len(items)``. Ordering never
# needs the value, only the relations between operands, so an expression we
# cannot evaluate is still a perfectly good node. Its text is only ever a bare
# identifier when it *is* a variable, which keeps the two apart.
_ComparisonOperand: TypeAlias = str | int | float
_ComparisonEdge: TypeAlias = tuple[_ComparisonOperand, _ComparisonOperand]

KNOWN_INFINITE_ITERATORS = {"itertools.count", "itertools.cycle"}
BUILTIN_EXIT_FUNCS = frozenset(("quit", "exit"))
_REVERSED_COMPARE = {">": "<", ">=": "<=", "==": "=="}
# Give up above this many distinct operands in one run of comparisons. Both the
# cycle search and the path search are recursive, so a machine-generated
# condition would hit the interpreter's recursion limit and be reported as a
# fatal error. No hand-written condition comes close.
_MAX_COMPARISON_OPERANDS = 64
# Stop adding parts to a suggestion once it is this long.
_MAX_SUGGESTION_LENGTH = 64
# Evaluating one of these can have a side effect or hand back something new,
# so two occurrences of the same text need not be the same value.
_IMPURE_NODES = (
    nodes.Await,
    nodes.Call,
    nodes.NamedExpr,
    nodes.Yield,
    nodes.YieldFrom,
)


def _numeric_operand_value(node: nodes.NodeNG) -> int | float | None:
    """Return the number ``node`` is written as, or ``None``.

    Python has no negative literals: ``-1`` is a minus applied to ``1``, so a
    plain ``Const`` test misses every negative number in the source.
    """
    if isinstance(node, nodes.UnaryOp) and node.op in {"-", "+"}:
        operand_value = _numeric_operand_value(node.operand)
        if operand_value is None:
            return None
        return -operand_value if node.op == "-" else operand_value
    if isinstance(node, nodes.Const) and isinstance(node.value, (int, float)):
        return node.value
    return None


@dataclass
class _ComparisonGraph:
    """Directed graph of operands extracted from a chain of ``and``-ed comparisons.

    ``<`` and ``<=`` are flipped so every inequality edge points from the
    larger operand to the smaller one. This way ``a < b`` and ``b > a``
    produce the same edge (``b -> a``). Equality edges keep their source-order
    direction so ``b == 2`` renders as written.

    Attributes:
        ``edges``: outgoing neighbors of each node.
        ``symbols``: the operator on each ``(left, right)`` edge. One of
            ``>``, ``>=`` or ``==`` once the inequalities have been flipped.
        ``indegree``: number of edges pointing at each node. Nodes with no
            incoming edge are the roots from which path search starts.
        ``frequency``: how many times each edge was contributed by the
            source comparisons. Decremented as paths are extracted so a
            single edge doesn't get rendered twice.
        ``source_count``: how many source-level ``Compare`` statements were
            folded into this graph. Used to tell whether path extraction
            actually shortened the chain.
    """

    edges: dict[_ComparisonOperand, set[_ComparisonOperand]] = field(
        default_factory=lambda: collections.defaultdict(set)
    )
    symbols: dict[_ComparisonEdge, str] = field(default_factory=dict)
    indegree: dict[_ComparisonOperand, int] = field(
        default_factory=lambda: collections.defaultdict(int)
    )
    frequency: dict[_ComparisonEdge, int] = field(
        default_factory=lambda: collections.defaultdict(int)
    )
    source_count: int = 0


CALLS_THAT_COULD_BE_REPLACED_BY_WITH = frozenset(
    (
        "threading.lock.acquire",
        "threading._RLock.acquire",
        "threading.Semaphore.acquire",
        "multiprocessing.managers.BaseManager.start",
        "multiprocessing.managers.SyncManager.start",
    )
)
CALLS_RETURNING_CONTEXT_MANAGERS = frozenset(
    (
        "_io.open",  # regular 'open()' call
        "pathlib.Path.open",
        "pathlib._local.Path.open",  # Python 3.13
        "codecs.open",
        "urllib.request.urlopen",
        "tempfile.NamedTemporaryFile",
        "tempfile.SpooledTemporaryFile",
        "tempfile.TemporaryDirectory",
        "tempfile.TemporaryFile",
        "zipfile.ZipFile",
        "zipfile.PyZipFile",
        "zipfile.ZipFile.open",
        "zipfile.PyZipFile.open",
        "tarfile.TarFile",
        "tarfile.TarFile.open",
        "multiprocessing.context.BaseContext.Pool",
        "subprocess.Popen",
    )
)
CALLS_THAT_SHOULD_USE_GENERATOR = frozenset(
    # 'any', 'all', definitely should use generator, while 'list', 'tuple',
    # 'sum', 'max', and 'min' need to be considered first
    # See https://github.com/pylint-dev/pylint/pull/3309#discussion_r576683109
    # https://github.com/pylint-dev/pylint/pull/6595#issuecomment-1125704244
    # and https://peps.python.org/pep-0289/
    (
        "any",
        "all",
        "sum",
        "max",
        "min",
        "list",
        "tuple",
    )
)


def _if_statement_is_always_returning(
    if_node: nodes.If, returning_node_class: nodes.NodeNG
) -> bool:
    return any(isinstance(node, returning_node_class) for node in if_node.body)


def _except_statement_is_always_returning(
    node: nodes.Try, returning_node_class: nodes.NodeNG
) -> bool:
    """Detect if all except statements return."""
    return all(
        any(isinstance(child, returning_node_class) for child in handler.body)
        for handler in node.handlers
    )


def _is_trailing_comma(tokens: list[tokenize.TokenInfo], index: int) -> bool:
    """Check if the given token is a trailing comma.

    :param tokens: Sequence of modules tokens
    :type tokens: list[tokenize.TokenInfo]
    :param int index: Index of token under check in tokens
    :returns: True if the token is a comma which trails an expression
    :rtype: bool
    """
    token = tokens[index]
    if token.exact_type != tokenize.COMMA:
        return False
    # Must have remaining tokens on the same line such as NEWLINE
    left_tokens = itertools.islice(tokens, index + 1, None)

    more_tokens_on_line = False
    for remaining_token in left_tokens:
        if remaining_token.start[0] == token.start[0]:
            more_tokens_on_line = True
            # If one of the remaining same line tokens is not NEWLINE or COMMENT
            # the comma is not trailing.
            if remaining_token.type not in (tokenize.NEWLINE, tokenize.COMMENT):
                return False

    if not more_tokens_on_line:
        return False

    def get_curline_index_start() -> int:
        """Get the index denoting the start of the current line."""
        for subindex, token in enumerate(reversed(tokens[:index])):
            # See Lib/tokenize.py and Lib/token.py in cpython for more info
            if token.type == tokenize.NEWLINE:
                return index - subindex
        return 0

    curline_start = get_curline_index_start()
    expected_tokens = {"return", "yield"}
    return any(
        "=" in prevtoken.string or prevtoken.string in expected_tokens
        for prevtoken in tokens[curline_start:index]
    )


def _is_inside_context_manager(node: nodes.Call) -> bool:
    frame = node.frame()
    if not isinstance(
        frame, (nodes.FunctionDef, astroid.BoundMethod, astroid.UnboundMethod)
    ):
        return False
    return frame.name == "__enter__" or utils.decorated_with(
        frame, "contextlib.contextmanager"
    )


def _is_a_return_statement(node: nodes.Call) -> bool:
    frame = node.frame()
    for parent in node.node_ancestors():
        if parent is frame:
            break
        if isinstance(parent, nodes.Return):
            return True
    return False


def _is_part_of_with_items(node: nodes.Call) -> bool:
    """Checks if one of the node's parents is a ``nodes.With`` node and that the node
    itself is located somewhere under its ``items``.
    """
    frame = node.frame()
    current = node
    while current != frame:
        if isinstance(current, nodes.With):
            items_start = current.items[0][0].lineno
            items_end = current.items[-1][0].tolineno
            return items_start <= node.lineno <= items_end  # type: ignore[no-any-return]
        current = current.parent
    return False


def _will_be_released_automatically(node: nodes.Call) -> bool:
    """Checks if a call that could be used in a ``with`` statement is used in an
    alternative construct which would ensure that its __exit__ method is called.
    """
    callables_taking_care_of_exit = frozenset(
        (
            "contextlib._BaseExitStack.enter_context",
            "contextlib.ExitStack.enter_context",  # necessary for Python 3.6 compatibility
        )
    )
    if not isinstance(node.parent, nodes.Call):
        return False
    func = utils.safe_infer(node.parent.func)
    if not func:
        return False
    return func.qname() in callables_taking_care_of_exit


def _is_part_of_assignment_target(node: nodes.NodeNG) -> bool:
    """Check whether use of a variable is happening as part of the left-hand
    side of an assignment.

    This requires recursive checking, because destructuring assignment can have
    arbitrarily nested tuples and lists to unpack.
    """
    match node.parent:
        case nodes.Assign():
            return node in node.parent.targets
        case nodes.AugAssign():
            return node == node.parent.target  # type: ignore[no-any-return]
        case nodes.Tuple() | nodes.List():
            return _is_part_of_assignment_target(node.parent)

    return False


def _is_asynchronous_comprehension(comp: nodes.ListComp) -> bool:
    """Check whether a comprehension would become an asynchronous generator.

    That is the case when it uses ``async for``, or awaits anywhere but in its
    outermost iterable, the only part evaluated outside of the generator.
    """
    if any(generator.is_async for generator in comp.generators):
        return True

    outermost_iterable = comp.generators[0].iter
    return any(
        node is not outermost_iterable and not outermost_iterable.parent_of(node)
        for node in comp.nodes_of_class(nodes.Await)
    )


@dataclass
class ConsiderUsingWithStack:
    """Stack for objects that may potentially trigger a R1732 message
    if they are not used in a ``with`` block later on.
    """

    module_scope: dict[str, nodes.NodeNG] = field(default_factory=dict)
    class_scope: dict[str, nodes.NodeNG] = field(default_factory=dict)
    # One stack per function, so that leaving a nested function does not
    # flush the stack of the function around it.
    function_scopes: dict[nodes.FunctionDef, dict[str, nodes.NodeNG]] = field(
        default_factory=dict
    )

    def __iter__(self) -> Iterator[dict[str, nodes.NodeNG]]:
        # Innermost function first, where a shadowing name is defined.
        yield from reversed(self.function_scopes.values())
        yield from (self.class_scope, self.module_scope)

    def get_stack_for_frame(
        self, frame: nodes.FunctionDef | nodes.ClassDef | nodes.Module
    ) -> dict[str, nodes.NodeNG]:
        """Get the stack corresponding to the scope of the given frame."""
        match frame:
            case nodes.FunctionDef():
                return self.function_scopes.setdefault(frame, {})
            case nodes.ClassDef():
                return self.class_scope
        return self.module_scope

    def clear_all(self) -> None:
        """Convenience method to clear all stacks."""
        self.function_scopes.clear()
        self.class_scope.clear()
        self.module_scope.clear()


@dataclass
class _ParameterUsage:
    """How a parameter is used inside the body of its function."""

    attribute_names: set[str] = field(default_factory=set)
    access_count: int = 0
    first_access_line: int | None = None
    only_calls: bool = True
    narrowable: bool = True


#: Exception handlers that would swallow an ``AttributeError`` raised by an
#: attribute access, meaning the access cannot be hoisted out of its ``try``.
_HANDLERS_CATCHING_ATTRIBUTE_ERROR = frozenset(
    {"AttributeError", "Exception", "BaseException"}
)


class RefactoringChecker(checkers.BaseTokenChecker):
    """Looks for code which can be refactored.

    This checker also mixes the astroid and the token approaches
    in order to create knowledge about whether an "else if" node
    is a true "else if" node, or an "elif" node.
    """

    name = "refactoring"

    msgs = {
        "R1701": (
            "Consider merging these isinstance calls to isinstance(%s, (%s))",
            "consider-merging-isinstance",
            "Used when multiple consecutive isinstance calls can be merged into one.",
        ),
        "R1706": (
            "Consider using ternary (%s)",
            "consider-using-ternary",
            "Used when one of known pre-python 2.5 ternary syntax is used.",
        ),
        "R1709": (
            "Boolean expression may be simplified to %s",
            "simplify-boolean-expression",
            "Emitted when redundant pre-python 2.5 ternary syntax is used.",
        ),
        "R1726": (
            'Boolean condition "%s" may be simplified to "%s"',
            "simplifiable-condition",
            "Emitted when a boolean condition is able to be simplified.",
        ),
        "R1727": (
            "Boolean condition '%s' will always evaluate to '%s'",
            "condition-evals-to-constant",
            "Emitted when a boolean condition can be simplified to a constant value.",
        ),
        "R1702": (
            "Too many nested blocks (%s/%s)",
            "too-many-nested-blocks",
            "Used when a function or a method has too many nested "
            "blocks. This makes the code less understandable and "
            "maintainable.",
            {"old_names": [("R0101", "old-too-many-nested-blocks")]},
        ),
        "R1703": (
            "The if statement can be replaced with %s",
            "simplifiable-if-statement",
            "Used when an if statement can be replaced with 'bool(test)'.",
            {"old_names": [("R0102", "old-simplifiable-if-statement")]},
        ),
        "R1704": (
            "Redefining argument with the local name %r",
            "redefined-argument-from-local",
            "Used when a local name is redefining an argument, which might "
            "suggest a potential error. This is taken in account only for "
            "a handful of name binding operations, such as for iteration, "
            "with statement assignment and exception handler assignment.",
        ),
        "R1705": (
            'Unnecessary "%s" after "return", %s',
            "no-else-return",
            "Used in order to highlight an unnecessary block of "
            "code following an if, or a try/except containing a return statement. "
            "As such, it will warn when it encounters an else "
            "following a chain of ifs, all of them containing a "
            "return statement.",
        ),
        "R1707": (
            "Disallow trailing comma tuple",
            "trailing-comma-tuple",
            "In Python, a tuple is actually created by the comma symbol, "
            "not by the parentheses. Unfortunately, one can actually create a "
            "tuple by misplacing a trailing comma, which can lead to potential "
            "weird bugs in your code. You should always use parentheses "
            "explicitly for creating a tuple.",
        ),
        "R1708": (
            "Do not raise StopIteration in generator, use return statement instead",
            "stop-iteration-return",
            "According to PEP479, the raise of StopIteration to end the loop of "
            "a generator may lead to hard to find bugs. This PEP specify that "
            "raise StopIteration has to be replaced by a simple return statement",
            {"scope": WarningScope.NODE},
        ),
        "R1710": (
            "Either all return statements in a function should return an expression, "
            "or none of them should.",
            "inconsistent-return-statements",
            "According to PEP8, if any return statement returns an expression, "
            "any return statements where no value is returned should explicitly "
            "state this as return None, and an explicit return statement "
            "should be present at the end of the function (if reachable)",
        ),
        "R1711": (
            "Useless return at end of function or method",
            "useless-return",
            'Emitted when a single "return" or "return None" statement is found '
            "at the end of function or method definition. This statement can safely be "
            "removed because Python will implicitly return None",
        ),
        "R1712": (
            "Consider using tuple unpacking for swapping variables",
            "consider-swap-variables",
            "You do not have to use a temporary variable in order to "
            'swap variables. Using "tuple unpacking" to directly swap '
            "variables makes the intention more clear.",
        ),
        "R1713": (
            "Consider using str.join(sequence) for concatenating "
            "strings from an iterable",
            "consider-using-join",
            "Using str.join(sequence) is faster, uses less memory "
            "and increases readability compared to for-loop iteration.",
        ),
        "R1714": (
            "Consider merging these comparisons with 'in' by using '%s %sin (%s)'."
            " Use a set instead if elements are hashable.",
            "consider-using-in",
            "To check if a variable is equal to one of many values, "
            'combine the values into a set or tuple and check if the variable is contained "in" it '
            "instead of checking for equality against each of the values. "
            "This is faster and less verbose.",
        ),
        "R1715": (
            "Consider using dict.get for getting values from a dict "
            "if a key is present or a default if not",
            "consider-using-get",
            "Using the builtin dict.get for getting a value from a dictionary "
            "if a key is present or a default if not, is simpler and considered "
            "more idiomatic, although sometimes a bit slower",
        ),
        "R1716": (
            "Simplify chained comparison between the operands: %s",
            "chained-comparison",
            "This message is emitted when pylint encounters boolean operation like "
            '"a < b and b < c", suggesting instead to refactor it to "a < b < c"',
        ),
        "R1717": (
            "Consider using a dictionary comprehension",
            "consider-using-dict-comprehension",
            "Emitted when we detect the creation of a dictionary "
            "using the dict() callable and a transient list. "
            "Although there is nothing syntactically wrong with this code, "
            "it is hard to read and can be simplified to a dict comprehension. "
            "Also it is faster since you don't need to create another "
            "transient list",
        ),
        "R1718": (
            "Consider using a set comprehension",
            "consider-using-set-comprehension",
            "Although there is nothing syntactically wrong with this code, "
            "it is hard to read and can be simplified to a set comprehension. "
            "Also it is faster since you don't need to create another "
            "transient list",
        ),
        "R1719": (
            "The if expression can be replaced with %s",
            "simplifiable-if-expression",
            "Used when an if expression can be replaced with 'bool(test)' "
            "or simply 'test' if the boolean cast is implicit.",
        ),
        "R1720": (
            'Unnecessary "%s" after "raise", %s',
            "no-else-raise",
            "Used in order to highlight an unnecessary block of "
            "code following an if, or a try/except containing a raise statement. "
            "As such, it will warn when it encounters an else "
            "following a chain of ifs, all of them containing a "
            "raise statement.",
        ),
        "R1721": (
            "Unnecessary use of a comprehension, use %s instead.",
            "unnecessary-comprehension",
            "Instead of using an identity comprehension, "
            "consider using the list, dict or set constructor. "
            "It is faster and simpler.",
        ),
        "R1722": (
            "Consider using 'sys.exit' instead",
            "consider-using-sys-exit",
            "Contrary to 'exit()' or 'quit()', 'sys.exit' does not rely on the "
            "site module being available (as the 'sys' module is always available).",
        ),
        "R1723": (
            'Unnecessary "%s" after "break", %s',
            "no-else-break",
            "Used in order to highlight an unnecessary block of "
            "code following an if containing a break statement. "
            "As such, it will warn when it encounters an else "
            "following a chain of ifs, all of them containing a "
            "break statement.",
        ),
        "R1724": (
            'Unnecessary "%s" after "continue", %s',
            "no-else-continue",
            "Used in order to highlight an unnecessary block of "
            "code following an if containing a continue statement. "
            "As such, it will warn when it encounters an else "
            "following a chain of ifs, all of them containing a "
            "continue statement.",
        ),
        "R1725": (
            "Consider using Python 3 style super() without arguments",
            "super-with-arguments",
            "Emitted when calling the super() builtin with the current class "
            "and instance. On Python 3 these arguments are the default and they can be omitted.",
        ),
        "R1728": (
            "Consider using a generator instead '%s(%s)'",
            "consider-using-generator",
            "If your container can be large using "
            "a generator will bring better performance.",
        ),
        "R1729": (
            "Use a generator instead '%s(%s)'",
            "use-a-generator",
            "Comprehension inside of 'any', 'all', 'max', 'min' or 'sum' is unnecessary. "
            "A generator would be sufficient and faster.",
        ),
        "R1730": (
            "Consider using '%s' instead of unnecessary if block",
            "consider-using-min-builtin",
            "Using the min builtin instead of a conditional improves readability and conciseness.",
        ),
        "R1731": (
            "Consider using '%s' instead of unnecessary if block",
            "consider-using-max-builtin",
            "Using the max builtin instead of a conditional improves readability and conciseness.",
        ),
        "R1732": (
            "Consider using 'with' for resource-allocating operations",
            "consider-using-with",
            "Emitted if a resource-allocating assignment or call may be replaced by a 'with' block. "
            "By using 'with' the release of the allocated resources is ensured even in the case "
            "of an exception.",
        ),
        "R1733": (
            "Unnecessary dictionary index lookup, use '%s' instead",
            "unnecessary-dict-index-lookup",
            "Emitted when iterating over the dictionary items (key-item pairs) and accessing the "
            "value by index lookup. "
            "The value can be accessed directly instead.",
        ),
        "R1734": (
            "Consider using [] instead of list()",
            "use-list-literal",
            "Emitted when using list() to create an empty list instead of the literal []. "
            "The literal is faster as it avoids an additional function call.",
        ),
        "R1735": (
            "Consider using '%s' instead of a call to 'dict'.",
            "use-dict-literal",
            "Emitted when using dict() to create a dictionary instead of a literal '{ ... }'. "
            "The literal is faster as it avoids an additional function call.",
        ),
        "R1736": (
            "Unnecessary list index lookup, use '%s' instead",
            "unnecessary-list-index-lookup",
            "Emitted when iterating over an enumeration and accessing the "
            "value by index lookup. "
            "The value can be accessed directly instead.",
        ),
        "R1737": (
            "Use 'yield from' directly instead of yielding each element one by one",
            "use-yield-from",
            "Yielding directly from the iterator is faster and arguably cleaner code than yielding each element "
            "one by one in the loop.",
        ),
        "R1738": (
            "Simplify chained comparison cycle to equality between the operands: %s",
            "chained-comparison-all-equal",
            "Emitted when the operands of a boolean condition form a cycle of weak "
            "inequalities (``<=`` or ``>=``). The condition is equivalent to checking "
            "that all the operands are equal.",
        ),
        "R1739": (
            "This comparison always evaluates to False",
            "impossible-comparison",
            "Emitted when a boolean condition contains a chain of comparisons that "
            "is logically contradictory and can never be true (e.g. ``a > b and b > a``).",
        ),
        "R1740": (
            "Parameter '%s' is only used as '%s.%s'; consider accepting the attribute value directly",
            "consider-narrowing-parameter",
            "Emitted when a function or method parameter is only ever used to access a "
            "single attribute, meaning the function could accept that attribute's value "
            "directly and reduce coupling with the caller.",
        ),
    }
    options = (
        (
            "max-nested-blocks",
            {
                "default": 5,
                "type": "int",
                "metavar": "<int>",
                "help": "Maximum number of nested blocks for function / method body",
            },
        ),
        (
            "never-returning-functions",
            {
                "default": ("sys.exit", "argparse.parse_error"),
                "type": "csv",
                "metavar": "<members names>",
                "help": "Complete name of functions that never returns. When checking "
                "for inconsistent-return-statements if a never returning function is "
                "called then it will be considered as an explicit return statement "
                "and no message will be printed.",
            },
        ),
        (
            "suggest-join-with-non-empty-separator",
            {
                "default": True,
                "type": "yn",
                "metavar": "<y or n>",
                "help": (
                    "Let 'consider-using-join' be raised when the separator to "
                    "join on would be non-empty (resulting in expected fixes "
                    'of the type: ``"- " + "\n- ".join(items)``)'
                ),
            },
        ),
        (
            "ignored-function-names",
            {
                "default": "",
                "type": "regexp",
                "metavar": "<regexp>",
                "help": (
                    "Regular expression matching names of functions or methods "
                    "whose signature is imposed by a convention or a protocol "
                    "(for example visitor callbacks such as '(visit|leave)_.*'), "
                    "and that 'consider-narrowing-parameter' should not be "
                    "raised for."
                ),
            },
        ),
        (
            "suggest-narrowing-public-parameters",
            {
                "default": False,
                "type": "yn",
                "metavar": "<y or n>",
                "help": (
                    "Let 'consider-narrowing-parameter' be raised for public "
                    "functions and methods too. By default only private (single "
                    "leading underscore) and nested functions are checked, "
                    "because narrowing a public signature is a breaking change "
                    "for callers."
                ),
            },
        ),
    )

    def __init__(self, linter: PyLinter) -> None:
        super().__init__(linter)
        self._return_nodes: dict[nodes.FunctionDef, list[nodes.Return]] = {}
        self._consider_using_with_stack = ConsiderUsingWithStack()
        self._init()
        self._never_returning_functions: set[str] = set()
        self._suggest_join_with_non_empty_separator: bool = False
        self._escaped_names_module: nodes.Module | None = None
        self._escaped_names: frozenset[str] = frozenset()
        self._locally_overridden_methods: frozenset[tuple[nodes.ClassDef, str]] = (
            frozenset()
        )

    def _init(self) -> None:
        self._nested_blocks: list[NodesWithNestedBlocks] = []
        self._elifs: list[tuple[int, int]] = []
        self._reported_swap_nodes: set[nodes.NodeNG] = set()
        self._can_simplify_bool_op: bool = False
        self._consider_using_with_stack.clear_all()
        self._return_nodes.clear()

    def open(self) -> None:
        # do this in open since config not fully initialized in __init__
        self._never_returning_functions = set(
            self.linter.config.never_returning_functions
        )
        self._suggest_join_with_non_empty_separator = (
            self.linter.config.suggest_join_with_non_empty_separator
        )

    @cached_property
    def _dummy_rgx(self) -> Pattern[str]:
        return self.linter.config.dummy_variables_rgx  # type: ignore[no-any-return]

    @staticmethod
    def _is_bool_const(node: nodes.Return | nodes.Assign) -> bool:
        return isinstance(node.value, nodes.Const) and isinstance(
            node.value.value, bool
        )

    def _is_actual_elif(self, node: nodes.If | nodes.Try) -> bool:
        """Check if the given node is an actual elif.

        This is a problem we're having with the builtin ast module,
        which splits `elif` branches into a separate if statement.
        Unfortunately we need to know the exact type in certain
        cases.
        """
        match node.parent:
            case nodes.If(orelse=[n]) if n == node:
                # current if node must directly follow an "else"
                if (node.lineno, node.col_offset) in self._elifs:
                    return True
        return False

    def _check_simplifiable_if(self, node: nodes.If) -> None:
        """Check if the given if node can be simplified.

        The if statement can be reduced to a boolean expression
        in some cases. For instance, if there are two branches
        and both of them return a boolean value that depends on
        the result of the statement's test, then this can be reduced
        to `bool(test)` without losing any functionality.
        """
        if self._is_actual_elif(node):
            # Not interested in if statements with multiple branches.
            return
        match node:
            case nodes.If(body=[first_branch], orelse=[else_branch]):
                pass
            case _:
                return

        # Check if both branches can be reduced.
        match first_branch:
            case nodes.Return():
                if not isinstance(else_branch, nodes.Return):
                    return
                first_branch_is_bool = self._is_bool_const(first_branch)
                else_branch_is_bool = self._is_bool_const(else_branch)
                reduced_to = "'return bool(test)'"
            case nodes.Assign():
                if not isinstance(else_branch, nodes.Assign):
                    return

                # Check if we assign to the same value
                first_branch_targets = [
                    target.name
                    for target in first_branch.targets
                    if isinstance(target, nodes.AssignName)
                ]
                else_branch_targets = [
                    target.name
                    for target in else_branch.targets
                    if isinstance(target, nodes.AssignName)
                ]
                if not (first_branch_targets and else_branch_targets):
                    return
                if sorted(first_branch_targets) != sorted(else_branch_targets):
                    return

                first_branch_is_bool = self._is_bool_const(first_branch)
                else_branch_is_bool = self._is_bool_const(else_branch)
                reduced_to = "'var = bool(test)'"
            case _:
                return

        if not (first_branch_is_bool and else_branch_is_bool):
            return
        if not first_branch.value.value:
            # This is a case that can't be easily simplified and
            # if it can be simplified, it will usually result in a
            # code that's harder to understand and comprehend.
            # Let's take for instance `arg and arg <= 3`. This could theoretically be
            # reduced to `not arg or arg > 3`, but the net result is that now the
            # condition is harder to understand, because it requires understanding of
            # an extra clause:
            #   * first, there is the negation of truthness with `not arg`
            #   * the second clause is `arg > 3`, which occurs when arg has a
            #     a truth value, but it implies that `arg > 3` is equivalent
            #     with `arg and arg > 3`, which means that the user must
            #     think about this assumption when evaluating `arg > 3`.
            #     The original form is easier to grasp.
            return

        self.add_message("simplifiable-if-statement", node=node, args=(reduced_to,))

    def process_tokens(self, tokens: list[tokenize.TokenInfo]) -> None:
        # Optimization flag because '_is_trailing_comma' is costly: True if
        # "trailing-comma-tuple" is enabled for the file, or once a pragma enables it.
        check_trailing_comma = self.linter.is_message_enabled("trailing-comma-tuple")
        # Process tokens and look for 'if' or 'elif'
        for index, token in enumerate(tokens):
            token_string = token[1]
            if (
                not check_trailing_comma
                and token_string.startswith("#")
                # We have at least 1 '#' (one char) at the start of the token
                and "pylint:" in token_string[1:]
                # We have at least '#' 'pylint' ( + ':') (8 chars) at the start of the token
                and "enable" in token_string[8:]
                # We have at least '#', 'pylint', ( + ':'), 'enable' (+ '=') (15 chars) at
                # the start of the token
                and any(
                    c in token_string[15:] for c in ("trailing-comma-tuple", "R1707")
                )
            ):
                # Way to not have to check if "trailing-comma-tuple" is enabled or
                # disabled on each line: Any enable for it during tokenization and
                # we'll start using the costly '_is_trailing_comma' to check if we
                # need to raise the message. We still won't raise if it's disabled
                # again due to the usual generic message control handling later.
                check_trailing_comma = True
            if token_string == "elif":
                # AST exists by the time process_tokens is called, so
                # it's safe to assume tokens[index+1] exists.
                # tokens[index+1][2] is the elif's position as
                # reported by CPython and PyPy,
                # token[2] is the actual position and also is
                # reported by IronPython.
                self._elifs.extend([token[2], tokens[index + 1][2]])
            elif (
                check_trailing_comma
                and token_string == ","
                and _is_trailing_comma(tokens, index)
            ):
                # If "trailing-comma-tuple" is enabled globally we always check _is_trailing_comma
                # it might be for nothing if there's a local disable, or if the message control is
                # not enabling 'trailing-comma-tuple', but the alternative is having to check if
                # it's enabled for a line each line (just to avoid calling '_is_trailing_comma').
                self.add_message(
                    "trailing-comma-tuple", line=token.start[0], confidence=HIGH
                )

    @utils.only_required_for_messages("consider-using-with")
    def leave_module(self, _: nodes.Module) -> None:
        # check for context managers that have been created but not used
        self._emit_consider_using_with_if_needed(
            self._consider_using_with_stack.module_scope
        )
        self._init()

    @utils.only_required_for_messages("too-many-nested-blocks", "no-else-return")
    def visit_try(self, node: nodes.Try) -> None:
        self._check_nested_blocks(node)

        self._check_superfluous_else_return(node)
        self._check_superfluous_else_raise(node)

    visit_while = visit_try

    def _check_redefined_argument_from_local(self, name_node: nodes.AssignName) -> None:
        if self._dummy_rgx and self._dummy_rgx.match(name_node.name):
            return
        if not name_node.lineno:
            # Unknown position, maybe it is a manually built AST?
            return

        scope = name_node.scope()
        if not isinstance(scope, nodes.FunctionDef):
            return

        for defined_argument in scope.args.nodes_of_class(
            nodes.AssignName, skip_klass=(nodes.Lambda,)
        ):
            if defined_argument.name == name_node.name:
                self.add_message(
                    "redefined-argument-from-local",
                    node=name_node,
                    args=(name_node.name,),
                )

    @utils.only_required_for_messages(
        "redefined-argument-from-local",
        "too-many-nested-blocks",
        "unnecessary-dict-index-lookup",
        "unnecessary-list-index-lookup",
    )
    def visit_for(self, node: nodes.For) -> None:
        self._check_nested_blocks(node)
        self._check_unnecessary_dict_index_lookup(node)
        self._check_unnecessary_list_index_lookup(node)

        for name in node.target.nodes_of_class(nodes.AssignName):
            self._check_redefined_argument_from_local(name)

    visit_asyncfor = visit_for

    @utils.only_required_for_messages("redefined-argument-from-local")
    def visit_excepthandler(self, node: nodes.ExceptHandler) -> None:
        if node.name and isinstance(node.name, nodes.AssignName):
            self._check_redefined_argument_from_local(node.name)

    @utils.only_required_for_messages(
        "redefined-argument-from-local", "consider-using-with"
    )
    def visit_with(self, node: nodes.With) -> None:
        for var, names in node.items:
            if isinstance(var, nodes.Name):
                for stack in self._consider_using_with_stack:
                    # We don't need to restrict the stacks we search to the current scope and
                    # outer scopes, as e.g. the function_scope stack will be empty when we
                    # check a ``with`` on the class level.
                    if var.name in stack:
                        del stack[var.name]
                        break
            if not names:
                continue
            for name in names.nodes_of_class(nodes.AssignName):
                self._check_redefined_argument_from_local(name)

    visit_asyncwith = visit_with

    def _check_superfluous_else(
        self,
        node: nodes.If | nodes.Try,
        msg_id: str,
        returning_node_class: nodes.NodeNG,
    ) -> None:
        if isinstance(node, nodes.Try) and node.finalbody:
            # Not interested in try/except/else/finally statements.
            return

        if not node.orelse:
            # Not interested in if/try statements without else.
            return

        if self._is_actual_elif(node):
            # Not interested in elif nodes; only if
            return

        if (
            isinstance(node, nodes.If)
            and _if_statement_is_always_returning(node, returning_node_class)
        ) or (
            isinstance(node, nodes.Try)
            and not node.finalbody
            and _except_statement_is_always_returning(node, returning_node_class)
        ):
            orelse = node.orelse[0]
            if (orelse.lineno, orelse.col_offset) in self._elifs:
                args = ("elif", 'replace only that "elif" with "if"')
            else:
                args = ("else", 'remove the "else" and de-indent the code inside it')
            self.add_message(msg_id, node=node, args=args, confidence=HIGH)

    def _check_superfluous_else_return(self, node: nodes.If) -> None:
        return self._check_superfluous_else(
            node, msg_id="no-else-return", returning_node_class=nodes.Return
        )

    def _check_superfluous_else_raise(self, node: nodes.If) -> None:
        return self._check_superfluous_else(
            node, msg_id="no-else-raise", returning_node_class=nodes.Raise
        )

    def _check_superfluous_else_break(self, node: nodes.If) -> None:
        return self._check_superfluous_else(
            node, msg_id="no-else-break", returning_node_class=nodes.Break
        )

    def _check_superfluous_else_continue(self, node: nodes.If) -> None:
        return self._check_superfluous_else(
            node, msg_id="no-else-continue", returning_node_class=nodes.Continue
        )

    @staticmethod
    def _type_and_name_are_equal(node_a: Any, node_b: Any) -> bool:
        match (node_a, node_b):
            case (
                [nodes.Name(name=a), nodes.Name(name=b)]
                | [nodes.AssignName(name=a), nodes.AssignName(name=b)]
                | [nodes.Const(value=a), nodes.Const(value=b)]
            ):
                return a == b  # type: ignore[no-any-return]
        return False

    def _is_dict_get_block(self, node: nodes.If) -> bool:
        match node:
            case nodes.If(
                test=nodes.Compare() as test,
                body=[
                    nodes.Assign(
                        targets=[nodes.AssignName()],
                        value=nodes.Subscript(slice=slice_value, value=value),
                    )
                ],
            ):
                # "if <compare node>"
                # Does not have a single statement in the guard's body
                # Look for a single variable assignment on the LHS and a subscript on RHS
                pass
            case _:
                return False

        # The subscript's slice needs to be the same as the test variable.
        if not (
            self._type_and_name_are_equal(value, test.ops[0][1])
            and self._type_and_name_are_equal(slice_value, test.left)
        ):
            return False

        # The object needs to be a dictionary instance
        return isinstance(utils.safe_infer(test.ops[0][1]), nodes.Dict)

    def _check_consider_get(self, node: nodes.If) -> None:
        if not self._is_dict_get_block(node):
            return
        match node:
            case nodes.If(orelse=[]):
                self.add_message("consider-using-get", node=node)
            case nodes.If(
                body=[nodes.Assign(targets=[t1])], orelse=[nodes.Assign(targets=[t2])]
            ) if self._type_and_name_are_equal(t1, t2):
                self.add_message("consider-using-get", node=node)

    @utils.only_required_for_messages(
        "too-many-nested-blocks",
        "simplifiable-if-statement",
        "no-else-return",
        "no-else-raise",
        "no-else-break",
        "no-else-continue",
        "consider-using-get",
        "consider-using-min-builtin",
        "consider-using-max-builtin",
    )
    def visit_if(self, node: nodes.If) -> None:
        self._check_simplifiable_if(node)
        self._check_nested_blocks(node)
        self._check_superfluous_else_return(node)
        self._check_superfluous_else_raise(node)
        self._check_superfluous_else_break(node)
        self._check_superfluous_else_continue(node)
        self._check_consider_get(node)
        self._check_consider_using_min_max_builtin(node)

    def _check_consider_using_min_max_builtin(self, node: nodes.If) -> None:
        """Check if the given if node can be refactored as a min/max python builtin."""
        # This function is written expecting a test condition of form:
        #  if a < b: # [consider-using-max-builtin]
        #    a = b
        #  if a > b: # [consider-using-min-builtin]
        #    a = b
        if self._is_actual_elif(node) or node.orelse:
            # Not interested in if statements with multiple branches.
            return

        if len(node.body) != 1:
            return

        def get_node_name(node: nodes.NodeNG) -> str:
            """Obtain simplest representation of a node as a string."""
            if isinstance(node, nodes.Name):
                return node.name  # type: ignore[no-any-return]
            if isinstance(node, nodes.Const):
                return str(node.value)
            # this is a catch-all for nodes that are not of type Name or Const
            # extremely helpful for Call or BinOp
            return node.as_string()  # type: ignore[no-any-return]

        match node:
            case nodes.If(
                test=nodes.Compare(left=left, ops=[[operator, right_statement]]),
                body=[
                    nodes.Assign(
                        targets=[nodes.AssignName() | nodes.AssignAttr() as target],
                        value=value,
                    ),
                    *_,
                ],
            ) if not isinstance(left, nodes.Subscript):
                # Assign body line has one requirement and that is the assign target
                # is of type name or attribute. Attribute referring to NamedTuple.x perse.
                # So we have to check that target is of these types
                pass
            case _:
                return

        target_assignation = get_node_name(target)
        body_value = get_node_name(value)
        left_operand = get_node_name(left)
        right_statement_value = get_node_name(right_statement)

        if left_operand == target_assignation:
            # statement is in expected form
            pass
        elif right_statement_value == target_assignation:
            # statement is in reverse form
            operator = utils.get_inverse_comparator(operator)
        else:
            return

        if body_value not in (right_statement_value, left_operand):
            return

        match operator:
            case "<" | "<=":
                reduced_to = (
                    f"{target_assignation} = max({target_assignation}, {body_value})"
                )
                self.add_message(
                    "consider-using-max-builtin", node=node, args=(reduced_to,)
                )
            case ">" | ">=":
                reduced_to = (
                    f"{target_assignation} = min({target_assignation}, {body_value})"
                )
                self.add_message(
                    "consider-using-min-builtin", node=node, args=(reduced_to,)
                )

    @utils.only_required_for_messages("simplifiable-if-expression")
    def visit_ifexp(self, node: nodes.IfExp) -> None:
        self._check_simplifiable_ifexp(node)

    def _check_simplifiable_ifexp(self, node: nodes.IfExp) -> None:
        match node:
            case nodes.IfExp(
                body=nodes.Const(value=bool() as body_value),
                orelse=nodes.Const(value=bool() as orelse_value),
            ):
                pass
            case _:
                return

        if isinstance(node.test, nodes.Compare):
            test_reduced_to = "test"
        else:
            test_reduced_to = "bool(test)"

        match (body_value, orelse_value):
            case [True, False]:
                reduced_to = f"'{test_reduced_to}'"
            case [False, True]:
                reduced_to = "'not test'"
            case _:
                return

        self.add_message("simplifiable-if-expression", node=node, args=(reduced_to,))

    @utils.only_required_for_messages(
        "too-many-nested-blocks",
        "inconsistent-return-statements",
        "useless-return",
        "consider-using-with",
        "consider-narrowing-parameter",
    )
    def leave_functiondef(self, node: nodes.FunctionDef) -> None:
        # check left-over nested blocks stack
        self._emit_nested_blocks_message_if_needed(self._nested_blocks)
        # new scope = reinitialize the stack of nested blocks
        self._nested_blocks = []
        # check consistent return statements
        self._check_consistent_returns(node)
        # check for single return or return None at the end
        self._check_return_at_the_end(node)
        del self._return_nodes[node]
        # check for context managers that have been created but not used
        self._emit_consider_using_with_if_needed(
            self._consider_using_with_stack.function_scopes.pop(node, {})
        )
        self._check_narrowable_parameters(node)

    def _analyze_module_for_narrowing(self, module: nodes.Module) -> None:
        """Compute and cache the module-wide facts used by the narrowing check.

        - names referenced without being called: a function passed as a
          callback ('handler.addFilter(my_filter)', 'callbacks.append(fix)',
          registration in a dict...) has its signature imposed by whoever
          ends up calling it;
        - methods overridden by a subclass of the same module: narrowing the
          base method would break the polymorphic call sites shared with its
          overrides.
        """
        if module is self._escaped_names_module:
            return
        escaped = set()
        for child in module.nodes_of_class((nodes.Name, nodes.Attribute)):
            parent = child.parent
            if isinstance(parent, nodes.Call) and parent.func is child:
                continue  # a direct call is not an escaping reference
            escaped.add(child.name if isinstance(child, nodes.Name) else child.attrname)
        overridden: set[tuple[nodes.ClassDef, str]] = set()
        for klass in module.nodes_of_class(nodes.ClassDef):
            try:
                ancestors = list(klass.ancestors())
            except astroid.AstroidError:  # pragma: no cover
                continue
            for method in klass.mymethods():
                for ancestor in ancestors:
                    if method.name in ancestor.locals:
                        overridden.add((ancestor, method.name))
        self._escaped_names_module = module
        self._escaped_names = frozenset(escaped)
        self._locally_overridden_methods = frozenset(overridden)

    def _name_escapes_module(self, node: nodes.FunctionDef) -> bool:
        self._analyze_module_for_narrowing(node.root())
        return node.name in self._escaped_names

    @staticmethod
    def _handler_catches_attribute_error(handler: nodes.ExceptHandler) -> bool:
        if handler.type is None:  # bare 'except:'
            return True
        types = (
            handler.type.elts
            if isinstance(handler.type, nodes.Tuple)
            else [handler.type]
        )
        for type_node in types:
            name = (
                type_node.name
                if isinstance(type_node, nodes.Name)
                else (
                    type_node.attrname
                    if isinstance(type_node, nodes.Attribute)
                    else None
                )
            )
            if name in _HANDLERS_CATCHING_ATTRIBUTE_ERROR:
                return True
        return False

    @classmethod
    def _access_guarded_against_attribute_error(
        cls, access: nodes.Name, func: nodes.FunctionDef
    ) -> bool:
        """Check if the access is in a 'try' that would catch AttributeError.

        Such code treats the attribute as possibly missing: hoisting the
        access out of the function would move the failure past the guard.
        """
        current: nodes.NodeNG = access
        parent = current.parent
        while parent is not None and current is not func:
            if isinstance(parent, (nodes.Try, nodes.TryStar)) and (
                current in parent.body
            ):
                if any(
                    cls._handler_catches_attribute_error(handler)
                    for handler in parent.handlers
                ):
                    return True
            current, parent = parent, parent.parent
        return False

    def _signature_is_imposed(self, node: nodes.FunctionDef) -> bool:
        """Check whether the function is not free to change its signature."""
        ignored_names = self.linter.config.ignored_function_names
        if ignored_names and ignored_names.pattern and ignored_names.match(node.name):
            return True
        # Reuse the callback naming convention of 'unused-argument': callbacks
        # have their signature imposed by their caller.
        if any(
            node.name.startswith(cb) or node.name.endswith(cb)
            for cb in self.linter.config.callbacks
        ):
            return True
        # A decorator other than staticmethod/classmethod may register the
        # function somewhere or impose its signature (property, overload,
        # singledispatch, abstractmethod, framework routes...).
        if node.decorators and not all(
            isinstance(decorator, nodes.Name)
            and decorator.name in {"staticmethod", "classmethod"}
            for decorator in node.decorators.nodes
        ):
            return True
        if node.is_method():
            klass = node.parent.frame()
            if node.name in utils.PYMETHODS and node.name not in {
                "__init__",
                "__new__",
            }:
                return True
            if (
                node.is_abstract()
                or utils.overrides_a_method(klass, node.name)
                or utils.is_protocol_class(klass)
            ):
                return True
            self._analyze_module_for_narrowing(node.root())
            if (klass, node.name) in self._locally_overridden_methods:
                # A subclass of the same module overrides this method:
                # narrowing the base would break the polymorphic call sites.
                return True
        return self._name_escapes_module(node)

    @classmethod
    def _narrowable_parameter_usages(
        cls, node: nodes.FunctionDef, candidates: dict[str, nodes.AssignName]
    ) -> dict[str, _ParameterUsage]:
        """Collect how each candidate parameter is used in the function body."""
        usages = {name: _ParameterUsage() for name in candidates}
        for child in node.nodes_of_class((nodes.Name, nodes.AssignName, nodes.DelName)):
            usage = usages.get(child.name)
            if usage is None or not usage.narrowable:
                continue
            if isinstance(child, (nodes.AssignName, nodes.DelName)):
                # Rebinding or deleting the name ('param = ...', 'for param
                # in ...', 'with ... as param', walrus, 'del param'...)
                # disqualifies it, but the parameter's own definition in the
                # signature does not.
                if child.parent is not node.args and child.scope() is node:
                    usage.narrowable = False
            else:
                if child.lookup(child.name)[0] is not node:
                    continue
                parent = child.parent
                if isinstance(parent, nodes.Attribute) and parent.expr is child:
                    usage.attribute_names.add(parent.attrname)
                    usage.access_count += 1
                    if usage.first_access_line is None:
                        usage.first_access_line = child.fromlineno
                    else:
                        usage.first_access_line = min(
                            usage.first_access_line, child.fromlineno
                        )
                    usage.only_calls = usage.only_calls and (
                        isinstance(parent.parent, nodes.Call)
                        and parent.parent.func is parent
                    )
                    if cls._access_guarded_against_attribute_error(child, node):
                        # The code treats the attribute as possibly missing:
                        # hoisting the access out of the 'try' would move the
                        # failure past the guard.
                        usage.narrowable = False
                else:
                    # Bare use, or a store/delete on the attribute
                    # ('param.value = ...'): the whole object is needed.
                    usage.narrowable = False
        return usages

    @utils.only_required_for_messages("consider-narrowing-parameter")
    def _check_narrowable_parameters(self, node: nodes.FunctionDef) -> None:
        """Check for parameters that are only ever used through a single attribute.

        Such a parameter couples the function to a composite object when it only
        needs one piece of it: the function could accept the attribute's value
        directly instead.
        """
        if not self.linter.config.suggest_narrowing_public_parameters:
            # Only private and nested functions are checked by default:
            # narrowing a public signature is a breaking change for callers.
            is_private = node.name.startswith("_") and not (
                node.name.startswith("__") and node.name.endswith("__")
            )
            if not is_private and not isinstance(
                node.parent.frame(), nodes.FunctionDef
            ):
                return
        if self._signature_is_imposed(node):
            return
        ignored_arguments = self.linter.config.ignored_argument_names
        candidates: dict[str, nodes.AssignName] = {}
        skip_first = node.is_method() and node.type != "staticmethod"
        positional = node.args.posonlyargs + node.args.args
        for index, argument in enumerate(positional):
            if skip_first and index == 0:
                continue  # self or cls
            if argument.name in {"self", "cls"}:
                # Follows the method convention even outside a class body
                # (closure capture with 'self=self', function attached to a
                # class later...).
                continue
            candidates[argument.name] = argument
        for argument in node.args.kwonlyargs:
            candidates[argument.name] = argument
        if ignored_arguments is not None:
            for name in list(candidates):
                if ignored_arguments.match(name):
                    del candidates[name]
        if not candidates:
            return
        usages = self._narrowable_parameter_usages(node, candidates)
        earliest_return = min(
            (
                ret.fromlineno
                for ret in node.nodes_of_class(
                    nodes.Return, skip_klass=(nodes.FunctionDef, nodes.Lambda)
                )
            ),
            default=None,
        )
        for name, usage in usages.items():
            if not usage.narrowable or len(usage.attribute_names) != 1:
                continue
            if usage.access_count < 2:
                # A single access is a weak signal: short adapter functions
                # implementing a duck-typed interface (e.g. 'filter(record)'
                # for the logging framework) often look exactly like this.
                continue
            if (
                earliest_return is not None
                and usage.first_access_line is not None
                and earliest_return < usage.first_access_line
            ):
                # An exit point precedes every access: narrowing would make
                # the attribute access unconditional at the call site, which
                # changes behavior when the attribute is a property with side
                # effects (e.g. one that lazily creates an object).
                continue
            if usage.only_calls:
                # Every access immediately calls the attribute: suggesting to
                # pass the bound method around would not improve the code.
                continue
            self.add_message(
                "consider-narrowing-parameter",
                node=candidates[name],
                args=(name, name, usage.attribute_names.pop()),
                confidence=HIGH,
            )

    leave_asyncfunctiondef = leave_functiondef

    @utils.only_required_for_messages("consider-using-with")
    def leave_classdef(self, _: nodes.ClassDef) -> None:
        # check for context managers that have been created but not used
        self._emit_consider_using_with_if_needed(
            self._consider_using_with_stack.class_scope
        )
        self._consider_using_with_stack.class_scope.clear()

    @utils.only_required_for_messages("stop-iteration-return")
    def visit_raise(self, node: nodes.Raise) -> None:
        self._check_stop_iteration_inside_generator(node)

    def _check_stop_iteration_inside_generator(self, node: nodes.Raise) -> None:
        """Check if an exception of type StopIteration is raised inside a generator."""
        frame = node.frame()
        if not (isinstance(frame, nodes.FunctionDef) and frame.is_generator()):
            return
        if utils.node_ignores_exception(node, StopIteration):
            return
        if not node.exc:
            return
        exc = utils.safe_infer(node.exc)
        if not isinstance(exc, (bases.Instance, nodes.ClassDef)):
            return
        if self._check_exception_inherit_from_stopiteration(exc):
            self.add_message("stop-iteration-return", node=node, confidence=INFERENCE)

    @staticmethod
    def _check_exception_inherit_from_stopiteration(
        exc: nodes.ClassDef | bases.Instance,
    ) -> bool:
        """Return True if the exception node in argument inherit from StopIteration."""
        stopiteration_qname = f"{utils.EXCEPTIONS_MODULE}.StopIteration"
        # A class that lost its MRO still knows its bases, and they are all this
        # lookup needs, so ``ancestors()`` keeps the message the MRO cannot give.
        ancestors = utils.safe_mro(exc) or exc.ancestors()
        return any(_class.qname() == stopiteration_qname for _class in ancestors)

    def _check_consider_using_comprehension_constructor(self, node: nodes.Call) -> None:
        match node:
            case nodes.Call(
                func=nodes.Name(name=name), args=[nodes.ListComp(elt=element), *_]
            ):
                pass
            case _:
                return
        match name:
            case "dict":
                if isinstance(element, nodes.Call):
                    return

                # ``dict([*pair_list for pair_list in pairs])`` (PEP 798)
                # flattens its argument, so it is not equivalent to a
                # key/value dict comprehension.
                if isinstance(element, nodes.Starred):
                    return

                # If we have an `IfExp` here where both the key AND value
                # are different, then don't raise the issue. See #5588
                if (
                    isinstance(element, nodes.IfExp)
                    and isinstance(element.body, (nodes.Tuple, nodes.List))
                    and len(element.body.elts) == 2
                    and isinstance(element.orelse, (nodes.Tuple, nodes.List))
                    and len(element.orelse.elts) == 2
                ):
                    key1, value1 = element.body.elts
                    key2, value2 = element.orelse.elts
                    if (
                        key1.as_string() != key2.as_string()
                        and value1.as_string() != value2.as_string()
                    ):
                        return

                message_name = "consider-using-dict-comprehension"
                self.add_message(message_name, node=node)
            case "set":
                message_name = "consider-using-set-comprehension"
                self.add_message(message_name, node=node)

    def _check_consider_using_generator(self, node: nodes.Call) -> None:
        match node:
            case nodes.Call(
                func=nodes.Name(name=call_name), args=[nodes.ListComp() as comp]
            ) if (call_name in CALLS_THAT_SHOULD_USE_GENERATOR):
                # functions in checked_calls take exactly one positional argument
                # check whether the argument is list comprehension
                pass
            case _:
                return

        if _is_asynchronous_comprehension(comp):
            # The generator expression would be an asynchronous generator,
            # which none of these functions can consume.
            return

        inside_comp = comp.as_string()[1:-1]  # remove square brackets '[]'
        if node.keywords:
            inside_comp = f"({inside_comp})"
            inside_comp += ", "
            inside_comp += ", ".join(kw.as_string() for kw in node.keywords)
        message_name = (
            "use-a-generator"
            if call_name in {"any", "all"}
            else "consider-using-generator"
        )
        self.add_message(
            message_name,
            node=node,
            args=(call_name, inside_comp),
            confidence=HIGH,
        )

    @utils.only_required_for_messages(
        "stop-iteration-return",
        "consider-using-dict-comprehension",
        "consider-using-set-comprehension",
        "consider-using-sys-exit",
        "super-with-arguments",
        "consider-using-generator",
        "consider-using-with",
        "use-list-literal",
        "use-dict-literal",
        "use-a-generator",
    )
    def visit_call(self, node: nodes.Call) -> None:
        self._check_raising_stopiteration_in_generator_next_call(node)
        self._check_consider_using_comprehension_constructor(node)
        self._check_quit_exit_call(node)
        self._check_super_with_arguments(node)
        self._check_consider_using_generator(node)
        self._check_consider_using_with(node)
        self._check_use_list_literal(node)
        self._check_use_dict_literal(node)

    @utils.only_required_for_messages("use-yield-from")
    def visit_yield(self, node: nodes.Yield) -> None:
        match node:
            case nodes.Yield(
                value=nodes.Name(name=name),
                parent=nodes.Expr(
                    parent=nodes.For(
                        target=nodes.AssignName(name=target_name),
                        body=[_],
                    ) as loop_node
                ),
            ) if (
                not isinstance(loop_node, nodes.AsyncFor) and target_name == name
            ):
                pass
            case _:
                # Avoid a false positive if the return value from `yield` is used,
                # (such as via Assign, AugAssign, etc).
                return

        if isinstance(node.frame(), nodes.AsyncFunctionDef):
            return

        self.add_message("use-yield-from", node=loop_node, confidence=HIGH)

    @staticmethod
    def _has_exit_in_scope(scope: nodes.LocalsDictNodeNG) -> bool:
        exit_func = scope.locals.get("exit")
        return bool(
            exit_func and isinstance(exit_func[0], (nodes.ImportFrom, nodes.Import))
        )

    def _check_quit_exit_call(self, node: nodes.Call) -> None:
        match node.func:
            case nodes.Name(name=name) if name in BUILTIN_EXIT_FUNCS:
                # If we have `exit` imported from `sys` in the current or global scope,
                # exempt this instance.
                local_scope = node.scope()
                if self._has_exit_in_scope(local_scope) or self._has_exit_in_scope(
                    node.root()
                ):
                    return
                self.add_message("consider-using-sys-exit", node=node, confidence=HIGH)

    def _check_super_with_arguments(self, node: nodes.Call) -> None:
        match node:
            case nodes.Call(
                func=nodes.Name(name="super"),
                args=[nodes.Name(name=name), nodes.Name(name="self")],
            ) if (
                frame_class := node_frame_class(node)
            ) is not None and name == frame_class.name:
                pass
            case _:
                return

        self.add_message("super-with-arguments", node=node)

    def _check_raising_stopiteration_in_generator_next_call(
        self, node: nodes.Call
    ) -> None:
        """Check if a StopIteration exception is raised by the call to next function.

        If the next value has a default value, then do not add message.

        :param node: Check to see if this Call node is a next function
        :type node: :class:`nodes.Call`
        """

        def _looks_like_infinite_iterator(param: nodes.NodeNG) -> bool:
            inferred = utils.safe_infer(param)
            if isinstance(inferred, bases.Instance):
                return inferred.qname() in KNOWN_INFINITE_ITERATORS
            return False

        if isinstance(node.func, nodes.Attribute):
            # A next() method, which is now what we want.
            return

        if len(node.args) == 0:
            # handle case when builtin.next is called without args.
            # see https://github.com/pylint-dev/pylint/issues/7828
            return

        inferred = utils.safe_infer(node.func)

        if (
            isinstance(inferred, nodes.FunctionDef)
            and inferred.qname() == "builtins.next"
        ):
            frame = node.frame()
            # The next builtin can only have up to two
            # positional arguments and no keyword arguments
            has_sentinel_value = len(node.args) > 1
            if (
                isinstance(frame, nodes.FunctionDef)
                and frame.is_generator()
                and not has_sentinel_value
                and not utils.node_ignores_exception(node, StopIteration)
                and not _looks_like_infinite_iterator(node.args[0])
            ):
                self.add_message(
                    "stop-iteration-return", node=node, confidence=INFERENCE
                )

    def _check_nested_blocks(
        self,
        node: NodesWithNestedBlocks,
    ) -> None:
        """Update and check the number of nested blocks."""
        # only check block levels inside functions or methods
        if not isinstance(node.scope(), nodes.FunctionDef):
            return
        # messages are triggered on leaving the nested block. Here we save the
        # stack in case the current node isn't nested in the previous one
        nested_blocks = self._nested_blocks[:]
        if node.parent == node.scope():
            self._nested_blocks = [node]
        else:
            # go through ancestors from the most nested to the less
            for ancestor_node in reversed(self._nested_blocks):
                if ancestor_node == node.parent:
                    break
                self._nested_blocks.pop()
            # if the node is an elif, this should not be another nesting level
            if isinstance(node, nodes.If) and self._is_actual_elif(node):
                if self._nested_blocks:
                    self._nested_blocks.pop()
            self._nested_blocks.append(node)

        # send message only once per group of nested blocks
        if len(nested_blocks) > len(self._nested_blocks):
            self._emit_nested_blocks_message_if_needed(nested_blocks)

    def _emit_nested_blocks_message_if_needed(
        self, nested_blocks: list[NodesWithNestedBlocks]
    ) -> None:
        if len(nested_blocks) > self.linter.config.max_nested_blocks:
            self.add_message(
                "too-many-nested-blocks",
                node=nested_blocks[0],
                args=(len(nested_blocks), self.linter.config.max_nested_blocks),
            )

    def _emit_consider_using_with_if_needed(
        self, stack: dict[str, nodes.NodeNG]
    ) -> None:
        for node in stack.values():
            self.add_message("consider-using-with", node=node)

    @staticmethod
    def _duplicated_isinstance_types(node: nodes.BoolOp) -> dict[str, set[str]]:
        """Get the duplicated types from the underlying isinstance calls.

        :param nodes.BoolOp node: Node which should contain a bunch of isinstance calls.
        :returns: Dictionary of the comparison objects from the isinstance calls,
                  to duplicate values from consecutive calls.
        :rtype: dict
        """
        duplicated_objects: set[str] = set()
        all_types: collections.defaultdict[str, set[str]] = collections.defaultdict(set)

        for call in node.values:
            if not (isinstance(call, nodes.Call) and len(call.args) == 2):
                continue

            inferred = utils.safe_infer(call.func)
            if not (inferred and utils.is_builtin_object(inferred)):
                continue

            if inferred.name != "isinstance":
                continue

            isinstance_object = call.args[0].as_string()
            isinstance_types = call.args[1]

            if isinstance_object in all_types:
                duplicated_objects.add(isinstance_object)

            if isinstance(isinstance_types, nodes.Tuple):
                elems = [
                    class_type.as_string() for class_type in isinstance_types.itered()
                ]
            else:
                elems = [isinstance_types.as_string()]
            all_types[isinstance_object].update(elems)

        # Remove all keys which not duplicated
        return {
            key: value for key, value in all_types.items() if key in duplicated_objects
        }

    def _check_consider_merging_isinstance(self, node: nodes.BoolOp) -> None:
        """Check isinstance calls which can be merged together."""
        if node.op != "or":
            return

        first_args = self._duplicated_isinstance_types(node)
        for duplicated_name, class_names in first_args.items():
            names = sorted(name for name in class_names)
            self.add_message(
                "consider-merging-isinstance",
                node=node,
                args=(duplicated_name, ", ".join(names)),
            )

    def _check_consider_using_in(self, node: nodes.BoolOp) -> None:
        allowed_ops = {"or": "==", "and": "!="}

        if not (node.op in allowed_ops and len(node.values) >= 2):
            return

        for value in node.values:
            match value:
                case nodes.Compare(left=nodes.Call()) | nodes.Compare(
                    ops=[tuple((_, nodes.Call()))]
                ):
                    return
                case nodes.Compare(ops=[tuple((op, _))]) if op in allowed_ops[node.op]:
                    pass
                case _:
                    return

        # Gather variables and values from comparisons
        variables, values = [], []
        for value in node.values:
            variable_set = set()
            for comparable in value.left, value.ops[0][1]:
                if isinstance(comparable, (nodes.Name, nodes.Attribute)):
                    variable_set.add(comparable.as_string())
                values.append(comparable.as_string())
            variables.append(variable_set)

        # Look for (common-)variables that occur in all comparisons
        common_variables = reduce(lambda a, b: a.intersection(b), variables)

        if not common_variables:
            return

        # Gather information for the suggestion
        common_variable = min(common_variables)
        values = list(collections.OrderedDict.fromkeys(values))
        values.remove(common_variable)
        values_string = ", ".join(values) if len(values) != 1 else values[0] + ","
        maybe_not = "" if node.op == "or" else "not "
        self.add_message(
            "consider-using-in",
            node=node,
            args=(common_variable, maybe_not, values_string),
            confidence=HIGH,
        )

    def _check_comparisons(self, node: nodes.BoolOp) -> None:
        segments = self._segment_comparisons(node)
        if segments is None:
            return

        # Bail on the first cycle. Reporting both ``impossible-comparison`` and
        # ``chained-comparison`` on the same node would be noisy and the cycle
        # is the strictly more important finding.
        for segment in segments:
            if isinstance(segment, _ComparisonGraph) and self._emit_cycles(
                node, segment
            ):
                return

        rendered: list[str] = []
        for segment in segments:
            if isinstance(segment, str):
                rendered.append(segment)
                continue
            paths = get_paths(segment.edges, segment.indegree, segment.frequency)
            rendered.extend(
                sorted(
                    self._render_path(piece, segment.symbols)
                    for path in paths
                    for piece in self._split_at_literal_equalities(
                        path, segment.symbols
                    )
                )
            )

        if len(rendered) < len(node.values):
            self.add_message(
                "chained-comparison",
                node=node,
                args=(self._join_suggestion(rendered),),
                confidence=HIGH,
            )

    def _segment_comparisons(
        self, node: nodes.BoolOp
    ) -> list[_ComparisonGraph | str] | None:
        """Split ``node.values`` into runs of consecutive processable Compares.

        Any statement we can't fold into the graph (function calls, ``!=``,
        ``in``...) acts as a boundary: chaining across it would change the
        short-circuit evaluation order, so ``_is_int(v) and v >= 0 and v <=
        999`` must always render the type guard before the numeric range.
        Each run is wrapped in a ``_ComparisonGraph`` (which may then yield
        a chain); each boundary statement is kept verbatim as a string.

        Returns ``None`` when nothing in ``node.values`` is foldable, which
        also covers the trivial single-statement or pure ``==`` cases the
        original check already ignored.
        """
        if node.op != "and" or len(node.values) < 2:
            return None

        usable_texts = self._usable_operand_texts(node)
        segments: list[_ComparisonGraph | str] = []
        pending: list[tuple[_ComparisonGraph, list[int | float]]] = []
        current = _ComparisonGraph()
        const_values: list[int | float] = []
        for statement in node.values:
            if self._add_compare_to_graph(
                statement, current, const_values, usable_texts
            ):
                continue
            if current.source_count > 0:
                pending.append((current, const_values))
                segments.append(current)
            segments.append(self._render_boundary(statement))
            current = _ComparisonGraph()
            const_values = []
        if current.source_count > 0:
            pending.append((current, const_values))
            segments.append(current)

        if not pending:
            return None
        if any(len(graph.edges) > _MAX_COMPARISON_OPERANDS for graph, _ in pending):
            return None
        # Bail before constant linking. ``value == 1 and value == 2`` would
        # otherwise gain a synthetic ``2 > 1`` edge and look chain-collapsible
        # to ``value == 2``, which is wrong (the original is impossible). The
        # plain all-``==`` case was silent in the pre-PR check, keep it that
        # way.
        if all(symbol == "==" for g, _ in pending for symbol in g.symbols.values()):
            return None
        for graph, consts in pending:
            self._link_constants(graph, consts)
        return segments

    @staticmethod
    def _usable_operand_texts(node: nodes.BoolOp) -> set[str]:
        """Texts of the operands that may stand for a value in ``node``.

        A name stands for one value however often it is written, and a number
        is its own value, but any other expression is only known by its text.
        The same text is the same value as long as reading it cannot do
        anything: ``-x`` and ``obj.limit`` are as steady as a name.

        A call is not. ``next(it) > 0 and next(it) < 10`` reads the iterator
        twice, so a text holding a call is only usable when the condition
        writes it once.
        """
        counts: collections.Counter[str] = collections.Counter()
        impure_texts: set[str] = set()
        for statement in node.values:
            if not isinstance(statement, nodes.Compare):
                continue
            for operand in (statement.left, *(right for _, right in statement.ops)):
                if isinstance(operand, nodes.Name):
                    continue
                if _numeric_operand_value(operand) is not None:
                    continue
                text: str = operand.as_string()
                counts[text] += 1
                if next(operand.nodes_of_class(_IMPURE_NODES), None) is not None:
                    impure_texts.add(text)
        return {
            text
            for text, count in counts.items()
            if count == 1 or text not in impure_texts
        }

    def _emit_cycles(self, node: nodes.BoolOp, graph: _ComparisonGraph) -> bool:
        """Emit ``impossible-comparison`` / ``chained-comparison-all-equal``
        for any cycle in ``graph``.

        Returns whether anything was emitted.
        """
        # ``get_cycles`` picks a canonical start for each cycle with ``min()``,
        # so it needs a graph whose nodes can all be compared with each other.
        # Feed it the string spelling of every operand and keep the way back:
        # ``symbols`` is keyed by the operands themselves, and the ``int`` ``5``
        # does not compare equal to the ``str`` ``"5"``.
        by_str = {str(operand): operand for operand in graph.edges}
        str_edges = {
            str(key): {str(dest) for dest in graph.edges[key]} for key in graph.edges
        }
        cycles = get_cycles(str_edges)
        if not cycles:
            return False
        self._handle_cycles(
            node, graph, [[by_str[name] for name in cycle] for cycle in cycles]
        )
        return True

    @staticmethod
    def _render_boundary(statement: nodes.NodeNG) -> str:
        """Render a statement that can't be folded into the graph, verbatim.

        The parts of the suggestion are joined with ``and``, so a statement
        that binds more loosely than ``and`` has to keep its parentheses.
        Without them ``a > 1 and a < 10 and (b or c)`` would be suggested as
        ``1 < a < 10 and b or c``, which is a different expression.
        """
        text = statement.as_string()
        # ``NamedExpr`` is absent on purpose: astroid already renders it as
        # ``(b := c)``.
        needs_parentheses = isinstance(
            statement, (nodes.IfExp, nodes.Lambda, nodes.Yield, nodes.YieldFrom)
        ) or (isinstance(statement, nodes.BoolOp) and statement.op == "or")
        return f"({text})" if needs_parentheses else text

    @staticmethod
    def _split_at_literal_equalities(
        path: tuple[_ComparisonOperand, ...],
        symbols: dict[_ComparisonEdge, str],
    ) -> Iterator[tuple[_ComparisonOperand, ...]]:
        """Cut ``path`` wherever it passes through an equality with a literal.

        ``x == 0`` is a fact about ``x`` alone, so using that ``0`` as a link
        in a chain relates two conditions that have nothing to do with each
        other: ``neg_ct == 0 and result < 0`` would be reported as
        ``result < 0 == neg_ct``, which is harder to read than the code it
        replaces. A literal is still welcome at either end of a chain, and
        two inequalities may still meet on one (``startValue < 0 <= minV``).
        """
        start = 0
        for index in range(1, len(path) - 1):
            if isinstance(path[index], str):
                continue
            if "==" not in (
                symbols[path[index - 1], path[index]],
                symbols[path[index], path[index + 1]],
            ):
                continue
            yield path[start : index + 1]
            start = index
        yield path[start:]

    @staticmethod
    def _join_suggestion(parts: list[str]) -> str:
        """Join the parts of a suggestion, truncating an overlong one.

        A condition can hold many operands, and a part that we could not fold
        into the graph is spliced in verbatim, so the suggestion has no
        natural length limit.
        """
        kept: list[str] = []
        for part in parts:
            if kept and len(" and ".join(kept)) >= _MAX_SUGGESTION_LENGTH:
                return " and ".join((*kept, "..."))
            kept.append(part)
        return " and ".join(kept)

    @staticmethod
    def _render_path(
        path: tuple[_ComparisonOperand, ...],
        symbols: dict[_ComparisonEdge, str],
    ) -> str:
        """Render a graph path as the suggested simplified Python expression.

        The graph is built largest-first so a ``>=``/``>`` path reads
        ``999 >= v >= 0``. We flip it to smallest-first (``0 <= v <= 999``)
        which is how Python code idiomatically writes a range check.

        Flipping only pays off when the chain surrounds something. A path
        keeps its original direction when it is all equalities (``b == 2``,
        not ``2 == b``) and when a lone variable heads it (``a > 10``, not
        ``10 < a``).
        """
        edge_symbols = [symbols[path[i], path[i + 1]] for i in range(len(path) - 1)]
        lone_variable_first = isinstance(path[0], str) and not any(
            isinstance(operand, str) for operand in path[1:]
        )
        if lone_variable_first or all(symbol == "==" for symbol in edge_symbols):
            rendered = str(path[0])
            for i, symbol in enumerate(edge_symbols):
                rendered += f" {symbol} {path[i + 1]}"
            return rendered
        rendered = str(path[-1])
        for i in range(len(path) - 1, 0, -1):
            symbol = _REVERSED_COMPARE[symbols[path[i - 1], path[i]]]
            rendered += f" {symbol} {path[i - 1]}"
        return rendered

    def _add_compare_to_graph(
        self,
        statement: nodes.NodeNG,
        graph: _ComparisonGraph,
        const_values: list[int | float],
        usable_texts: set[str],
    ) -> bool:
        """Try to fold ``statement`` into ``graph``.

        Returns ``True`` when every operator is one we order by and every
        operand can be a node. Returns ``False`` otherwise so the caller can
        keep the original text and mention it verbatim in the suggestion.

        The graph is only mutated when the whole statement is processable, so
        a partially-valid Compare doesn't leave half-committed edges behind.
        """
        if not isinstance(statement, nodes.Compare):
            return False
        pending_consts: list[int | float] = []
        left = self._get_compare_operand_value(
            statement.left, pending_consts, usable_texts
        )
        if left is None:
            return False
        operands: list[_ComparisonOperand] = [left]
        operators: list[str] = []
        for operator, right_node in statement.ops:
            if operator not in {"<", ">", "==", "<=", ">="}:
                return False
            right = self._get_compare_operand_value(
                right_node, pending_consts, usable_texts
            )
            if right is None:
                return False
            operators.append(operator)
            operands.append(right)

        # A comparison of an operand with itself would become a self-loop, and
        # a self-loop is a cycle: ``a >= a``, which is always True, would be
        # reported as a one-operand ``chained-comparison-all-equal``. Leave it
        # to ``comparison-with-itself`` and treat the statement as a boundary
        # so it still shows up verbatim in any suggestion.
        if any(left == right for left, right in itertools.pairwise(operands)):
            return False

        const_values.extend(pending_consts)
        for i, operator in enumerate(operators):
            left, right = operands[i], operands[i + 1]
            # Make the graph always point from larger to smaller.
            if operator == "<":
                operator = ">"
                left, right = right, left
            elif operator == "<=":
                operator = ">="
                left, right = right, left
            graph.edges[left].add(right)
            graph.edges.setdefault(right, set())
            graph.symbols[(left, right)] = operator
            graph.indegree[left] += 0
            graph.indegree[right] += 1
            graph.frequency[(left, right)] += 1
        graph.source_count += 1
        return True

    @staticmethod
    def _components(
        graph: _ComparisonGraph,
    ) -> dict[_ComparisonOperand, int]:
        """Group the operands that are already compared with one another.

        Two operands share a component when a path of comparisons runs between
        them, whichever way the edges point.
        """
        neighbors: dict[_ComparisonOperand, set[_ComparisonOperand]] = (
            collections.defaultdict(set)
        )
        for left, rights in graph.edges.items():
            for right in rights:
                neighbors[left].add(right)
                neighbors[right].add(left)

        components: dict[_ComparisonOperand, int] = {}
        for index, start in enumerate(list(graph.edges)):
            if start in components:
                continue
            to_visit = [start]
            while to_visit:
                operand = to_visit.pop()
                if operand in components:
                    continue
                components[operand] = index
                to_visit.extend(neighbors.get(operand, ()))
        return components

    @classmethod
    def _link_constants(
        cls, graph: _ComparisonGraph, const_values: list[int | float]
    ) -> None:
        """Add synthetic ``>`` edges between the constants of one component.

        Without this, ``a > 1 and a > 10`` wouldn't notice that ``10 > 1``, so
        it would render as two chains instead of collapsing to ``a > 10``.

        Constants of *different* components stay unlinked: in
        ``a < b and b < 0 and c == 786`` the ``786`` has nothing to do with
        the rest, and a synthetic ``786 > 0`` edge would splice the two
        conditions into ``a < b < 0 < 786 == c``.
        """
        components = cls._components(graph)
        sorted_consts = sorted(const_values)
        while sorted_consts:
            largest = sorted_consts.pop()
            for smaller in set(sorted_consts):
                if smaller >= largest:
                    continue
                if components.get(largest) != components.get(smaller):
                    continue
                graph.symbols[(largest, smaller)] = ">"
                graph.indegree[smaller] += 1
                graph.frequency[(largest, smaller)] += 1
                graph.edges[largest].add(smaller)
                # Drop redundant shortcut edges from ``largest`` to ``smaller``'s
                # symbol neighbors so they're not rendered twice.
                for adj in graph.edges[smaller]:
                    if isinstance(adj, str):
                        graph.edges[largest].discard(adj)

    @staticmethod
    def _get_compare_operand_value(
        node: nodes.NodeNG,
        const_values: list[int | float],
        usable_texts: set[str],
    ) -> _ComparisonOperand | None:
        if isinstance(node, nodes.Name):
            # ``Name.name`` is typed ``Any``; pin it down for mypy.
            name: str = node.name
            return name
        value = _numeric_operand_value(node)
        if value is not None:
            const_values.append(value)
            return value
        # ``as_string`` is typed ``Any``; pin it down for mypy.
        text: str = node.as_string()
        # ``isidentifier`` keeps a text that looks like a variable (``None``)
        # out of the graph, where it could be mistaken for one.
        if text in usable_texts and not text.isidentifier():
            return text
        return None

    def _handle_cycles(
        self,
        node: nodes.BoolOp,
        graph: _ComparisonGraph,
        cycles: Sequence[list[_ComparisonOperand]],
    ) -> None:
        all_equal_cycles: list[list[_ComparisonOperand]] = []
        for cycle in cycles:
            # ``get_cycles`` starts each cycle at its alphabetically smallest
            # operand, which puts a literal first. Rotate to a variable so the
            # suggestion reads ``a == 5`` rather than ``5 == a``.
            first_name = next(
                (i for i, operand in enumerate(cycle) if isinstance(operand, str)), 0
            )
            cycle = cycle[first_name:] + cycle[:first_name]
            edges = [(cycle[i], cycle[i + 1]) for i in range(len(cycle) - 1)]
            edges.append((cycle[-1], cycle[0]))
            if all(graph.symbols[edge] == ">=" for edge in edges):
                all_equal_cycles.append(cycle)
                continue
            # One strict cycle already makes the whole condition unsatisfiable.
            # A second ``impossible-comparison`` on the same node would be an
            # exact duplicate, and the equality groups of the other cycles are
            # moot once nothing can be true.
            self.add_message("impossible-comparison", node=node, confidence=HIGH)
            return

        for cycle in all_equal_cycles:
            self.add_message(
                "chained-comparison-all-equal",
                node=node,
                args=(" == ".join(str(operand) for operand in cycle),),
                confidence=HIGH,
            )

    @staticmethod
    def _apply_boolean_simplification_rules(
        operator: str, values: list[nodes.NodeNG]
    ) -> list[nodes.NodeNG]:
        """Removes irrelevant values or returns short-circuiting values.

        This function applies the following two rules:
        1) an OR expression with True in it will always be true, and the
           reverse for AND

        2) False values in OR expressions are only relevant if all values are
           false, and the reverse for AND
        """
        simplified_values: list[nodes.NodeNG] = []

        for subnode in values:
            inferred_bool = None
            if not next(subnode.nodes_of_class(nodes.Name), False):
                inferred = utils.safe_infer(subnode)
                if inferred:
                    inferred_bool = inferred.bool_value()

            if not isinstance(inferred_bool, bool):
                simplified_values.append(subnode)
            elif (operator == "or") == inferred_bool:
                return [subnode]

        return simplified_values or [nodes.Const(operator == "and")]

    def _simplify_boolean_operation(self, bool_op: nodes.BoolOp) -> nodes.BoolOp:
        """Attempts to simplify a boolean operation.

        Recursively applies simplification on the operator terms,
        and keeps track of whether reductions have been made.
        """
        children = list(bool_op.get_children())
        intermediate = [
            (
                self._simplify_boolean_operation(child)
                if isinstance(child, nodes.BoolOp)
                else child
            )
            for child in children
        ]
        result = self._apply_boolean_simplification_rules(bool_op.op, intermediate)
        if len(result) < len(children):
            self._can_simplify_bool_op = True
        if len(result) == 1:
            return result[0]
        simplified_bool_op = copy.copy(bool_op)
        simplified_bool_op.postinit(result)
        return simplified_bool_op

    def _check_simplifiable_condition(self, node: nodes.BoolOp) -> None:
        """Check if a boolean condition can be simplified.

        Variables will not be simplified, even if the value can be inferred,
        and expressions like '3 + 4' will remain expanded.
        """
        if not utils.is_test_condition(node):
            return

        self._can_simplify_bool_op = False
        simplified_expr = self._simplify_boolean_operation(node)

        if not self._can_simplify_bool_op:
            return

        if not next(simplified_expr.nodes_of_class(nodes.Name), False):
            self.add_message(
                "condition-evals-to-constant",
                node=node,
                args=(node.as_string(), simplified_expr.as_string()),
            )
        else:
            self.add_message(
                "simplifiable-condition",
                node=node,
                args=(node.as_string(), simplified_expr.as_string()),
            )

    @utils.only_required_for_messages(
        "consider-merging-isinstance",
        "consider-using-in",
        "chained-comparison",
        "chained-comparison-all-equal",
        "impossible-comparison",
        "simplifiable-condition",
        "condition-evals-to-constant",
    )
    def visit_boolop(self, node: nodes.BoolOp) -> None:
        self._check_consider_merging_isinstance(node)
        self._check_consider_using_in(node)
        self._check_comparisons(node)
        self._check_simplifiable_condition(node)

    @staticmethod
    def _is_simple_assignment(node: nodes.NodeNG | None) -> bool:
        match node:
            case nodes.Assign(targets=[nodes.AssignName()], value=nodes.Name()):
                return True
        return False

    def _check_swap_variables(self, node: nodes.Return | nodes.Assign) -> None:
        if not (node.next_sibling() and node.next_sibling().next_sibling()):
            return
        assignments = [node, node.next_sibling(), node.next_sibling().next_sibling()]
        if not all(self._is_simple_assignment(node) for node in assignments):
            return
        if any(node in self._reported_swap_nodes for node in assignments):
            return
        left = [node.targets[0].name for node in assignments]
        right = [node.value.name for node in assignments]
        if left[0] == right[-1] and left[1:] == right[:-1]:
            self._reported_swap_nodes.update(assignments)
            message = "consider-swap-variables"
            self.add_message(message, node=node)

    @utils.only_required_for_messages(
        "simplify-boolean-expression",
        "consider-using-ternary",
        "consider-swap-variables",
        "consider-using-with",
    )
    def visit_assign(self, node: nodes.Assign) -> None:
        self._append_context_managers_to_stack(node)
        self.visit_return(node)  # remaining checks are identical as for return nodes

    @utils.only_required_for_messages(
        "simplify-boolean-expression",
        "consider-using-ternary",
        "consider-swap-variables",
    )
    def visit_return(self, node: nodes.Return | nodes.Assign) -> None:
        self._check_swap_variables(node)
        if self._is_and_or_ternary(node.value):
            cond, truth_value, false_value = self._and_or_ternary_arguments(node.value)
        else:
            return

        if all(
            isinstance(value, nodes.Compare) for value in (truth_value, false_value)
        ):
            return

        inferred_truth_value = utils.safe_infer(truth_value, compare_constants=True)
        if inferred_truth_value is None or isinstance(
            inferred_truth_value, UninferableBase
        ):
            return
        truth_boolean_value = inferred_truth_value.bool_value()

        if truth_boolean_value is False:
            message = "simplify-boolean-expression"
            suggestion = false_value.as_string()
        else:
            message = "consider-using-ternary"
            suggestion = f"{truth_value.as_string()} if {cond.as_string()} else {false_value.as_string()}"
        self.add_message(message, node=node, args=(suggestion,), confidence=INFERENCE)

    def _append_context_managers_to_stack(self, node: nodes.Assign) -> None:
        if _is_inside_context_manager(node):
            # if we are inside a context manager itself, we assume that it will handle
            # the resource management itself.
            return
        if isinstance(node.targets[0], (nodes.Tuple, nodes.List, nodes.Set)):
            assignees = node.targets[0].elts
            value = utils.safe_infer(node.value)
            if value is None or not hasattr(value, "elts"):
                # We cannot deduce what values are assigned, so we have to skip this
                return
            values = value.elts
        else:
            assignees = [node.targets[0]]
            values = [node.value]
        if any(isinstance(n, UninferableBase) for n in (assignees, values)):
            return
        for assignee, value in zip(assignees, values):
            if not isinstance(value, nodes.Call):
                continue
            inferred = utils.safe_infer(value.func)
            if not (
                inferred
                and inferred.qname() in CALLS_RETURNING_CONTEXT_MANAGERS
                and isinstance(assignee, (nodes.AssignName, nodes.AssignAttr))
            ):
                continue
            stack = self._consider_using_with_stack.get_stack_for_frame(node.frame())
            varname = (
                assignee.name
                if isinstance(assignee, nodes.AssignName)
                else assignee.attrname
            )
            if varname in stack:
                existing_node = stack[varname]
                if astroid.are_exclusive(node, existing_node):
                    # only one of the two assignments can be executed at runtime, thus it is fine
                    stack[varname] = value
                    continue
                # variable was redefined before it was used in a ``with`` block
                self.add_message(
                    "consider-using-with",
                    node=existing_node,
                )
            stack[varname] = value

    def _check_consider_using_with(self, node: nodes.Call) -> None:
        if _is_inside_context_manager(node) or _is_a_return_statement(node):
            # If we are inside a context manager itself, we assume that it will handle the
            # resource management itself.
            # If the node is a child of a return, we assume that the caller knows he is getting
            # a context manager he should use properly (i.e. in a ``with``).
            return
        if (
            node
            in self._consider_using_with_stack.get_stack_for_frame(
                node.frame()
            ).values()
        ):
            # the result of this call was already assigned to a variable and will be
            # checked when leaving the scope.
            return
        inferred = utils.safe_infer(node.func)
        if not (
            inferred
            and isinstance(
                inferred, (nodes.FunctionDef, nodes.ClassDef, bases.BoundMethod)
            )
        ):
            return
        could_be_used_in_with = (
            # things like ``lock.acquire()``
            inferred.qname() in CALLS_THAT_COULD_BE_REPLACED_BY_WITH
            or (
                # things like ``open("foo")`` which are not already inside a ``with`` statement
                inferred.qname() in CALLS_RETURNING_CONTEXT_MANAGERS
                and not _is_part_of_with_items(node)
            )
        )
        if could_be_used_in_with and not _will_be_released_automatically(node):
            self.add_message("consider-using-with", node=node)

    def _check_use_list_literal(self, node: nodes.Call) -> None:
        """Check if empty list is created by using the literal []."""
        # Same as ``node.as_string() == "list()"``, without rendering every call.
        if (
            isinstance(node.func, nodes.Name)
            and node.func.name == "list"
            and not node.args
            and not node.keywords
        ):
            inferred = utils.safe_infer(node.func)
            if (
                isinstance(inferred, nodes.ClassDef)
                and inferred.qname() == "builtins.list"
            ):
                self.add_message("use-list-literal", node=node)

    def _check_use_dict_literal(self, node: nodes.Call) -> None:
        """Check if dict is created by using the literal {}."""
        if not (isinstance(node.func, nodes.Name) and node.func.name == "dict"):
            return
        inferred = utils.safe_infer(node.func)
        if (
            isinstance(inferred, nodes.ClassDef)
            and inferred.qname() == "builtins.dict"
            and not node.args
        ):
            self.add_message(
                "use-dict-literal",
                args=(self._dict_literal_suggestion(node),),
                node=node,
                confidence=INFERENCE,
            )

    @staticmethod
    def _dict_literal_suggestion(node: nodes.Call) -> str:
        """Return a suggestion of reasonable length."""

        def _elements() -> Iterator[str]:
            for keyword in node.keywords:
                if keyword not in node.kwargs:
                    yield f'"{keyword.arg}": {keyword.value.as_string()}'
            for keyword in node.kwargs:
                yield f"**{keyword.value.as_string()}"

        return truncated_dict_suggestion(_elements())

    def _name_to_concatenate(self, node: nodes.NodeNG) -> str | None:
        """Try to extract the name used in a concatenation loop."""
        if isinstance(node, nodes.Name):
            return cast("str | None", node.name)
        if not isinstance(node, nodes.JoinedStr):
            return None

        values = [
            value for value in node.values if isinstance(value, nodes.FormattedValue)
        ]
        if not (len(values) == 1 and isinstance(values[0].value, nodes.Name)):
            return None
        # If there are more values in joined string than formatted values,
        # they are probably separators.
        # Allow them only if the option `suggest-join-with-non-empty-separator` is set
        with_separators = len(node.values) > len(values)
        if with_separators and not self._suggest_join_with_non_empty_separator:
            return None
        return cast("str | None", values[0].value.name)

    def _check_consider_using_join(self, aug_assign: nodes.AugAssign) -> None:
        """We start with the augmented assignment and work our way upwards.

        Names of variables for nodes if match successful:
        result = ''  # assign
        for number in ['1', '2', '3']  # for_loop
            result += number  # aug_assign
        """
        for_loop = aug_assign.parent
        if not (isinstance(for_loop, nodes.For) and len(for_loop.body) == 1):
            return
        assign = for_loop.previous_sibling()
        if not isinstance(assign, nodes.Assign):
            return
        result_assign_names = {
            target.name
            for target in assign.targets
            if isinstance(target, nodes.AssignName)
        }

        is_concat_loop = (
            aug_assign.op == "+="
            and isinstance(aug_assign.target, nodes.AssignName)
            and len(for_loop.body) == 1
            and aug_assign.target.name in result_assign_names
            and isinstance(assign.value, nodes.Const)
            and isinstance(assign.value.value, str)
            and self._name_to_concatenate(aug_assign.value) == for_loop.target.name
        )
        if is_concat_loop:
            self.add_message("consider-using-join", node=aug_assign)

    @utils.only_required_for_messages("consider-using-join")
    def visit_augassign(self, node: nodes.AugAssign) -> None:
        self._check_consider_using_join(node)

    @utils.only_required_for_messages(
        "unnecessary-comprehension",
        "unnecessary-dict-index-lookup",
        "unnecessary-list-index-lookup",
    )
    def visit_comprehension(self, node: nodes.Comprehension) -> None:
        self._check_unnecessary_comprehension(node)
        self._check_unnecessary_dict_index_lookup(node)
        self._check_unnecessary_list_index_lookup(node)

    def _check_unnecessary_comprehension(self, node: nodes.Comprehension) -> None:
        if isinstance(node.parent, nodes.GeneratorExp) or not (
            len(node.ifs) == 0
            and len(node.parent.generators) == 1
            and node.is_async is False
        ):
            return

        match node:
            case nodes.Comprehension(
                target=nodes.Tuple(elts=elts),
                parent=nodes.DictComp(
                    key=nodes.Name(name=key_name),
                    value=nodes.Name(name=value_name),
                ),
            ) if all(isinstance(elt, nodes.AssignName) for elt in elts):
                expr_list = [key_name, value_name]
                target_list = [elt.name for elt in elts]

            case nodes.Comprehension(
                parent=nodes.ListComp() | nodes.SetComp() as parent
            ):
                match expr := parent.elt:
                    case nodes.Name(name=expr_list):
                        pass
                    case nodes.Tuple():
                        if not all(isinstance(elt, nodes.Name) for elt in expr.elts):
                            return
                        expr_list = [elt.name for elt in expr.elts]
                    case _:
                        expr_list = []
                match target := parent.generators[0].target:
                    case nodes.AssignName(name=target_list):
                        pass
                    case nodes.Tuple():
                        target_list = [
                            elt.name
                            for elt in target.elts
                            if isinstance(elt, nodes.AssignName)
                        ]
                    case _:
                        target_list = []

            case _:
                return
        if expr_list == target_list and expr_list:
            self.add_message(
                "unnecessary-comprehension",
                node=node.parent,
                args=self._unnecessary_comprehension_suggestion(node),
            )

    @staticmethod
    def _unnecessary_comprehension_suggestion(
        node: nodes.Comprehension,
    ) -> tuple[str]:
        """Build the replacement suggested by ``unnecessary-comprehension``."""
        inferred = utils.safe_infer(node.iter)
        match (node.parent, inferred):
            case [nodes.DictComp(), objects.DictItems()]:
                return (f"dict({node.iter.func.expr.as_string()})",)
            case [nodes.DictComp(), nodes.Dict()]:
                # Iterating a dict yields its keys, so the comprehension
                # rebuilds a dict from them; ``dict(d)`` would just copy ``d``
                # and is the wrong suggestion (see #8256).
                return (f"dict({node.iter.as_string()}.keys())",)
            case [nodes.ListComp(), nodes.List()]:
                return (f"list({node.iter.as_string()})",)
            case [nodes.SetComp(), nodes.Set()]:
                return (f"set({node.iter.as_string()})",)
        match node.parent:
            case nodes.DictComp():
                func = "dict"
            case nodes.ListComp():
                func = "list"
            case nodes.SetComp():
                func = "set"
            case _:  # pragma: no cover
                raise AssertionError
        return (f"{func}({node.iter.as_string()})",)

    @staticmethod
    def _is_and_or_ternary(node: nodes.NodeNG | None) -> bool:
        """Returns true if node is 'condition and true_value or false_value' form.

        All of: condition, true_value and false_value should not be a complex boolean expression
        """
        match node:
            case nodes.BoolOp(
                op="or", values=[nodes.BoolOp(op="and", values=[_, v1]), v2]
            ) if not (isinstance(v2, nodes.BoolOp) or isinstance(v1, nodes.BoolOp)):
                return True
        return False

    @staticmethod
    def _and_or_ternary_arguments(
        node: nodes.BoolOp,
    ) -> tuple[nodes.NodeNG, nodes.NodeNG, nodes.NodeNG]:
        false_value = node.values[1]
        condition, true_value = node.values[0].values
        return condition, true_value, false_value

    def visit_functiondef(self, node: nodes.FunctionDef) -> None:
        self._return_nodes[node] = list(
            node.nodes_of_class(nodes.Return, skip_klass=nodes.FunctionDef)
        )

    visit_asyncfunctiondef = visit_functiondef

    def _check_consistent_returns(self, node: nodes.FunctionDef) -> None:
        """Check that all return statements inside a function are consistent.

        Return statements are consistent if:
            - all returns are explicit and if there is no implicit return;
            - all returns are empty and if there is, possibly, an implicit return.

        Args:
            node (nodes.FunctionDef): the function holding the return statements.
        """
        # explicit return statements are those with a not None value
        explicit_returns = [
            _node for _node in self._return_nodes[node] if _node.value is not None
        ]
        if not explicit_returns:
            return
        if len(explicit_returns) == len(
            self._return_nodes[node]
        ) and self._is_node_return_ended(node):
            return
        self.add_message("inconsistent-return-statements", node=node)

    def _is_if_node_return_ended(self, node: nodes.If) -> bool:
        """Check if the If node ends with an explicit return statement.

        Args:
            node (nodes.If): If node to be checked.

        Returns:
            bool: True if the node ends with an explicit statement, False otherwise.
        """
        # Do not check if inner function definition are return ended.
        is_if_returning = any(
            self._is_node_return_ended(_ifn)
            for _ifn in node.body
            if not isinstance(_ifn, nodes.FunctionDef)
        )
        if not node.orelse:
            # If there is not orelse part then the if statement is returning if :
            # - there is at least one return statement in its siblings;
            # - the if body is itself returning.
            if not self._has_return_in_siblings(node):
                return False
            return is_if_returning
        # If there is an orelse part then both if body and orelse part should return.
        is_orelse_returning = any(
            self._is_node_return_ended(_ore)
            for _ore in node.orelse
            if not isinstance(_ore, nodes.FunctionDef)
        )
        return is_if_returning and is_orelse_returning

    def _is_raise_node_return_ended(self, node: nodes.Raise) -> bool:
        """Check if the Raise node ends with an explicit return statement.

        Args:
            node (nodes.Raise): Raise node to be checked.

        Returns:
            bool: True if the node ends with an explicit statement, False otherwise.
        """
        # a Raise statement doesn't need to end with a return statement
        # but if the exception raised is handled, then the handler has to
        # ends with a return statement
        if not node.exc:
            # Ignore bare raises
            return True
        if not utils.is_node_inside_try_except(node):
            # If the raise statement is not inside a try/except statement
            # then the exception is raised and cannot be caught. No need
            # to infer it.
            return True
        exc = utils.safe_infer(node.exc)
        if exc is None or isinstance(exc, UninferableBase):
            return False
        exc_name = exc.pytype().split(".")[-1]
        handlers = utils.get_exception_handlers(node, exc_name)
        handlers = list(handlers) if handlers is not None else []
        if handlers:
            # among all the handlers handling the exception at least one
            # must end with a return statement
            return any(self._is_node_return_ended(_handler) for _handler in handlers)
        # if no handlers handle the exception then it's ok
        return True

    def _is_node_return_ended(self, node: nodes.NodeNG) -> bool:
        """Check if the node ends with an explicit return statement.

        Args:
            node (nodes.NodeNG): node to be checked.

        Returns:
            bool: True if the node ends with an explicit statement, False otherwise.
        """
        match node:
            case nodes.Return():
                # Recursion base case
                return True
            case nodes.Call():
                if utils.is_terminating_func(node):
                    return True
                return any(
                    isinstance(
                        maybe_func,
                        (nodes.FunctionDef, bases.BoundMethod, bases.UnboundMethod),
                    )
                    and self._is_function_def_never_returning(maybe_func)
                    for maybe_func in utils.infer_all(node.func)
                )
            case nodes.While():
                # A while-loop is considered return-ended if it has a
                # truthy test and no break statements
                return (node.test.bool_value() and not _loop_exits_early(node)) or any(
                    self._is_node_return_ended(child) for child in node.orelse
                )
            case nodes.Raise():
                return self._is_raise_node_return_ended(node)
            case nodes.If():
                return self._is_if_node_return_ended(node)
            case nodes.Try():
                handlers = {
                    _child
                    for _child in node.get_children()
                    if isinstance(_child, nodes.ExceptHandler)
                }
                all_but_handler = set(node.get_children()) - handlers
                return any(
                    self._is_node_return_ended(_child) for _child in all_but_handler
                ) and all(self._is_node_return_ended(_child) for _child in handlers)
            case nodes.Assert(test=nodes.Const(value=False | 0)):
                # consider assert False as a return node
                return True
        # recurses on the children of the node
        return any(self._is_node_return_ended(_child) for _child in node.get_children())

    @staticmethod
    def _has_return_in_siblings(node: nodes.NodeNG) -> bool:
        """Returns True if there is at least one return in the node's siblings."""
        next_sibling = node.next_sibling()
        while next_sibling:
            if isinstance(next_sibling, nodes.Return):
                return True
            next_sibling = next_sibling.next_sibling()
        return False

    def _is_function_def_never_returning(
        self,
        node: nodes.FunctionDef | astroid.BoundMethod | astroid.UnboundMethod,
    ) -> bool:
        """Return True if the function never returns, False otherwise.

        Args:
            node (nodes.FunctionDef, astroid.BoundMethod, or astroid.UnboundMethod):
                function definition node to be analyzed.

        Returns:
            bool: True if the function never returns, False otherwise.
        """
        if node.qname() in self._never_returning_functions:
            return True

        try:
            returns: nodes.NodeNG | None = node.returns
        except AttributeError:
            return False  # the BoundMethod proxy may be a lambda without a returns

        match returns:
            case nodes.Attribute(attrname=name) | nodes.Name(name=name):
                return name in {"NoReturn", "Never"}
        return False

    def _check_return_at_the_end(self, node: nodes.FunctionDef) -> None:
        """Check for presence of a *single* return statement at the end of a
        function.

        "return" or "return None" are useless because None is the
        default return type if they are missing.

        NOTE: produces a message only if there is a single return statement
        in the function body. Otherwise _check_consistent_returns() is called!
        Per its implementation and PEP8 we can have a "return None" at the end
        of the function body if there are other return statements before that!
        """
        if len(self._return_nodes[node]) != 1:
            return
        if not node.body:
            return

        last = node.body[-1]
        if isinstance(last, nodes.Return) and len(node.body) == 1:
            return

        while isinstance(last, (nodes.If, nodes.Try, nodes.ExceptHandler)):
            last = last.last_child()

        match last:
            case nodes.Return(value=None):
                # e.g. "return"
                self.add_message("useless-return", node=node)
            case nodes.Return(value=nodes.Const(value=None)):
                # return None"
                self.add_message("useless-return", node=node)

    def _check_unnecessary_dict_index_lookup(
        self, node: nodes.For | nodes.Comprehension
    ) -> None:
        """Add message when accessing dict values by index lookup."""
        # Verify that we have an .items() call and
        # that the object which is iterated is used as a subscript in the
        # body of the for.
        # Is it a proper items call?
        match node.iter:
            case nodes.Call(func=nodes.Attribute(attrname="items", expr=expr)):
                pass
            case _:
                return
        inferred = utils.safe_infer(node.iter.func)
        if not isinstance(inferred, astroid.BoundMethod):
            return
        iterating_object_name = expr.as_string()

        # Store potential violations. These will only be reported if we don't
        # discover any writes to the collection during the loop.
        messages = []

        # Verify that the body of the for loop uses a subscript
        # with the object that was iterated. This uses some heuristics
        # in order to make sure that the same object is used in the
        # for body.

        children = (
            node.body
            if isinstance(node, nodes.For)
            else list(node.parent.get_children())
        )

        # Check if there are any for / while loops within the loop in question;
        # If so, we will be more conservative about reporting errors as we
        # can't yet do proper control flow analysis to be sure when
        # reassignment will affect us
        nested_loops = itertools.chain.from_iterable(
            child.nodes_of_class((nodes.For, nodes.While)) for child in children
        )
        has_nested_loops = next(nested_loops, None) is not None

        for child in children:
            for subscript in child.nodes_of_class(nodes.Subscript):
                if not isinstance(subscript.value, (nodes.Name, nodes.Attribute)):
                    continue

                value = subscript.slice

                if isinstance(node, nodes.For) and _is_part_of_assignment_target(
                    subscript
                ):
                    # Ignore this subscript if it is the target of an assignment
                    # Early termination; after reassignment dict index lookup will be necessary
                    return

                if isinstance(subscript.parent, nodes.Delete):
                    # Ignore this subscript if it's used with the delete keyword
                    return

                # Case where .items is assigned to k,v (i.e., for k, v in d.items())
                if isinstance(value, nodes.Name):
                    if not (
                        isinstance(node.target, nodes.Tuple)
                        # Ignore 1-tuples: for k, in d.items()
                        and len(node.target.elts) >= 2
                        and isinstance(node.target.elts[0], nodes.AssignName)
                        and value.name == node.target.elts[0].name
                        and iterating_object_name == subscript.value.as_string()
                    ):
                        continue

                    if (
                        isinstance(node, nodes.For)
                        and value.lookup(value.name)[1][-1].lineno > node.lineno
                    ):
                        # Ignore this subscript if it has been redefined after
                        # the for loop. This checks for the line number using .lookup()
                        # to get the line number where the iterating object was last
                        # defined and compare that to the for loop's line number
                        continue

                    if has_nested_loops:
                        messages.append(
                            {
                                "node": subscript,
                                "variable": node.target.elts[1].as_string(),
                            }
                        )
                    else:
                        self.add_message(
                            "unnecessary-dict-index-lookup",
                            node=subscript,
                            args=(node.target.elts[1].as_string(),),
                        )

                # Case where .items is assigned to single var (i.e., for item in d.items())
                elif isinstance(value, nodes.Subscript):
                    if not (
                        isinstance(node.target, nodes.AssignName)
                        and isinstance(value.value, nodes.Name)
                        and node.target.name == value.value.name
                        and iterating_object_name == subscript.value.as_string()
                    ):
                        continue

                    if (
                        isinstance(node, nodes.For)
                        and value.value.lookup(value.value.name)[1][-1].lineno
                        > node.lineno
                    ):
                        # Ignore this subscript if it has been redefined after
                        # the for loop. This checks for the line number using .lookup()
                        # to get the line number where the iterating object was last
                        # defined and compare that to the for loop's line number
                        continue

                    # check if subscripted by 0 (key)
                    inferred = utils.safe_infer(value.slice)
                    if not (isinstance(inferred, nodes.Const) and inferred.value == 0):
                        continue

                    if has_nested_loops:
                        messages.append(
                            {
                                "node": subscript,
                                "variable": "1".join(
                                    value.as_string().rsplit("0", maxsplit=1)
                                ),
                            }
                        )
                    else:
                        self.add_message(
                            "unnecessary-dict-index-lookup",
                            node=subscript,
                            args=("1".join(value.as_string().rsplit("0", maxsplit=1)),),
                        )

        for message in messages:
            self.add_message(
                "unnecessary-dict-index-lookup",
                node=message["node"],
                args=(message["variable"],),
            )

    def _check_unnecessary_list_index_lookup(
        self, node: nodes.For | nodes.Comprehension
    ) -> None:
        match node.iter:
            case nodes.Call(func=nodes.Name(name="enumerate")):
                pass
            case _:
                return

        preliminary_confidence = HIGH
        try:
            iterable_arg = utils.get_argument_from_call(
                node.iter, position=0, keyword="iterable"
            )
        except utils.NoSuchArgumentError:
            iterable_arg = utils.infer_kwarg_from_call(node.iter, keyword="iterable")
            preliminary_confidence = INFERENCE

        if not isinstance(iterable_arg, nodes.Name):
            return

        match node.target:
            case nodes.Tuple(
                elts=[nodes.AssignName(name=name1), nodes.AssignName(name=name2), *_]
            ):
                pass
            case _:
                # enumerate() result is being assigned without destructuring
                # The value is not being assigned to a single variable, e.g. being
                # destructured, so we can't necessarily use it.
                return

        has_start_arg, confidence = self._enumerate_with_start(node)
        if has_start_arg:
            # enumerate is being called with start arg/kwarg so resulting index lookup
            # is not redundant, hence we should not report an error.
            return

        # Preserve preliminary_confidence if it was INFERENCE
        confidence = (
            preliminary_confidence
            if preliminary_confidence == INFERENCE
            else confidence
        )

        iterating_object_name = iterable_arg.name

        # Store potential violations. These will only be reported if we don't
        # discover any writes to the collection during the loop.
        bad_nodes = []

        children = (
            node.body
            if isinstance(node, nodes.For)
            else list(node.parent.get_children())
        )

        # Check if there are any for / while loops within the loop in question;
        # If so, we will be more conservative about reporting errors as we
        # can't yet do proper control flow analysis to be sure when
        # reassignment will affect us
        nested_loops = itertools.chain.from_iterable(
            child.nodes_of_class((nodes.For, nodes.While)) for child in children
        )
        has_nested_loops = next(nested_loops, None) is not None

        # Check if there are any if statements within the loop in question;
        # If so, we will be more conservative about reporting errors as we
        # can't yet do proper control flow analysis to be sure when
        # reassignment will affect us
        if_statements = itertools.chain.from_iterable(
            child.nodes_of_class(nodes.If) for child in children
        )
        has_if_statements = next(if_statements, None) is not None

        for child in children:
            for subscript in child.nodes_of_class(nodes.Subscript):
                if isinstance(node, nodes.For) and _is_part_of_assignment_target(
                    subscript
                ):
                    # Ignore this subscript if it is the target of an assignment
                    # Early termination; after reassignment index lookup will be necessary
                    return

                if isinstance(subscript.parent, nodes.Delete):
                    # Ignore this subscript if it's used with the delete keyword
                    return

                index = subscript.slice
                if isinstance(index, nodes.Name):
                    if not (
                        index.name == name1
                        and iterating_object_name == subscript.value.as_string()
                    ):
                        continue

                    if (
                        isinstance(node, nodes.For)
                        and (lookup_results := index.lookup(index.name)[1])
                        and lookup_results[-1].lineno > node.lineno
                    ):
                        # Ignore this subscript if it has been redefined after
                        # the for loop.
                        continue

                    if (
                        isinstance(node, nodes.For)
                        and index.lookup(name2)[1][-1].lineno > node.lineno
                    ):
                        # The variable holding the value from iteration has been
                        # reassigned on a later line, so it can't be used.
                        continue

                    if has_nested_loops:
                        # Have found a likely issue, but since there are nested
                        # loops we don't want to report this unless we get to the
                        # end of the loop without updating the collection
                        bad_nodes.append(subscript)
                    elif has_if_statements:
                        continue
                    else:
                        self.add_message(
                            "unnecessary-list-index-lookup",
                            node=subscript,
                            args=(name2,),
                            confidence=confidence,
                        )

        for subscript in bad_nodes:
            self.add_message(
                "unnecessary-list-index-lookup",
                node=subscript,
                args=(name2,),
                confidence=confidence,
            )

    def _enumerate_with_start(
        self, node: nodes.For | nodes.Comprehension
    ) -> tuple[bool, Confidence]:
        """Check presence of `start` kwarg or second argument to enumerate.

        For example:

        `enumerate([1,2,3], start=1)`
        `enumerate([1,2,3], 1)`

        If `start` is assigned to `0`, the default value, this is equivalent to
        not calling `enumerate` with start.
        """
        confidence = HIGH

        if len(node.iter.args) > 1:
            # We assume the second argument to `enumerate` is the `start` int arg.
            # It's a reasonable assumption for now as it's the only possible argument:
            # https://docs.python.org/3/library/functions.html#enumerate
            start_arg = node.iter.args[1]
            start_val, confidence = self._get_start_value(start_arg)
            if start_val is None:
                return False, confidence
            return start_val != 0, confidence

        for keyword in node.iter.keywords:
            if keyword.arg == "start":
                start_val, confidence = self._get_start_value(keyword.value)
                if start_val is None:
                    return False, confidence
                return start_val != 0, confidence

        return False, confidence

    def _get_start_value(self, node: nodes.NodeNG) -> tuple[int | None, Confidence]:
        # Most common use cases are a constant integer or minus a constant integer. We
        # don't need inference for that. If that's not the case, we assume arbitrary
        # complexity and we use inference.
        match node:
            case nodes.Const():
                return node.value, HIGH
            case nodes.UnaryOp(operand=nodes.Const()):
                return node.operand.value, HIGH
        inferred = utils.safe_infer(node)
        if isinstance(inferred, nodes.Const):
            return inferred.value, INFERENCE
        # inferred can be an 'astroid.base.Instance' in 'enumerate(x, int(y))',
        # for example. We're doing nothing in this case for now, as extracting
        # the value is costly.

        # At this point the most likely cases is that the node is uninferable
        # But we don't have to check if it's actually uninferable.
        return None, INFERENCE
