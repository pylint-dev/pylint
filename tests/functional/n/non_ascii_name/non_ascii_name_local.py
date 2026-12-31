"""Using non ascii variables in local"""


def okay():
    """docstring"""
    łol = "foo"  # [non-ascii-name]
    # Usage should not raise a second error
    baring = łol
    print(baring)


def nested_blocks(items):
    """Names that are not assigned directly in the body of the function"""
    if items:
        łol_if = 1  # [non-ascii-name]
        print(łol_if)
    for item in items:
        łol_for = item  # [non-ascii-name]
        print(łol_for)
    while items:
        łol_while = items.pop()  # [non-ascii-name]
        print(łol_while)
    with open(items, encoding="utf-8") as file:
        łol_with = file.read()  # [non-ascii-name]
        print(łol_with)
    try:
        łol_try = items[0]  # [non-ascii-name]
        print(łol_try)
    except IndexError as łol_error:  # [non-ascii-name]
        print(łol_error)
    match items:
        case [łol_case]:  # [non-ascii-name]
            print(łol_case)


def other_targets(items):
    """Names that are only a part of an assignment or an expression"""
    first, łol_tuple = items  # [non-ascii-name]
    print(first, łol_tuple)
    print(łol_walrus := first)  # [non-ascii-name]
    print(łol_walrus)
    return [łol_inline + 1 for łol_inline in items]  # [non-ascii-name]


def parameter(łol_parameter):  # [non-ascii-name]
    """A parameter is reported once, as an argument"""
    return łol_parameter
