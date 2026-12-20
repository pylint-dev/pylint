
***************************
 What's New in Pylint 4.2
***************************

.. toctree::
   :maxdepth: 2

:Release:4.2
:Date: 2026-12-09

Summary -- Release highlights
=============================

Pylint can no longer be launched with Python 3.10. Code that supports Python
3.10 can still be linted with ``--py-version=3.10``.

This release fixes 43 false positives, 26 of them through the upgrade to
astroid 4.4, which understands narrowing much better: values checked with
``isinstance``, ``is None`` or ``assert ... is not None``, class attributes set
to ``None`` in the class body and to a list, a dict or a tuple elsewhere, and
the named tuple API on ``self`` inside ``typing.NamedTuple`` subclasses.

Pylint also finds more real problems, so an upgrade can bring new messages.
Many checks now run on ``async for``, ``async with`` and ``async def`` like on
their synchronous forms, and ``bad-dunder-name`` reports dunder methods that
cannot be ``async``, such as ``async def __init__``. ``no-member`` is now
reported in branches whose condition can be either true or false. ``TypeVar``,
``ParamSpec``, ``TypeVarTuple`` and ``TypeAlias`` defined in a class body are
now checked against their own naming style by ``invalid-name``. A
``# pylint: disable`` or ``enable`` pragma in the middle of a block no longer
changes the lines before it.

Python 3.15 support progresses with the new ``invalid-lazy-import`` and
``using-lazy-import-in-unsupported-version`` checks for PEP 810 ``lazy``
imports. ``break-in-finally`` and ``continue-in-finally`` now match the
``SyntaxWarning`` of Python 3.14, and more Python 3.13 and 3.14 deprecations
are reported.

The spelling checker is about 20% faster, and the design checker no longer slows
down on large projects when only some of its messages are enabled.

Plugin authors: ``pylint.checkers.utils.is_typing_member`` is deprecated and
will be removed in pylint 5.0. Replace it with the new ``is_module_member``,
which takes each name with its module, as separate arguments:

.. code-block:: python

    # Before
    is_typing_member(node, ("Final", "ClassVar"))
    # After
    is_module_member(node, "typing.Final", "typing.ClassVar")

``is_module_member`` works for any module, not only ``typing``.

The required ``astroid`` version is now 4.4.1. See the
`astroid changelog <https://pylint.readthedocs.io/projects/astroid/en/latest/whatsnew/4/4.4/index.html>`_
for additional fixes, features, and performance improvements applicable to pylint.

.. towncrier release notes start

What's new in Pylint 4.2.1?
---------------------------
Release date: 2026-12-20


False Positives Fixed
---------------------

- Fixed a false positive ``consider-using-with`` on a resource passed to the
  ``enter_context`` method of a ``contextlib.AsyncExitStack``.

  Fixed by upgrading astroid to 4.4.2.

  Closes `#5337 <https://github.com/pylint-dev/pylint/issues/5337>`__

- Emit ``possibly-used-before-assignment`` instead of ``used-before-assignment``
  when a name that may already be bound by a conditional assignment is assigned
  again later in the same scope.

  Closes `#10195 <https://github.com/pylint-dev/pylint/issues/10195>`__

- Fix a false positive for ``unreachable`` when a terminating call such as ``sys.exit()`` only runs on some paths: in a branch of a conditional expression, behind ``and``/``or``, in a comprehension element or condition, in a later operand of a chained comparison, or in an ``assert`` message.

  Refs `#11982 <https://github.com/pylint-dev/pylint/issues/11982>`__

- ``consider-using-any-or-all`` now suggests ``any()`` instead of ``not any()`` (and ``not all()`` instead of ``all()``) for a loop that flips a boolean and returns it, and no longer reports such a loop when it assigns the same boolean or a non-boolean value.

  Refs `#12001 <https://github.com/pylint-dev/pylint/issues/12001>`__

- ``consider-using-any-or-all`` no longer reports loops whose ``if`` or loop has an ``else`` clause, or whose ``if`` does more than setting the flag, since ``any()``/``all()`` would drop that code.

  Refs `#12013 <https://github.com/pylint-dev/pylint/issues/12013>`__

- Fix a false positive for ``bad-dunder-name`` on ``__aiter__`` and ``__anext__`` with a ``py-version`` below 3.10: Python calls them since 3.5. A known dunder method that is newer than ``py-version`` is still reported, but the message now says which Python version first calls it, for example ``__replace__ (not called before Python 3.13)``.

  Refs `#12026 <https://github.com/pylint-dev/pylint/issues/12026>`__

