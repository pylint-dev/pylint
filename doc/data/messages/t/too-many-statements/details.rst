This check measures statements, not lines of source code. Blank lines and comments
do not contribute to the count, and splitting a statement across several lines
does not increase it. The limit is configured with ``max-statements``.

Statements inside nested functions also contribute to the enclosing function's
count. Moving code into an inner function therefore does not isolate that code
from this check. Each nested function is also checked against the limit itself.

For example, with ``--max-statements=4``, the outer function below triggers
``too-many-statements`` even though its only action is to call an inner function:

.. code-block:: python

    def print_report():  # [too-many-statements]
        def print_header():
            print("Report")
            print("======")
            print("Results")

        print_header()

Nested functions can be useful for capturing local state, but their bodies still
add code to understand when reading the enclosing function. They are also harder
to test or patch independently. When a helper does not need a closure, consider
moving it to module scope, where its statements are counted separately:

.. code-block:: python

    def _print_header():
        print("Report")
        print("======")
        print("Results")

    def print_report():
        _print_header()

Both functions in this version are within the same ``max-statements=4`` limit.
If keeping the code together makes it clearer, you can instead adjust the limit
or locally disable ``too-many-statements`` for that function.
