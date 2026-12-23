Add the ``strict-useless-suppression`` option. When enabled, ``useless-suppression``
is also emitted for the ``deprecated-*`` messages, which are skipped by default because
a suppression may only be needed when linting with another Python version.

Closes #5898
