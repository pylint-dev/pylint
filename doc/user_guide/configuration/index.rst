.. _all-configurations-options:

=============
Configuration
=============

Pylint is highly configurable. There are a lot of options to follow the needs of
various projects and a lot of checks to activate if they suit your style.

You can generate a sample configuration file with ``--generate-toml-config``
or ``--generate-rcfile``. Every option present on the command line before this
will be included in the file.

For example::

    pylint --disable=bare-except,invalid-name --class-rgx='[A-Z][a-z]+' --generate-toml-config

In practice, it is often better to create a minimal configuration file which only contains
configuration overrides. For all other options, Pylint will use its default values.

.. tip::

    TOML basic strings use backslashes as escape characters, so each literal
    backslash must be doubled. Pylint's generated TOML configuration does this
    automatically. When writing regular expression options by hand, single-quoted
    `literal strings <https://toml.io/en/v1.0.0#string>`_ avoid the extra escaping.

    In the ``ignore-paths`` option a backslash is a Windows path separator. The only
    character it can escape is a dot: ``\.``. This does not work if the dot is followed
    by ``*``, ``+`` or ``?`` (``tests\.*``), or if the pattern has a single backslash
    before any other character except a slash (``tests\unit``). Then every backslash in
    the pattern is a separator. Use a character class instead of other escapes, such as
    ``[0-9]`` for ``\d``. For example:

    .. code-block:: toml

       [tool.pylint.main]
       ignore-paths = ['^.*/migrations/.*\.py$']

.. note::

    The internals that create the configuration files fall back to the default values if
    no other value was given. This means that some values depend on the interpreter that
    was used to generate the file. Most notably ``py-version``, see
    :ref:`its default value <py-version-option>`.

Some of these options make Pylint run code that the configuration file chooses,
so a configuration file is executable content. See :ref:`security` before using
a configuration file that came with a project you do not trust.

.. toctree::
   :maxdepth: 2
   :titlesonly:

   all-options
