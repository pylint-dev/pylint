"""Only a decisive first literal makes the following expressions unreachable."""

TEXT = "sample"
MATCH = "a" or False  # [constant-boolean-assignment]
EMPTY: str = "" and TEXT  # [constant-boolean-assignment]
VALID = "a" in TEXT or False
DEFAULT = "" or TEXT
CHECK = True and TEXT
DIRECT = True
