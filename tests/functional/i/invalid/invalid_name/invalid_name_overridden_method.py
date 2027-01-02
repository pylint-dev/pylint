"""Tests for the name checker on methods overriding a base class method.

The name of a method that overrides a base class method is dictated by the
base class and is not checked, but the names of its arguments are the
subclass's own choice and are checked. Only the argument names that are
inherited from the base class are exempt.
"""
# pylint: disable=missing-class-docstring,missing-function-docstring
# pylint: disable=too-few-public-methods,useless-parent-delegation


def function(BadArgument):  # [invalid-name]
    """A plain function is not affected by the override."""
    print(BadArgument)


class Base:
    """Base class."""

    def __init__(self, config):
        """Constructor."""
        self.config = config

    def method(self, verbose):
        """A method that gets overridden below."""
        print(verbose)


class Overridden(Base):
    """The argument names of an overridden method are checked."""

    def __init__(self, Config):  # [invalid-name]
        """The argument name is the subclass's own choice."""
        super().__init__(Config)

    def method(self, Verbose):  # [invalid-name, arguments-renamed]
        """The argument name is the subclass's own choice."""
        super().method(Verbose)


class Inherited(Base):
    """The argument names inherited from the base class are not checked."""

    def __init__(self, config):
        """Keep the inherited argument name."""
        super().__init__(config)

    def method(self, verbose):
        """Keep the inherited argument name."""
        super().method(verbose)


class Disallowed(Base):
    """The argument names of an overridden method are checked as well."""

    def method(self, foo):  # [disallowed-name, arguments-renamed]
        """``foo`` is part of the default ``bad-names`` list."""
        super().method(foo)


class Shadowed:
    """Shadows the method of ``Base`` with a plain class attribute."""

    method = None


class Shadowing(Shadowed, Base):
    """The overridden method is not the closest ancestor's attribute."""

    def method(self, BadName):  # [invalid-name, arguments-renamed]
        """The argument name is the subclass's own choice."""
        print(BadName)


class PositionalOnlyBase:
    """Base class with positional-only arguments."""

    def method(self, base_only, /, verbose):
        """A method that gets overridden below."""
        print(base_only, verbose)


class PositionalOnlyOverridden(PositionalOnlyBase):
    """Positional-only argument names of an overridden method are checked."""

    def method(self, BaseOnly, /, verbose):  # [invalid-name]
        """The positional-only argument name is the subclass's own choice."""
        print(BaseOnly, verbose)


class PositionalOnlyInherited(PositionalOnlyBase):
    """Positional-only argument names inherited from the base class are not checked."""

    def method(self, base_only, /, verbose):
        """Keep the inherited positional-only argument name."""
        print(base_only, verbose)
