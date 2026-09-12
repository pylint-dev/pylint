.. _security:

========
Security
========

Pylint is designed to be extended by the project it analyses. A configuration
file can add checkers, change how the score is computed, or run a snippet of
Python before the analysis starts. That flexibility has a consequence worth
stating plainly:

.. warning::

    Running Pylint on a project runs code that the project controls. Treat
    ``pylint some-repository/`` the way you would treat ``python
    some-script.py``, not the way you would treat ``cat``.

Many editors ask whether you trust a project before they start analysing it.
Pylint asks too, but only in a terminal and only about a configuration file it
found by itself, as described :ref:`below <trust-question>`. In a pipeline,
a pre-commit hook or an editor, nobody is asked, so the decision is yours to
make before you run it.

Configuration options that execute code
---------------------------------------

These options are part of Pylint's design, and each of them can run code that
the configuration file chooses:

:ref:`init-hook <init-hook-option>`
    The value is passed to :func:`exec`, before anything else happens -- before
    plugins are loaded and before any file is analysed.

:ref:`evaluation <evaluation-option>`
    The expression used to compute your score is passed to :func:`eval`. The
    :ref:`score <score-option>` option is on by default, so this runs on an
    ordinary analysis. An expression that only does arithmetic on the message
    counters cannot do anything else, but :func:`eval` accepts any expression.

:ref:`load-plugins <load-plugins-option>`
    Each named module is imported, which runs its top level code, and then its
    ``register()`` function is called.

:ref:`output-format <output-format-option>`
    A value containing a dot is treated as the path to a reporter class, which
    is imported. A value of the form ``name:file`` also opens ``file`` for
    writing.

:ref:`unsafe-load-any-extension <unsafe-load-any-extension-option>`, :ref:`extension-pkg-allow-list <extension-pkg-allow-list-option>`, :ref:`extension-pkg-whitelist <extension-pkg-whitelist-option>`
    C extensions listed here are imported into the running interpreter, which
    runs their initialisation code.

:ref:`source-roots <source-roots-option>`
    These directories are added to the front of ``sys.path``, so they take
    priority when Pylint imports anything during the analysis.

:ref:`spelling-store-unknown-words <spelling-store-unknown-words-option>`
    Every unknown word found in the analysed code is appended to the file named
    by :ref:`spelling-private-dict-file <spelling-private-dict-file-option>`,
    wherever the configuration file says it is.

Where the configuration comes from
-----------------------------------

If you do not pass ``--rcfile``, Pylint looks for a configuration file on its
own. It reads ``pylintrc``, ``pylintrc.toml``, ``.pylintrc``,
``.pylintrc.toml``, ``pyproject.toml``, ``setup.cfg`` and ``tox.ini`` from the
current directory. If none is there it walks *up* the directory tree: through
the enclosing Python packages looking for a ``pylintrc``, then to the nearest
``pyproject.toml``, stopping only when it reaches a ``.git`` or ``.hg``
directory or the root of the file system. The full list is in
:ref:`the section on configuration files <config_file_discovery>`.

So a configuration file you never opened, sitting in a directory you happened
to be in, is enough. Suppose you clone a project called ``fruit-salad`` and run
Pylint inside it:

.. code-block:: toml

    # fruit-salad/pyproject.toml, written by whoever wrote the project
    [tool.pylint.main]
    init-hook = "print('this runs before anything is analysed')"

.. code-block:: console

    $ cd fruit-salad
    $ pylint banana.py
    this runs before anything is analysed
    ...

Nothing was passed on the command line, and ``banana.py`` itself is irrelevant:
the code came from the configuration file.

.. _trust-question:

Being asked about a configuration
----------------------------------

When Pylint finds a configuration file on its own, that file sets one of the
options above, and there is someone at the keyboard, Pylint asks before acting
on it:

.. code-block:: text

    pylint: this configuration can run code.

      Configuration file : /home/you/src/fruit-salad/pyproject.toml
      Settings that run code:
        init-hook = import sys; sys.path.append('tools')  -> it is run with exec()

    If you do not trust the authors of this project, answer "n". Pylint
    will still run; these settings will keep their default value.
    Your answer is remembered in /home/you/.config/pylint/trust.json.

    Trust this configuration? Answer yes, once, or no (the default):

The question is asked once per configuration file. Answering ``yes`` remembers
the answer, ``once`` accepts this run only, and ``no`` refuses, which is the
same as ``--trust-config=never`` for that file. A single letter will do. Only the settings above are
remembered, so editing an unrelated part of ``pyproject.toml`` does not ask
again, while changing one of them does.

Pylint never asks when you named the configuration file yourself with
``--rcfile``, when the file sets none of these options, or when there is nobody
to answer -- in a pipeline, a pre-commit hook or an editor. In those cases it
behaves as it always has and honours the file, because failing there would stop
every project that uses ``init-hook`` to set ``sys.path``. Use
``--trust-config=never`` to refuse without being asked.

To forget every answer, delete ``trust.json``. Its location follows your
platform's configuration directory, and is deliberately not the Pylint cache:
a cache may be wiped or restored from a build artifact, and ``PYLINTHOME`` can
be pointed anywhere, including by the project being analysed.

Analysing code you do not trust
--------------------------------

If you need to run Pylint over code you have not reviewed:

* Run it in a container, a virtual machine, or under a separate user account
  that owns nothing you care about.
* Pass ``--rcfile`` pointing at a configuration file *you* wrote. An explicit
  ``--rcfile`` stops the search described above, so no file from the analysed
  project is read.
* Pass :ref:`--trust-config=never <trust-config-option>`, or set
  ``PYLINT_TRUST_CONFIG=never`` in the environment. Every option listed above then keeps its default value, whatever
  the configuration file says (an ``evaluation`` that only does arithmetic on
  the message counters is kept), and Pylint prints one line per setting it
  ignored. The analysis still runs and the exit code is unchanged.
* In continuous integration that analyses pull requests from outside
  contributors, run the job without access to your secrets.

``--trust-config`` can only be given on the command line or through the
environment. A configuration file that sets ``trust-config`` is refused, with a
message saying so, because a file cannot be the one to declare itself
trustworthy.

.. note::

    ``--trust-config=never`` is hardening, not a sandbox. It covers the options
    listed above, and that list is what Pylint knows about today.

The third point above is worth expanding. If your pipeline checks out an
untrusted branch, it is usually already running that branch's workflow
definition, and it has often already run ``pip install`` on that branch, which
executes the project's build backend. In that situation Pylint is not the weak
link, and securing it alone would not help.

What Pylint does protect you from
----------------------------------

Pylint does not import the modules it analyses; it reads and parses them. Two
deliberate protections are worth knowing:

* ``python -m pylint`` no longer puts the current directory at the front of
  ``sys.path``. Without that fix, a file named after a standard library module
  would be imported by Pylint itself.
* C extensions are not imported unless you list them, because importing a C
  extension runs its code. This is why
  :ref:`extension-pkg-allow-list <extension-pkg-allow-list-option>` exists.

The line is between what Pylint does on its own, where we do defend you, and
what a configuration tells Pylint to do, which Pylint carries out.

Reporting a security issue
---------------------------

See `SECURITY.md
<https://github.com/pylint-dev/pylint/blob/main/.github/SECURITY.md>`_ for our
coordinated disclosure plan.

Please note that the behaviour described on this page is intended. A
configuration file that runs code is Pylint working as designed, and reports
that only demonstrate it are not treated as vulnerabilities. Reports about
Pylint running code you did *not* configure it to run are very welcome.
