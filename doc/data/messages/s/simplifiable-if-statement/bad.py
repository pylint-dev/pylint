from typing import NamedTuple

FLYING_THINGS = ["bird", "plane", "superman", "this example"]


class Animal(NamedTuple):
    name: str


def is_flying_animal(an_object):
    # +1: [simplifiable-if-statement]
    if isinstance(an_object, Animal) and an_object.name in FLYING_THINGS:
        is_flying = True
    else:
        is_flying = False
    return is_flying
