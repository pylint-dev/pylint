A generator expression can avoid building a temporary list before passing its
values to a function. This can reduce peak memory for large inputs, especially
when the function consumes values one at a time.

Iterating over a generator can take longer because it must resume to yield
each value. For example, ``sorted()`` still builds a sorted list and
``frozenset()`` still builds a frozen set, even when given a generator.
When this trade-off matters, measure both forms with representative inputs to
see whether the memory savings are worth the extra time.

See :pep:`289` for background and examples involving ``max()``, ``min()``,
and ``sum()``.
