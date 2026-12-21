# Quoted (forward reference) annotations must be rendered like unquoted ones,
# not as ``str``.
from typing import Optional


class Engine:
    pass


class Car:
    engine: "Engine"
    wheels: "list[int]"

    def __init__(self, driver: "Optional[str]", spare: "Engine") -> None:
        self.driver = driver
        self.spare = spare
        self.trailer: "Car | None" = None
        self.plate: "int | str" = 0
        self.note: "not a valid expression!" = ""
