"""Don't compare the signatures of overriding methods when one of them is
decorated with one of the ``signature-mutators``.

https://github.com/pylint-dev/pylint/issues/5285
"""

# pylint: disable=missing-class-docstring, missing-function-docstring, too-few-public-methods, unused-argument

from functools import wraps


def mutation_decorator(func):
    """Replace ``func(self, request, metadata)`` with ``wrapper(self, stream)``."""

    @wraps(func)
    def wrapper(self, stream):
        return func(self, stream.request, stream.metadata)

    return wrapper


def other_mutation_decorator(func):
    """Replace the signature of ``func`` with ``(self, *args, **kwargs)``."""

    @wraps(func)
    def wrapper(self, *args, **kwargs):
        return func(self, *args, **kwargs)

    return wrapper


def not_a_mutation_decorator(func):
    return func


class Base:
    def handle(self, stream):
        pass

    def receive(self, stream):
        pass

    def send(self, stream, timeout=None):
        pass

    @mutation_decorator
    def mutated_in_parent(self, request, metadata):
        pass


class Child(Base):
    @mutation_decorator
    def handle(self, request, metadata):
        pass

    @other_mutation_decorator
    def receive(self, request):
        pass

    @other_mutation_decorator
    def send(self, stream, timeout):
        pass

    def mutated_in_parent(self, stream):
        pass


class ChildWithoutMutation(Base):
    @not_a_mutation_decorator
    def handle(self, request, metadata):  # [arguments-differ]
        pass

    @not_a_mutation_decorator
    def receive(self, request):  # [arguments-renamed]
        pass

    @not_a_mutation_decorator
    def send(self, stream, timeout):  # [signature-differs]
        pass
