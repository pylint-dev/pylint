"""An access that handles ``AttributeError`` expects the attribute to be missing."""
# pylint: disable=missing-docstring,too-few-public-methods
# pylint: disable=attribute-defined-outside-init

import contextlib


class HandledAttributeError:
    def assigned_after_the_try(self):
        try:
            return self.cached
        except AttributeError:
            pass
        self.cached = 1
        return self.cached

    def several_exceptions(self):
        try:
            self.resource.close()
        except (AttributeError, OSError):
            print("not open")
        self.resource = None

    def suppressed(self):
        with contextlib.suppress(AttributeError):
            print(self.optional)
        self.optional = 1


class HandledInCalledMethod:
    def __init__(self):
        self.reset()
        self.resource = None

    def reset(self):
        try:
            print(self.resource)
        except AttributeError:
            print("not open")


class HandledAroundCall:
    def __init__(self):
        try:
            self.reset()
        except AttributeError:
            print("not open")
        self.resource = None

    def reset(self):
        print(self.resource)


class NotHandled:
    def other_exception(self):
        try:
            print(self.other)  # [access-member-before-definition]
        except ValueError:
            pass
        self.other = 1

    def any_exception(self):
        try:
            print(self.broad)  # [access-member-before-definition]
        except Exception:  # pylint: disable=broad-exception-caught
            pass
        self.broad = 1

    def in_handler(self):
        try:
            print("no access")
        except AttributeError:
            print(self.handler)  # [access-member-before-definition]
        self.handler = 1

    def other_suppressed(self):
        with contextlib.suppress(ValueError):
            print(self.suppressed)  # [access-member-before-definition]
        self.suppressed = 1