- ``consider-using-any-or-all`` no longer suggests ``any()`` or ``not any()`` for a loop that returns the same boolean inside the loop and after it.

  Closes `#12047 <https://github.com/pylint-dev/pylint/issues/12047>`__



Other Bug Fixes
---------------

- Fix a crash with ``RecursionError`` when the base classes of a class form a cycle,
  for example when a base is bound to a subclass under ``TYPE_CHECKING``.

  Closes `#9190 <https://github.com/pylint-dev/pylint/issues/9190>`__

- An unknown ``--output-format`` is now reported as a usage error naming the reporter,
  instead of crashing with an ``InvalidReporterError`` traceback.

  Refs `#11863 <https://github.com/pylint-dev/pylint/issues/11863>`__

- Fix a crash in ``attribute-defined-outside-init`` when Astroid cannot infer a defining method such as ``setUp`` while looking it up through the class's metaclass.

  Closes `#11964 <https://github.com/pylint-dev/pylint/issues/11964>`__

- Fix a crash in ``unspecified-encoding`` when ``Path.read_text`` or ``Path.write_text`` is called
  through a name, such as after ``read_text = Path.read_text``.

  Refs `#11978 <https://github.com/pylint-dev/pylint/issues/11978>`__

- Fix crashes when a metaclass attribute lookup cannot be inferred, which previously raised ``astroid-error`` (F0002) from several checkers.

  Refs `#11981 <https://github.com/pylint-dev/pylint/issues/11981>`__

- Fix the suggestion of ``consider-using-assignment-expr`` for ``if not <name>:`` when the variable name is one of the letters of ``not``, such as ``n``.

  Refs `#12002 <https://github.com/pylint-dev/pylint/issues/12002>`__

- Report an unwritable reporter output file in ``--output-format`` as a usage error instead of
  crashing with a traceback, for example when its directory does not exist.

  Closes `#12009 <https://github.com/pylint-dev/pylint/issues/12009>`__

- The standalone ``symilar`` command now reports zero percent duplication instead of raising ``ZeroDivisionError`` when all input files are empty.

  Refs `#12016 <https://github.com/pylint-dev/pylint/issues/12016>`__

- Fix a crash in ``not-async-context-manager`` when the metaclass of the class used in ``async with`` sets ``__aenter__`` or ``__aexit__`` to a value astroid cannot infer.

  Closes `#12022 <https://github.com/pylint-dev/pylint/issues/12022>`__

- Fix a crash in ``bad-reversed-sequence`` when a class's metaclass sets ``__reversed__`` to a value that Astroid cannot infer.

  Closes `#12024 <https://github.com/pylint-dev/pylint/issues/12024>`__

- Fix two crashes of the ``docparams`` extension when looking for the property of a setter:
  when the metaclass has an attribute of the same name that cannot be inferred,
  and when the setter is defined inside a method.

  Refs `#12082 <https://github.com/pylint-dev/pylint/issues/12082>`__



What's new in Pylint 4.2.0?
---------------------------
Release date: 2026-12-09


New Features
------------

- Add visual indicator to score output when score is below the ``--fail-under`` threshold.

  Closes `#8503 <https://github.com/pylint-dev/pylint/issues/8503>`__

- Message documentation can now be opened using a message ID or symbol shortcut.

  Closes `#9320 <https://github.com/pylint-dev/pylint/issues/9320>`__



New Checks
----------

- Add ``invalid-lazy-import`` (E0403), emitted when a PEP 810 ``lazy`` import is
  used where Python forbids it: inside a function, a class body or a ``try``
  statement, or as a wildcard import. Python only rejects those when compiling
  the module, and ``ast`` parses them without complaining, so ``pylint`` has to
  report them itself.

  Add ``using-lazy-import-in-unsupported-version`` (W2608), emitted when the code
  uses a PEP 810 ``lazy`` import while ``py-version`` still includes a Python
  version that cannot compile it.

  Refs `#10982 <https://github.com/pylint-dev/pylint/issues/10982>`__



False Positives Fixed
---------------------

- Fixed a false positive ``unsubscriptable-object`` on the right of
  ``x is None or x[...]``.

  Fixed by upgrading astroid to 4.4.0.

  Closes `#1498 <https://github.com/pylint-dev/pylint/issues/1498>`__

- Fix ``unused-import`` false positives for names used only in the ``metaclass=``
  argument of a class defined inside another class or inside a block such as an
  ``if``, or within a more complex expression like a conditional expression, a
  call argument, a lambda or a comprehension. A name already used before such a
  class is also no longer reported as ``undefined-variable`` when the metaclass
  cannot be inferred. The names of a class body are no longer resolved from the
  metaclass of a class defined in one of its methods, where they are not visible:
  ``undefined-variable`` is now reported for them, as for the bases.

  Closes `#1630 <https://github.com/pylint-dev/pylint/issues/1630>`__

