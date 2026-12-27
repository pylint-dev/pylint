"""Looking for the property of a setter used to crash in these classes."""

# pylint: disable=undefined-variable,too-few-public-methods,function-redefined
# pylint: disable=used-before-assignment


class Meta(type):
    """A metaclass."""


Meta.arg1, _ = unknown


class Parent(metaclass=Meta):
    """The metaclass has an attribute named like the property, not inferable."""

    @property
    def arg1(self):  # [missing-raises-doc]
        """int: The value.

        Raises
        ------
        RuntimeError
            Never, but the section makes it a Numpy docstring.
        """
        return 10

    @arg1.setter
    def arg1(self, value):  # [unused-argument]
        raise AttributeError()


class Child:
    """The setter is defined in a method, its name is not one of the class."""

    def method(self):
        """Return a setter."""

        @arg1.setter
        def arg1(self, value):  # [unused-argument, unused-argument]
            raise AttributeError()

        return arg1


class Other:
    """A method comes before the property of the same name."""

    def arg1(self):
        """Not the property."""

    @property
    def arg1(self):  # [missing-raises-doc]
        """int: The value.

        Raises
        ------
        RuntimeError
            Never, but the section makes it a Numpy docstring.
        """
        return 10

    @arg1.setter
    def arg1(self, value):  # [unused-argument]
        raise AttributeError()
