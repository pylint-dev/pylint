If you need to make a change to the logic or functionality of the duplicated
code, you will need to identify all the places that need to be changed, which
can be time-consuming and error-prone. If there are multiple copies of the
same code, then you will also need to test each copy to ensure that the
functionality is correct. Duplicate code can be confusing for someone who is
trying to understand the logic and flow of the code if they come across multiple
identical or nearly identical blocks of code. The reader can then skim and
think something is identical when it actually isn't. This is particularly true
during review.

This check compares files passed to the same Pylint run. Checking each file
separately can miss duplicated code. See :ref:`checks-across-modules` for how
to run checks across multiple files together.

To exclude an intentional duplicate from the comparison, put
``# pylint: disable=duplicate-code`` on its own line before the repeated
block in one of the two files. Use ``# pylint: enable=duplicate-code``
after the block to resume checking in the same scope.

.. code-block:: python

    def reset(record):
        # pylint: disable=duplicate-code
        record.name = ""
        record.email = ""
        record.city = ""
        record.country = ""
        record.phone = ""
        record.age = 0
        # pylint: enable=duplicate-code
        record.save()

A ``disable`` comment at the end of a statement excludes only that line.
The remaining lines can still match. See :ref:`message-control` for more
on the scope of these comments.
