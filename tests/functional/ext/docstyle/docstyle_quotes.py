"""Checks of Dosctrings 'bad-docstring-quotes'"""
# pylint: disable=docstring-first-line-empty,too-few-public-methods,missing-class-docstring, undefined-variable,non-ascii-name


class FFFF:
    def method1(self):  # [bad-docstring-quotes]
        '''
        Test Triple Single Quotes docstring
        '''

    def method2(self):  # [bad-docstring-quotes]
        "bad docstring 1"

    def method3(self):  # [bad-docstring-quotes]
        'bad docstring 2'

    def method4(self):  # [bad-docstring-quotes]
        ' """bad docstring 3 '

    @check_messages("bad-open-mode", "redundant-unittest-assert", "deprecated-module")
    def method5(self):
        """Test OK 1 with decorators"""

    def method6(self):
        r"""Test OK 2 with raw string"""

    def method7(self):
        u"""Test OK 3 with unicode string"""


def function2():
    """Test Ok"""


# Comments before a docstring do not affect which quotes the docstring uses.
def single_after_comment():  # [bad-docstring-quotes]
    # Explain the function.
    '''Function documentation.'''


def double_after_comment():
    # Alternative delimiter: '''
    """Function documentation."""


class ClassWithComment:  # [bad-docstring-quotes]
    # Explain the class.

    '''Class documentation.'''


class CorrectClassWithComment:
    # Alternative delimiter: '''
    """Class documentation."""


def multiline_signature(  # [bad-docstring-quotes]
    _value,
):
    'Function documentation.'


def inline_docstring(): "Inline documentation."  # [bad-docstring-quotes]


def cafe(): """Correct."""


def café(): """Correct."""


def café_block():
    """Correct."""


def café_single(): 'Incorrect.'  # [bad-docstring-quotes]


class Café: "Incorrect."  # [bad-docstring-quotes]
