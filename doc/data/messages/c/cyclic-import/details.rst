The good code is just an example. There are various strategies to resolving
cyclic imports and the best choice relies heavily on the context of the code
and the affected modules.

This check looks for cycles between the modules passed to the same Pylint run.
Checking each file separately can miss a cycle. See :ref:`checks-across-modules`
for how to run checks across multiple files together.
