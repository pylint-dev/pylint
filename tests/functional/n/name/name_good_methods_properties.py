"""Name exceptions apply only to the configured kind of member."""


class Account:
    @property
    def id(self):
        return self._identifier

    @id.setter
    def id(self, value):
        self._identifier = value

    @id.deleter
    def id(self):
        del self._identifier

    @property
    def pk(self):
        return self.id

    def go(self, BadArg):  # [invalid-name]
        return BadArg

    async def do(self):
        return self.id


class Other:
    def __init__(self):
        self.id = 1  # [invalid-name]

    def pk(self):  # [invalid-name]
        return self.id

    @property
    def go(self):  # [invalid-name]
        return self.id


def go():  # [invalid-name]
    id = 1  # [invalid-name]
    return id


def do():  # [disallowed-name]
    pass


class ReplacedGetters:
    @property
    def id(self):
        return 1

    @id.getter
    def id(self):
        return 2

    @property
    def go(self):  # [invalid-name]
        return 3

    @go.getter
    def go(self):  # [invalid-name]
        return 4


class Decorator:
    def getter(self, func):
        return func


decorator = Decorator()


class OrdinaryMethods:
    @decorator.getter
    def go(self):
        return 1

    @decorator.getter
    def id(self):  # [invalid-name]
        return 2
