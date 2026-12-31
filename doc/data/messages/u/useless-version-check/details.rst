``py-version`` defaults to the lower bound of ``requires-python`` in
``pyproject.toml``, else to the interpreter running pylint. With
``python_requires`` in ``setup.py`` or ``setup.cfg``, set ``py-version``.

Only the lower bound is checked: ``sys.version_info >= (3, 42)`` is never reported.
