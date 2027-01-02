``pyreverse`` now shows the relationships with the classes used inside complex type
annotations, like ``A | None``, ``Union[A, B]`` or ``dict[str, list[A]]``, including the
annotations of class attributes and dataclass fields. ``--class``, ``--show-associated`` and
``--all-associated`` follow these annotations too.

Refs #6737