- Fixed a false positive ``redundant-keyword-arg`` when calling a
  ``functools.partial`` stored as a class attribute through ``self``.

  Fixed by upgrading astroid to 4.4.0.

  Closes `#2271 <https://github.com/pylint-dev/pylint/issues/2271>`__

- Fixed a false positive ``unpacking-non-sequence`` when unpacking the result of a
  classmethod that replaces a class attribute set to ``None`` by a tuple.

  Fixed by upgrading astroid to 4.4.0.

  Closes `#2855 <https://github.com/pylint-dev/pylint/issues/2855>`__

- Fixed a false positive ``unsupported-membership-test`` on a class attribute set
  to ``None`` in the class body and to a list in a classmethod.

  Fixed by upgrading astroid to 4.4.0.

  Closes `#3045 <https://github.com/pylint-dev/pylint/issues/3045>`__

- Fix a false positive for ``attribute-defined-outside-init`` when a base class cannot
  be inferred, for example because it is imported from a module pylint cannot find.
  That base may define the attribute in its own ``__init__``.

  Closes `#3502 <https://github.com/pylint-dev/pylint/issues/3502>`__

- Fixed a false positive ``assignment-from-no-return`` on a function decorated
  outside a class with a decorator named like a property, such as ``lazy``.

  Fixed by upgrading astroid to 4.4.0.

  Closes `#3586 <https://github.com/pylint-dev/pylint/issues/3586>`__

- Fixed false positive ``too-few-public-methods`` for classes decorated with
  ``attr.s``, ``attr.dataclass``, ``attr.define``, ``attrs.mutable`` and the other
  ``attrs`` class decorators when they are used through ``import attr``, through
  an alias, or imported by name. The decorator is now matched by the name it was
  imported from, so a local function that happens to be called ``s`` or
  ``mutable`` is still reported.

  Closes `#3732 <https://github.com/pylint-dev/pylint/issues/3732>`__

- Fixed a false positive ``unsupported-assignment-operation`` on an Optional
  list reassigned in a loop and checked with ``assert ... is not None``.

  Fixed by upgrading astroid to 4.4.0.

  Closes `#3832 <https://github.com/pylint-dev/pylint/issues/3832>`__

- Fixed a false positive for ``no-member`` when accessing a base class's
  name-mangled attribute through a subclass. Accessing a base class's private
  attribute with the subclass's name (``Child()._Child__value``) is now flagged,
  and a ``hasattr`` or ``if`` guard now suppresses ``no-member`` for names starting
  with ``_<ClassName>``, like for any other name.

  Closes `#3879 <https://github.com/pylint-dev/pylint/issues/3879>`__

- Fix ``no-member`` false positives for the named tuple API (``_replace``,
  ``_asdict``, ``_fields``...) and the tuple methods used on ``self`` inside a
  ``typing.NamedTuple`` subclass. The fix comes from astroid.

  Closes `#4070 <https://github.com/pylint-dev/pylint/issues/4070>`__

- Fixed a false positive ``invalid-unary-operand-type`` on a property that
  replaces ``None`` with a number before returning it.

  Fixed by upgrading astroid to 4.4.0.

  Closes `#5085 <https://github.com/pylint-dev/pylint/issues/5085>`__

- Fix false positives for ``arguments-differ``, ``arguments-renamed`` and ``signature-differs``
  when the overriding or the overridden method is decorated with one of the ``signature-mutators``.

  Closes `#5285 <https://github.com/pylint-dev/pylint/issues/5285>`__

- Fixed a false positive for ``undefined-loop-variable`` when a name used in the
  annotations or defaults of a function is also a loop variable in its body.

  Closes `#5480 <https://github.com/pylint-dev/pylint/issues/5480>`__

- Fixed a false positive ``not-an-iterable`` on a class attribute set to ``None``
  in the class body and to a list through the class in a staticmethod.

  Fixed by upgrading astroid to 4.4.0.

  Closes `#6044 <https://github.com/pylint-dev/pylint/issues/6044>`__

- Fixed false positives ``no-member`` and ``unsubscriptable-object`` on ``self``
  in a method of a ``typing.NamedTuple`` subclass, for the namedtuple API
  (``_asdict``, ``_replace``, ``_fields``) and the tuple methods.

  Fixed by upgrading astroid to 4.4.0.

  Closes `#7891 <https://github.com/pylint-dev/pylint/issues/7891>`__

