# A type is kept when its name is only a part of the name of another type.
from datetime import date, datetime


class Event:
    def __init__(self, day: bool) -> None:
        if day:
            self.when = date(2000, 1, 1)
        else:
            self.when = datetime(2000, 1, 1)
        self.limit: int | None = 1

    def unlimited(self) -> None:
        self.limit = 2
