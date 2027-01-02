TYPE_ALIAS = int


def update_alias(val: TYPE_ALIAS) -> int:  # [used-global-in-annotation]
    global TYPE_ALIAS
    TYPE_ALIAS = str
    return int(val)