- Fixed a false positive ``unsupported-membership-test`` on the right of
  ``x is None or``, where ``x`` cannot be ``None``.

  Fixed by upgrading astroid to 4.4.0.

  Closes `#7978 <https://github.com/pylint-dev/pylint/issues/7978>`__

- Fixed a false positive ``no-value-for-parameter`` when calling ``__new__`` with
  the class as its only argument.

  Fixed by upgrading astroid to 4.4.0.

  Closes `#8325 <https://github.com/pylint-dev/pylint/issues/8325>`__

- Fixed a false positive ``invalid-unary-operand-type`` on a value narrowed by
  ``if not isinstance(...): raise``.

  Fixed by upgrading astroid to 4.4.0.

  Closes `#8331 <https://github.com/pylint-dev/pylint/issues/8331>`__

- Fixed a false positive for ``unused-import`` when the only use of an imported name is
  inside a string annotation that is a union, such as ``"int | Literal[True]"``.

  Closes `#8831 <https://github.com/pylint-dev/pylint/issues/8831>`__

- Fixed a false positive ``attribute-defined-outside-init`` when setting an
  attribute of an object narrowed with ``isinstance`` from a union set in two
  branches.

  Fixed by upgrading astroid to 4.4.0.

  Closes `#8900 <https://github.com/pylint-dev/pylint/issues/8900>`__

- Fixed a false positive ``attribute-defined-outside-init`` when setting an
  attribute of a subclass instance narrowed with ``isinstance``.

  Fixed by upgrading astroid to 4.4.0.

  Closes `#9157 <https://github.com/pylint-dev/pylint/issues/9157>`__

- Fixed false positive ``unsubscriptable-object`` on a class attribute set to
  ``None`` in the class body and assigned through ``cls = self.__class__``.

  Fixed by upgrading astroid to 4.4.0.

  Closes `#9250 <https://github.com/pylint-dev/pylint/issues/9250>`__

- Fixed a false positive ``not-callable`` on an attribute narrowed by ``is None``
  and ``isinstance`` checks.

  Fixed by upgrading astroid to 4.4.0.

  Closes `#9410 <https://github.com/pylint-dev/pylint/issues/9410>`__

- Fixed a false positive ``invalid-unary-operand-type`` on a global Optional
  after an ``if ... is None: return`` guard.

  Fixed by upgrading astroid to 4.4.0.

  Closes `#9464 <https://github.com/pylint-dev/pylint/issues/9464>`__

- Fix a false positive for ``possibly-used-before-assignment`` when a variable
  defined under an ``if`` guard is later used under an ``and``-ed condition
  implying that guard with no intervening reassignments.

  Closes `#9662 <https://github.com/pylint-dev/pylint/issues/9662>`__

- Fixed false positives ``unsupported-assignment-operation``,
  ``unsubscriptable-object`` and ``unsupported-membership-test`` on a class
  attribute set to ``None`` in the class body and to a ``dict`` through ``cls``.

  Fixed by upgrading astroid to 4.4.0.

  Closes `#9809 <https://github.com/pylint-dev/pylint/issues/9809>`__

- Fixed a false positive ``no-member`` for ``__value__`` on a ``type`` statement
  aliasing a ``Literal``.

  Fixed by upgrading astroid to 4.4.0.

  Closes `#9885 <https://github.com/pylint-dev/pylint/issues/9885>`__

- Fixed false positives ``unsupported-assignment-operation`` and
  ``unsubscriptable-object`` on a class attribute set to ``None`` in the class body
  and assigned through ``self.__class__``.

  Fixed by upgrading astroid to 4.4.0.

  Closes `#10082 <https://github.com/pylint-dev/pylint/issues/10082>`__

- Fixed a false positive ``no-member`` for ``__value__`` on a ``type`` statement
  aliasing a class.

  Fixed by upgrading astroid to 4.4.0.

  Closes `#10091 <https://github.com/pylint-dev/pylint/issues/10091>`__

- ``invalid-envvar-default`` no longer flags a non-string default when the result
  is passed straight to ``int()``, ``float()`` or ``bool()``, as in
  ``int(os.getenv("PORT", 8000))``.

  Refs `#10092 <https://github.com/pylint-dev/pylint/issues/10092>`__

- Fixed a false positive ``not-an-iterable`` on a class attribute assigned through
  the class to ``None`` in one classmethod and to a list in another.

  Fixed by upgrading astroid to 4.4.0.

  Closes `#10298 <https://github.com/pylint-dev/pylint/issues/10298>`__

