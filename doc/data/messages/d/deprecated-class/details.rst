The actual replacement needs to be studied on a case by case basis
by reading the deprecation warning or the release notes.

``EnvironmentError``, ``IOError``, ``WindowsError`` and the ``error`` class of ``mmap``,
``resource``, ``select`` and ``socket`` do not raise a deprecation warning. They are
aliases of ``OSError`` since Python 3.3, use ``OSError`` instead.
