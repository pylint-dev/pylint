Add ``--trust-config``, and the ``PYLINT_TRUST_CONFIG`` environment variable, to
control whether the options of a configuration file that make pylint run code
are honoured. With ``--trust-config=never``, ``init-hook``, ``load-plugins``,
``output-format``, ``source-roots``, the C extension options,
``spelling-store-unknown-words``, and an ``evaluation`` that does more than
arithmetic on the message counters each keep their default value, and pylint
says which settings it ignored. This is meant for analysing a project you have
not reviewed.

It can only be set on the command line or in the environment, never in a
configuration file, since a file cannot be the one to declare itself trusted.

A new security page in the user guide explains that a configuration file is
executable content, lists every option concerned, and says what to do before
analysing code you have not reviewed.

Refs #11402