- Fixed a false positive ``too-few-public-methods`` (R0903) for classes inheriting
  from a base class that cannot be inferred, such as a subscripted generic Pydantic model.
  The public methods of such a class are unknown, so they are no longer counted.

  Closes `#10602 <https://github.com/pylint-dev/pylint/issues/10602>`__

- Fixed a false positive ``no-member`` on the right of ``isinstance(x, A) and``,
  when an unrelated assignment gave ``x`` another type.

  Fixed by upgrading astroid to 4.4.0.

  Closes `#10784 <https://github.com/pylint-dev/pylint/issues/10784>`__

- Fixed a false positive ``no-member`` on the ``value`` of an enum member
  imported in the enum class body.

  Fixed by upgrading astroid to 4.4.0.

  Closes `#10951 <https://github.com/pylint-dev/pylint/issues/10951>`__

- A version guard no longer has to spell out ``sys.version_info`` literally to be
  recognized as one.

  Refs `#11293 <https://github.com/pylint-dev/pylint/issues/11293>`__

- Fixed a false positive for ``arguments-differ`` when an overriding method declares
  a parameter as positional-only (``/``) that is a regular parameter in the
  overridden method. Positional-only parameters are now counted as positional
  parameters in the comparison.

  Closes `#11567 <https://github.com/pylint-dev/pylint/issues/11567>`__

- ``consider-using-with`` is no longer reported for a resource used in a ``with``
  after a nested function definition: leaving the nested function was reporting
  the resources of the function around it.

  Refs `#11722 <https://github.com/pylint-dev/pylint/issues/11722>`__

- Fixed false positives ``no-member`` and ``unsubscriptable-object`` on a
  ``typing.NamedTuple`` with PEP 695 type parameters.

  Fixed by upgrading astroid to 4.4.0.

  Refs `#11758 <https://github.com/pylint-dev/pylint/issues/11758>`__

- Fix a false positive for ``consider-using-augmented-assign`` on chained assignments
  such as ``x = y = x + 1``, which cannot be rewritten as a single augmented assignment.

  Refs `#11780 <https://github.com/pylint-dev/pylint/issues/11780>`__

- Fix false positive ``invalid-name`` for ``TypeAlias``, ``TypeVar``, ``ParamSpec`` and
  ``TypeVarTuple`` defined in a class body: they are now checked against their own
  naming style instead of ``class-attribute-naming-style``.

  With the default configuration this can also add new ``invalid-name`` messages:
  ``class-attribute-naming-style`` defaults to ``any``, so class-body names such as
  ``t = TypeVar("t")`` or ``alias: TypeAlias = int`` were not checked before.

  Closes `#11809 <https://github.com/pylint-dev/pylint/issues/11809>`__

- Fixed a false positive for ``unreachable`` after a generator expression that
  calls a terminating function such as ``sys.exit()`` in its element or its
  conditions, which only run when the generator is iterated.

  Refs `#11821 <https://github.com/pylint-dev/pylint/issues/11821>`__

- Fixed a false positive for ``import-private-name`` when a private import is only
  used to annotate a positional-only, keyword-only, ``*args`` or ``**kwargs``
  parameter. These annotations now count as type annotation usages, like the
  annotations of regular parameters.

  Closes `#11939 <https://github.com/pylint-dev/pylint/issues/11939>`__



False Negatives Fixed
---------------------

- Detect ``implicit-str-concat`` on later lines of a multiline string when
  adjacent literals occur on the same line.

  Closes `#6444 <https://github.com/pylint-dev/pylint/issues/6444>`__

- ``used-before-assignment`` is now correctly emitted for uses of a name outside
  a loop when the name was only assigned in an ``except`` block paired with
  ``else: continue`` inside that loop.

  Closes `#9379 <https://github.com/pylint-dev/pylint/issues/9379>`__

- ``no-member`` is now reported inside an ``if`` branch, or an ``if`` expression, whose
  test can be either false or true, like a flag that is assigned ``False`` and then
  ``True`` in another branch. Before, only the first inferred value was looked at, so
  the branch was treated as unreachable.

  Refs `#9405 <https://github.com/pylint-dev/pylint/issues/9405>`__

- ``invalid-envvar-value`` and ``invalid-envvar-default`` now also check
  ``os.environ.get``, however ``os`` or ``environ`` is imported.

  Closes `#10092 <https://github.com/pylint-dev/pylint/issues/10092>`__

