"""Test that a pragma has an effect when separated by a backslash."""
# pylint: disable=too-few-public-methods

class Foo:
    """block-disable test"""

    def meth3(self):
        """test one line disabling"""
        print(self.bla) \
           # pylint: disable=no-member


class Bar:
    """A trailing pragma on a backslash continuation line applies to all of it."""

    def meth4(self):
        """test inline disabling on the continued line"""
        if self.x or \
                self.y:  # pylint: disable=no-member
            pass
