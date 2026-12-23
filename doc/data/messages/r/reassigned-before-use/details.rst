Only names assigned twice directly in a class body are reported. Reassigning a name
in a module or a function is not, because a default value that is replaced later on
is common there.

Names that match ``dummy-variables-rgx`` are ignored. By default this includes names
such as ``_private``, but not special names such as ``__eq__``.