- Report ``used-before-assignment`` when a bare type annotation masks assignments
  that may not execute in ``try``, ``except``, or ``finally`` control flow.

  Closes `#10847 <https://github.com/pylint-dev/pylint/issues/10847>`__

- ``break-in-finally`` and ``continue-in-finally`` are now emitted when the
  statement is nested inside the ``finally`` clause, for example under an ``if``
  or ``with``, or in the ``finally`` of a ``try``/``except*``, matching the
  ``SyntaxWarning`` raised by Python 3.14. ``not-in-loop`` is now emitted for a
  ``break`` or ``continue`` nested inside a loop's ``else`` clause.

  Refs `#11621 <https://github.com/pylint-dev/pylint/issues/11621>`__

- More checks now also run on ``async for`` and ``async def``:

  - ``too-many-branches`` counts ``async for`` loops.
  - ``method-cache-max-size-none``, ``singledispatch-method`` and
    ``singledispatchmethod-function`` check ``async def``.
  - ``bad-dunder-name`` checks ``async def`` methods, and reports a dunder method
    that cannot be ``async def`` because Python checks the type of its return
    value, uses it as a bool, or ignores it: ``async def __init__``,
    ``async def __exit__`` (which would swallow every exception) or
    ``async def __enter__`` instead of ``__aenter__``.
  - ``looping-through-iterator`` checks ``async for``, so an async generator
    consumed again in a nested loop is reported.
  - ``useless-return``, ``inconsistent-return-statements`` and
    ``consider-using-with`` check ``async def``, and ``too-many-nested-blocks`` is
    reported for an ``async def`` even when no other function follows it.
  - ``inconsistent-return-statements`` and ``useless-return`` are no longer
    skipped for a function containing a nested function with the same name.

  Refs `#11722 <https://github.com/pylint-dev/pylint/issues/11722>`__

- Fix a false negative for ``deprecated-class`` where classes deprecated in an older
  Python version were not reported when a newer Python version deprecated more classes
  of the same module, for example ``typing.ByteString`` on Python 3.14.

  Closes `#11763 <https://github.com/pylint-dev/pylint/issues/11763>`__

- Fix a false negative for ``deprecated-method`` with ``glob.glob0()`` and ``glob.glob1()``
  (deprecated in Python 3.13), and for ``deprecated-class`` with ``typing._UnionGenericAlias``
  (deprecated in Python 3.14). Their entries in the deprecation tables could never match.

  Closes `#11765 <https://github.com/pylint-dev/pylint/issues/11765>`__

- Report the Python 3.14 deprecations of the ``nturl2path`` module, the
  ``tkinter.Variable`` methods ``trace_variable()`` (and its ``trace()`` alias),
  ``trace_vdelete()`` and ``trace_vinfo()``, and the ``pdb.Pdb.curframe_locals``
  attribute.

  Closes `#11810 <https://github.com/pylint-dev/pylint/issues/11810>`__

- Fixed false negatives for ``invalid-name`` and ``disallowed-name`` for positional-only arguments.

  Closes `#11897 <https://github.com/pylint-dev/pylint/issues/11897>`__

- Fixed a false negative for ``unnecessary-lambda`` positional-only arguments.

  Closes `#11904 <https://github.com/pylint-dev/pylint/issues/11904>`__



Other Bug Fixes
---------------

- A ``# pylint: disable`` or ``# pylint: enable`` pragma in the middle of a block no
  longer enables the message on the lines before it, which overrode the configuration
  and earlier pragmas.

  Closes `#3945 <https://github.com/pylint-dev/pylint/issues/3945>`__

- Treat every argument after ``--`` as an input to lint, including file names
  beginning with ``-`` or matching options such as ``--version`` and ``--rcfile``.

  Closes `#7003 <https://github.com/pylint-dev/pylint/issues/7003>`__

- ``--jobs=0`` no longer runs a single process on cgroup v1 hosts.

  Closes `#7338 <https://github.com/pylint-dev/pylint/issues/7338>`__

- Fixed a crash on ``super()`` in a function decorated with ``classmethod`` that is
  defined outside a class.

  Fixed by upgrading astroid to 4.4.0.

  Closes `#8755 <https://github.com/pylint-dev/pylint/issues/8755>`__

- Fix a crash on Windows with ``UnicodeEncodeError`` when the output contains characters
  that cannot be encoded with the encoding of the output stream. Such characters are now
  replaced with ``?`` instead. This also applies to the report of the ``symilar`` command.

  Closes `#9277 <https://github.com/pylint-dev/pylint/issues/9277>`__

- Files in package and namespace-directory arguments are expanded in deterministic
  order, independent of filesystem enumeration.

  Refs `#9943 <https://github.com/pylint-dev/pylint/issues/9943>`__

