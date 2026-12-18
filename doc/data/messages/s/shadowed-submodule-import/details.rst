In ``__init__.py``, ``from .send import send`` binds the name ``send`` in the package
namespace to the function. The submodule ``package.send`` is first set as an attribute
of the package when it is imported, and the ``from`` import then replaces it. Code using
``package.send`` gets the function, not the module, and what it gets can depend on the
order of the imports.

This message is disabled by default, because the pattern is common and intentional in
some packages (for example ``unittest.main``). Enable it with
``--enable=shadowed-submodule-import``.
