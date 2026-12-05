================
 Running Pylint
================

On module packages or directories
---------------------------------

Pylint is meant to be called from the command line. The usage is ::

   pylint [options] modules_or_packages

By default the ``pylint`` command only accepts a list of python modules and packages.
On versions below 2.15, specifying a directory that is not an explicit package
(with ``__init__.py``) results in an error::

    pylint mydir
    ************* Module mydir
    mydir/__init__.py:1:0: F0010: error while code parsing: Unable to load file mydir/__init__.py:
    [Errno 2] No such file or directory: 'mydir/__init__.py' (parse-error)

Thus, on versions before 2.15 using the ``--recursive=y`` option allows for linting a namespace package::

    pylint --recursive=y mydir mymodule mypackage

This option makes ``pylint`` attempt to discover all modules (files ending with ``.py`` extension)
and all explicit packages (all directories containing a ``__init__.py`` file).

Pylint **will not import** this package or module, but it does use Python internals
to locate them and as such is subject to the same rules and configuration.
You should pay attention to your ``PYTHONPATH``, since it is a common error
to analyze an installed version of a module instead of the development version.

On files
--------

It is also possible to analyze Python files, with a few restrictions. As a convenience,
you can give it a file name if it's possible to guess a module name from the file's
path using the python path. Some examples:

``pylint mymodule.py`` should always work since the current working
directory is automatically added on top of the python path

``pylint directory/mymodule.py`` will work if: ``directory`` is a python
package (i.e. has an ``__init__.py`` file), an implicit namespace package
or if ``directory`` is in the python path.

With implicit namespace packages
--------------------------------

If the analyzed sources use implicit namespace packages (PEP 420), the source root(s) should
be specified using the ``--source-roots`` option. Otherwise, the package names are
detected incorrectly, since implicit namespace packages don't contain an ``__init__.py``.

Globbing support
----------------