- On Windows, a path spelled differently from the file system (such as
  ``Tests\\Package\\mod.py`` for ``tests\\package\\mod.py``) no longer changes the
  derived module name, which avoids spurious ``invalid-name`` messages and linting
  the same file twice when two spellings are given. Differently cased
  ``__init__.py`` paths are covered as well.

  Closes `#10137 <https://github.com/pylint-dev/pylint/issues/10137>`__

- The MermaidJS output of ``pyreverse`` now honours ``--module-names=y``: each class is
  labelled with its module-qualified name, as the dot and PlantUML outputs already were.

  Closes `#10164 <https://github.com/pylint-dev/pylint/issues/10164>`__

- Checkers registered for ``For`` and ``With`` now also run on ``async for`` and
  ``async with``. The AST walker dispatches on the node's exact class name, so
  ``visit_for`` never received an ``AsyncFor`` even though ``AsyncFor`` is a
  subclass of ``For``. This makes ``useless-else-on-loop``,
  ``confusing-with-statement``, ``redeclared-assigned-name``,
  ``redefined-argument-from-local``, ``too-many-nested-blocks`` and the
  ``redefined-loop-name`` extension fire on the async forms. Imports used only in
  a type comment on ``async for`` or ``async with`` are no longer reported as
  ``unused-import``.

  ``unnecessary-dict-index-lookup``, ``unnecessary-list-index-lookup`` and
  ``unbalanced-dict-unpacking`` reach their ``async for`` handler now as well, but
  all three first have to infer a dict, a list or ``enumerate()`` as the iterated
  object, and none of those is an async iterator, so in practice they only apply
  to code that already raises ``TypeError`` at runtime.

  Closes `#11417 <https://github.com/pylint-dev/pylint/issues/11417>`__

- Fixed a crash when a class inherits from a slice of a call, like
  ``Unpack()[:]``.

  Fixed by upgrading astroid to 4.4.0.

  Closes `#11609 <https://github.com/pylint-dev/pylint/issues/11609>`__

- Fall back to a single process instead of crashing when ``--jobs`` is greater than one
  but a ``ProcessPoolExecutor`` cannot be created, for example in a sandbox that denies
  reading the semaphore limit.

  Closes `#11674 <https://github.com/pylint-dev/pylint/issues/11674>`__

- ``duplicate-code`` now reports every copy of a duplicated block instead of only the
  first two. Each message lists all the copies, so there are fewer messages and the
  number of duplicated lines in the statistics goes up. The message counts distinct
  files, so a group can list several locations in one file.

  Closes `#11679 <https://github.com/pylint-dev/pylint/issues/11679>`__

- ``ignore-comments`` in the similarities checker no longer truncates strings that contain
  ``#``; comments are now found by tokenizing the source.

  Closes `#11681 <https://github.com/pylint-dev/pylint/issues/11681>`__

- The "Duplication" report table now shows the number and percentage of
  duplicated lines found by the ``duplicate-code`` checker, instead of always
  showing zero.

  Refs `#11880 <https://github.com/pylint-dev/pylint/issues/11880>`__

- ``protected-access`` no longer flags a protected member accessed through a base
  class written with its module or outer class (``mod.Parent._foo(self)``), matching
  the bare form (``Parent._foo(self)``).

  Closes `#11884 <https://github.com/pylint-dev/pylint/issues/11884>`__

- Fix a crash in the ``magic-value`` extension when ``valid-magic-values`` contains a malformed escape sequence. Such values are now kept literally instead of raising ``UnicodeDecodeError``.

  Closes `#11892 <https://github.com/pylint-dev/pylint/issues/11892>`__

- Fix linting an explicit namespace package directory when an installed module
  with the same qualified name shadows it.

  Closes `#11902 <https://github.com/pylint-dev/pylint/issues/11902>`__

- ``unnecessary-dict-index-lookup`` (R1733) no longer crashes when the first element
  of an ``items()`` loop or comprehension target is not a plain name, as in
  ``[a[a] for x.x, y in d.items()]``.

  Closes `#11929 <https://github.com/pylint-dev/pylint/issues/11929>`__

- Avoid crashing when Astroid cannot infer an attribute during a protocol check.

  Closes `#11932 <https://github.com/pylint-dev/pylint/issues/11932>`__

- Fix a crash in ``no-member`` when ``super()`` is called with a name bound by a ``type`` statement (a TypeVar).

  Closes `#11944 <https://github.com/pylint-dev/pylint/issues/11944>`__

