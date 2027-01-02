"""Check only matches over a single, known enum."""
from enum import Enum as Base, Flag, IntEnum, auto


class Color(Base):
    RED = "red"
    GREEN = "green"
    BLUE = "blue"


class Status(IntEnum):
    OK = 1
    SUCCESS = OK
    ERROR = 2
    FAILURE = 2


class Phase(Base):
    START = auto()
    END = auto()

    def describe(self):
        return self.name


def paint(color: Color):
    match color:  # [non-exhaustive-enum-match]
        case Color.RED:
            pass
        case color.GREEN:
            pass

    match color:  # [non-exhaustive-enum-match]
        case Color.BLUE as selected:
            print(selected)

    match color:
        case Color.RED | Color.GREEN:
            pass
        case Color.BLUE:
            pass


def aliases(status: Status, /, *, phase: Phase):
    match status:  # [non-exhaustive-enum-match]
        case Status.SUCCESS:
            pass
    match status:
        case Status.OK | Status.FAILURE:
            pass
    match phase:  # [non-exhaustive-enum-match]
        case Phase.START:
            pass


def incomplete_evidence(color: Color, flag):
    match color:
        case Color.RED if flag:
            pass
    match color:
        case Color.RED:
            pass
        case _:
            pass
    match color:
        case Color.BLUE | Status.OK:
            pass
    match color:
        case Color.UNKNOWN:
            pass
    match color:
        case "red":
            pass
    match flag:
        case Color.BLUE:
            pass
    color = Color.BLUE
    match color:
        case Color.BLUE:
            pass


class Permission(Flag):
    READ = auto()
    WRITE = auto()


def flags(permission: Permission):
    match permission:
        case Permission.READ:
            pass


class Shade(Base):
    RED = "red"
    PINK = "pink"


def mixed(color: Color, other: Color | Shade):
    match color:
        case Shade.RED:
            pass
    match other:
        case Color.RED:
            pass


def shadowed(color: Color):
    Color = Shade
    match color:
        case Color.RED:
            pass


class Converted(IntEnum):
    FIRST = 1
    ALSO_FIRST = "1"


class Generated(Base):
    FIRST = auto()
    SECOND = 2


class Dynamic(Base):
    FIRST = object()
    SECOND = object()


class Ignored(Base):
    _ignore_ = "TEMP"
    TEMP = 1
    FIRST = 2


class Custom(Base):
    FIRST = 1
    SECOND = 2

    def __eq__(self, other):
        return True


class Computed(Base):
    FIRST = 1
    SECOND = FIRST + 1


def uncertain(a: Converted, b: Generated, c: Dynamic, d: Ignored, e: Custom, f: Computed):
    match a:
        case Converted.FIRST: pass
    match b:
        case Generated.FIRST: pass
    match c:
        case Dynamic.FIRST: pass
    match d:
        case Ignored.FIRST: pass
    match e:
        case Custom.FIRST: pass
    match f:
        case Computed.FIRST: pass
