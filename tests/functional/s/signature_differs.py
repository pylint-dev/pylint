# pylint: disable=too-few-public-methods, missing-docstring

class Abcd:

    def __init__(self):
        self.aarg = False

    def abcd(self, aaa=1, bbbb=None):
        return aaa, bbbb

    def args(self):
        self.aarg = True


class Cdef(Abcd):

    def __init__(self, aaa):
        Abcd.__init__(self)
        self.aaa = aaa

    def abcd(self, aaa, bbbb=None): # [signature-differs]
        return aaa, bbbb


class Ghij(Abcd):
    def __init__(self, aaa):
        Abcd.__init__(self)
        self.aaa = aaa

    def abcd(self, *args, **kwargs):
        """Test that a method with variadics does not trigger the warning"""
        return super().abcd(*args, **kwargs)


class ParentKwonly:
    def statement(self, *, future=None):
        pass


class ChildKwonly(ParentKwonly):
    def statement(self, *, future):  # [signature-differs]
        pass


class ChildKwonlyWithNewDefault(ParentKwonly):
    def statement(self, *, future, context=None):  # [signature-differs]
        pass


class ParentKwonlyWithRequired:
    def statement(self, *, future=None, context):
        pass


class ChildKwonlyWithSwappedDefault(ParentKwonlyWithRequired):
    def statement(self, *, future, context=None):  # [signature-differs]
        pass


class ChildKwonlyWithKwargs(ParentKwonly):
    def statement(self, *, future=None, **kwargs):
        pass


class ParentPositionalAndKwonlyDefaults:
    def statement(self, context=None, *, future=None):
        pass


class ChildRequiredKwonlyWithKwargs(ParentPositionalAndKwonlyDefaults):
    def statement(self, context=None, *, future, **kwargs):  # [signature-differs]
        pass


class ChildKwonlyForwardedByVariadics(ParentKwonly):
    def statement(self, *args, **kwargs):
        pass


class ChildKwonlyMadeOptionalPositional(ParentKwonly):
    def statement(self, future=None, **kwargs):
        pass
