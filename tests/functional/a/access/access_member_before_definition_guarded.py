"""An access that follows a ``hasattr`` or ``getattr`` test is not reported."""
# pylint: disable=missing-docstring,too-few-public-methods,invalid-name
# pylint: disable=attribute-defined-outside-init,no-else-return,too-many-instance-attributes


class GuardedByHasattr:
    def in_body(self):
        if hasattr(self, "body"):
            print(self.body)
        self.body = 1

    def in_and(self, other):
        if hasattr(self, "conjunct") and self.conjunct != other:
            print(self.conjunct)
        self.conjunct = other

    def in_or(self, other):
        if not hasattr(self, "disjunct") or self.disjunct != other:
            self.disjunct = other

    def in_else(self):
        if not hasattr(self, "orelse"):
            print("not yet")
        else:
            print(self.orelse)
        self.orelse = 1

    def in_conditional_expression(self):
        previous = self.ternary if hasattr(self, "ternary") else None
        self.ternary = 1
        return previous

    def in_loop(self):
        while hasattr(self, "looped"):
            print(self.looped)
        self.looped = 1

    def after_early_return(self):
        if not hasattr(self, "returned"):
            return
        print(self.returned)
        self.returned = 1

    def after_assert(self):
        assert hasattr(self, "asserted")
        print(self.asserted)
        self.asserted = 1

    def with_variable(self):
        known = hasattr(self, "remembered")
        if known:
            print(self.remembered)
        self.remembered = 1

    def in_nested_statement(self, values):
        if hasattr(self, "nested"):
            for value in values:
                if value:
                    self.nested.append(value)
        self.nested = values


class GuardedByGetattr:
    def truthy(self):
        if getattr(self, "cached", None):
            self.cached.close()
        self.cached = open("file", encoding="utf-8")  # pylint: disable=consider-using-with

    def is_not_none(self):
        if getattr(self, "folder", None) is not None:
            return self.folder
        else:
            self.folder = "folder"
            return self.folder

    def is_none(self, other):
        if getattr(self, "size", None) is None or self.size != other:
            self.size = other


class GuardedInCalledMethod:
    def __init__(self):
        self.reset()
        self.resource = None

    def reset(self):
        if hasattr(self, "resource"):
            print(self.resource)


class GuardedCall:
    def __init__(self):
        if hasattr(self, "resource"):
            self.reset()
        self.resource = None

    def reset(self):
        print(self.resource)


class NotGuarded:
    def other_attribute(self):
        if hasattr(self, "unrelated"):
            print(self.attribute)  # [access-member-before-definition]
        self.attribute = 1

    def other_object(self, other):
        if hasattr(other, "owned"):
            print(self.owned)  # [access-member-before-definition]
        self.owned = 1

    def other_test(self, flag):
        if flag:
            print(self.flagged)  # [access-member-before-definition]
        self.flagged = flag

    def without_default(self):
        print(getattr(self, "required"))
        print(self.required)  # [access-member-before-definition]
        self.required = 1

    def test_after_access(self):
        print(self.late)  # [access-member-before-definition]
        if hasattr(self, "late"):
            print("too late")
        self.late = 1

    def test_in_other_method(self):
        return hasattr(self, "elsewhere")

    def access_in_other_method(self):
        print(self.elsewhere)  # [access-member-before-definition]
        self.elsewhere = 1