It is also possible to specify both directories and files using globbing patterns::

   pylint [options] packages/*/src

Command line options
--------------------

.. _run_command_line:

First of all, we have two basic (but useful) options.

--version             show program's version number and exit
-h, --help            show help about the command line options

Pylint is architected around several checkers. You can disable a specific
checker or some of its messages or message categories by specifying
``--disable=<symbol>``. If you want to enable only some checkers or some
message symbols, first use ``--disable=all`` then
``--enable=<symbol>`` with ``<symbol>`` being a comma-separated list of checker
names and message symbols. See the list of available features for a
description of provided checkers with their functionalities.
The ``--disable`` and ``--enable`` options can be used with comma-separated lists
mixing checkers, message ids and categories like ``-d C,W,no-error,design``

It is possible to disable all messages with ``--disable=all``. This is
useful to enable only a few checkers or a few messages by first
disabling everything, and then re-enabling only what you need.

Each checker has some specific options, which can take either a yes/no
value, an integer, a python regular expression, or a comma-separated
list of values (which are generally used to override a regular
expression in special cases). For a full list of options, use ``--help``

Specifying all the options suitable for your setup and coding
standards can be tedious, so it is possible to use a configuration file to
specify the default values.  You can specify a configuration file on the
command line using the ``--rcfile`` option.  Otherwise, Pylint searches for a
configuration file in the following order and uses the first one it finds:

#. ``pylintrc`` in the current working directory
#. ``pylintrc.toml`` in the current working directory,
   providing it has a ``tool.pylint`` table.
#. ``.pylintrc`` in the current working directory
#. ``.pylintrc.toml`` in the current working directory,
   providing it has a ``tool.pylint`` table.
#. ``pyproject.toml`` in the current working directory,
   providing it has a ``tool.pylint`` table.
   Options can be placed directly in ``[tool.pylint]`` or in sub-tables,
   for example ``[tool.pylint.'MESSAGES CONTROL']``. Options can also be passed
   in on the command line.
#. ``setup.cfg`` in the current working directory,
   providing it has a ``pylint`` section or a section beginning with ``pylint.``.
#. ``tox.ini`` in the current working directory,
   providing it has a ``pylint`` section or a section beginning with ``pylint.``.
#. If the current working directory is in a Python package, Pylint searches
   up the hierarchy of Python packages until it finds a ``pylintrc``,
   ``pylintrc.toml``, ``.pylintrc`` or ``.pylintrc.toml`` file. Here, a
   ``.toml`` file is used even if it has no ``tool.pylint`` table.
   This allows you to specify coding standards on a module-by-module
   basis.  Of course, a directory is judged to be a Python package if it
   contains an ``__init__.py`` file.
#. The nearest ``pyproject.toml`` up the directory hierarchy, providing it has a
   ``tool.pylint`` table. The search stops at the first ``pyproject.toml`` found,
   even if it has no ``tool.pylint`` table, at a directory containing a
   ``.git``/``.hg`` directory, or at the file system root.
#. The file named by environment variable ``PYLINTRC``
#. if you have a home directory which isn't ``/root``:

   #. ``.pylintrc`` in your home directory
   #. ``.config/pylintrc`` in your home directory

#. ``/etc/pylintrc``

The ``--generate-toml-config`` option will generate a commented configuration file
on standard output according to the current configuration and exit. This
includes:

* Any configuration file found as explained above
* Options appearing before ``--generate-toml-config`` on the Pylint command line

Of course you can also start with the default values and hand-tune the
configuration.

Other useful global options include:

--ignore=<file[,file...]>  Files or directories to be skipped. They should be
                           base names, not paths.
--output-format=<format>   Select output format (text, json, custom).
--msg-template=<template>  Modify text output message template.
--list-msgs                Generate pylint's messages.
--list-msgs-enabled        Display a list of what messages are enabled and
                           disabled with the given configuration.
--full-documentation       Generate pylint's full documentation, in reST
                             format.

Parallel execution
------------------

It is possible to speed up the execution of Pylint. If the running computer
has more CPUs than one, then the work for checking all files could be spread across all
cores via Pylints's sub-processes.

This functionality is exposed via the ``-j`` command-line parameter.
If the provided number is 0, then the total number of CPUs will be autodetected and used.

Example::

  pylint -j 4 mymodule1.py mymodule2.py mymodule3.py mymodule4.py

This will spawn 4 parallel Pylint sub-process, where each provided module will
be checked in parallel. Discovered problems by checkers are not displayed
immediately. They are shown just after checking a module is complete.

You can also do your own parallelization by launching pylint multiple times on subsets
of your files (like ``pre-commit`` with the default ``require_serial=false`` does).
Be aware, though: pylint should analyse all your code at once in order to best infer
the actual values that result from calls. If only some of the files are given, pylint
might miss a particular value's type and produce inferior inference for the subset.
It can also be unexpectedly different when the file set changes because the new
slicing can change the inference. So, don't do this if correctness and determinism
are important to you.

.. _checks-across-modules:

Checks across multiple files
----------------------------

The following is the complete list of checks bundled with Pylint that combine
information from the modules passed to a single run:

.. list-table::
   :header-rows: 1

   * - Message
     - Information combined across checked modules
   * - :ref:`cyclic-import`
     - Import relationships, to find cycles between modules.
   * - :ref:`duplicate-code`
     - Source lines, to find similar code in different files.

Third-party plugins may provide additional checks that combine information
across checked modules.

For example, a cycle between two modules or duplicated code in two files can be
missed if the files are checked in separate Pylint invocations. Run these checks
on the whole package together::

   pylint --disable=all --enable=cyclic-import,duplicate-code mypackage

For quicker feedback on changed files, you can disable these checks in that run::

   pylint --disable=cyclic-import,duplicate-code changed.py

Other checks use inference to inspect imported modules, even if those modules
are not passed to Pylint on the command line. For example, :ref:`no-member` can
inspect an object defined in an imported module. Changing that object's
attributes can affect diagnostics in an unchanged module that uses it.

Keep a normal whole-project run as well, for example in continuous integration.
Running only the two messages above on the whole project does not replace
running all enabled checks on it.

Exit codes
----------

Pylint returns bit-encoded exit codes.

=========  =========================
exit code  meaning
=========  =========================
0          no error
1          fatal message issued
2          error message issued
4          warning message issued
8          refactor message issued
16         convention message issued
32         usage error
=========  =========================

For example, an exit code of ``20`` means there was at least one warning message (4)
and at least one convention message (16) and nothing else.
