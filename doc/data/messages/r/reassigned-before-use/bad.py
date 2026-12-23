class Interval:
    def _not_ordered(self, other):
        raise TypeError("Intervals are not ordered")

    __gt__ = _not_ordered
    __le__ = _not_ordered
    __gt__ = _not_ordered  # [reassigned-before-use]
    __ge__ = _not_ordered
