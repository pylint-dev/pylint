"""Do not emit no-member for __annotations__ on classes when py-version >= 3.10."""
# pylint: disable=missing-docstring,too-few-public-methods


class Empty:
    pass


_ = Empty.__annotations__
_ = Empty().__annotations__
