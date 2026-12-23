class Interval:
    def _not_ordered(self, other):
        raise TypeError("Intervals are not ordered")

    __lt__ = _not_ordered
    __le__ = _not_ordered
    __gt__ = _not_ordered
    __ge__ = _not_ordered
