The directory where pylint stores persistent data (the statistics it compares
between runs and the crash report templates) can now be set with the
``cache-dir`` option, either on the command line or from a configuration file
such as ``[tool.pylint.main]`` in ``pyproject.toml``. The option takes precedence
over the ``PYLINTHOME`` environment variable, which keeps working.

Closes #8443
