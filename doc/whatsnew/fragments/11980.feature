Add a ``dataclass-field-hash-mismatch`` check to the ``eq-without-hash``
extension. It warns when a dataclass field sets ``compare=False`` and
``hash=True`` while the dataclass generates both ``__eq__`` and ``__hash__``,
since the generated ``__eq__`` ignores the field but the generated ``__hash__``
includes it.

Refs #11980
