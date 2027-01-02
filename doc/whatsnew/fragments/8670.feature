Add the ``ignored-useless-suppressions`` option, a list of message ids or symbols for which
``useless-suppression`` is not emitted. This is useful when a message is only raised with
some of the configurations, platforms or Python versions used to lint the same code.

Closes #8670