- Fix a crash in ``protected-access`` when Astroid cannot infer an attribute while looking up a class attribute through its metaclass.

  Closes `#11946 <https://github.com/pylint-dev/pylint/issues/11946>`__

- ``cyclic-import`` now reports the same cycles, in the same order, on every run.
  Before, the cycles found depended on the hash seed, so two runs on the same code
  could report different ``cyclic-import`` messages and give a different score.

  Refs `#11954 <https://github.com/pylint-dev/pylint/issues/11954>`__



Other Changes
-------------

- ``arguments-differ`` now describes how the kinds of parameters differ (positional-only,
  positional-or-keyword, keyword-only) when the total number of parameters is unchanged,
  instead of the confusing "Number of parameters was X and is now X". When only the
  names differ, it now says so.

  Closes `#5793 <https://github.com/pylint-dev/pylint/issues/5793>`__

- ``wrong-spelling-in-comment`` and ``wrong-spelling-in-docstring`` no longer end with
  an empty ``Did you mean: ''''?`` when there is no suggestion to show, for example with
  ``max-spelling-suggestions=0``.

  Closes `#6420 <https://github.com/pylint-dev/pylint/issues/6420>`__

- Document TOML escaping and the reserved backslashes in the ignore-paths option.

  Closes `#6963 <https://github.com/pylint-dev/pylint/issues/6963>`__

- Fix the programmatic ``run_pylint`` example to pass command-line arguments as
  a sequence.

  Closes `#8766 <https://github.com/pylint-dev/pylint/issues/8766>`__

- Clarify the distinction between the built-in design checker and the optional
  McCabe extension, including how to disable their messages individually.

  Fixes part of `#9174 <https://github.com/pylint-dev/pylint/issues/9174>`__

- ``pylint.checkers.utils.is_typing_member`` is deprecated: it is
  ``is_module_member(node, "typing.<name>")`` with the module filled in. Call
  ``is_module_member`` directly instead. ``is_typing_member`` will be removed in
  pylint 5.0.

  Refs `#11294 <https://github.com/pylint-dev/pylint/issues/11294>`__

- Document the ``no-header`` output format and the use of a custom reporter class
  with ``--output-format``.

  Closes `#11595 <https://github.com/pylint-dev/pylint/issues/11595>`__

- Remove support for launching pylint with Python 3.10.
  Code that supports Python 3.10 can still be linted with the ``--py-version=3.10`` setting.

  Refs `#11643 <https://github.com/pylint-dev/pylint/issues/11643>`__



Internal Changes
----------------

- Updating the functional tests output no longer removes an empty expected output
  specific to recent interpreters, like ``name.314.txt``, which made the tests of
  these interpreters use the expected output of older ones.

  Refs `#7362 <https://github.com/pylint-dev/pylint/issues/7362>`__

- New function ``pylint.checkers.utils.is_module_member`` permits checking whether a
  node is a member of a module, through the various import syntaxes and aliases. The
  ``typing`` checks that each rolled their own version of that question now share it.

  Refs `#11294 <https://github.com/pylint-dev/pylint/issues/11294>`__



Performance Improvements
------------------------

- The spelling checker is faster: about 20% on a run of only the spelling checks
  over pylint's own code. Words go through one filter instead of seven nested ones,
  and the dictionary's answer for each word is remembered for the rest of the run.

  Closes `#2249 <https://github.com/pylint-dev/pylint/issues/2249>`__

- Linting is about 2-3% faster. The checks on the return values of special methods,
  such as ``invalid-length-returned``, no longer infer the return value of every
  method, only of the special methods whose return value they check.

  Refs `#11802 <https://github.com/pylint-dev/pylint/issues/11802>`__

- ``use-list-literal`` and ``no-member`` no longer render every call or attribute as source text
  (``no-member`` still does when ``generated-members`` is set), ``bidirectional-unicode`` skips
  ASCII lines in UTF-8 files, and ``trailing-comma-tuple`` only examines comma tokens.

  Refs `#11804 <https://github.com/pylint-dev/pylint/issues/11804>`__

- The design checker no longer slows down as it goes through a project when the
  ``too-many-*`` function messages are disabled but ``too-many-positional-arguments``
  or ``keyword-arg-before-vararg`` is enabled: it kept a counter for every function
  it had seen and updated all of them on each statement. The callbacks behind
  ``dict-iter-missing-items``, ``magic-value-comparison`` and
  ``unbalanced-dict-unpacking`` are now skipped when all the messages they check are
  disabled.

  Refs `#11846 <https://github.com/pylint-dev/pylint/issues/11846>`__
