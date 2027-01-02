``--trust-config`` now defaults to ``ask``: pylint asks once about a
configuration file it found on its own when that file sets an option that runs
code, and remembers the answer. It asks only when there is someone to answer,
so a pipeline, a pre-commit hook or an editor behaves exactly as before. Naming
a configuration file with ``--rcfile`` is already an answer, and a file that
sets none of those options is never asked about.

Refs #11403
