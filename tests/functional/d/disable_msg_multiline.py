"""A list of messages can continue in the comments on the following lines."""
# pylint: disable=missing-function-docstring,
# pylint: missing-class-docstring,too-few-public-methods

# pylint: disable-next=invalid-name, unused-argument
# pylint: dangerous-default-value,
# pylint: redefined-builtin
def function_A(id=[]):
    return 1


# +1: [invalid-name, unused-argument, dangerous-default-value, redefined-builtin]
def function_B(id=[]):
    return 1


class MyClass:
    def inline(self):
        X = self.a  # pylint: disable=invalid-name; each line can have an explanation
        # pylint: no-member, # like this one
        # pylint: unused-variable
        Y = self.b  # [invalid-name, no-member, unused-variable]

    def inside_a_call(self):
        print(
            self.a,  # pylint: disable=expression-not-assigned
            # pylint: no-member
            self.b,  # [no-member]
        )

    def list_starting_on_the_second_line(self):
        # pylint: disable=
        # pylint: no-member
        return self.a

    def enable(self):
        # pylint: disable=no-member, invalid-name
        X = self.a  # pylint: disable=unused-variable
        # pylint: enable=invalid-name,
        # pylint: no-member
        return self.b  # [no-member]

    def after_a_backslash(self):
        if self.a and \
            self:  # pylint: disable=invalid-name,
            # pylint: no-member
            return self.b  # [no-member]
        return 1


def not_a_continuation():
    # pylint: disable=invalid-name

    # +1: [unrecognized-inline-option]
    # pylint: unused-variable
    X = 1  # [unused-variable]
    # pylint: disable=unused-variable
    # +1: [unrecognized-inline-option]
    # pylint: this is a sentence
    # pylint: disable=unused-variable
    # +1: [unrecognized-inline-option]
    # This works around pylint: multiple-statements
    Z = 1; Y = 2  # pylint: multiple-statements # [multiple-statements, unrecognized-inline-option]


# +1: [unknown-option-value]
# pylint: disable=unused-variable,
# pylint: not-a-message
