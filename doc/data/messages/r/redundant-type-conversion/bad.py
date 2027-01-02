import math

value = int(math.ceil(5.5))  # [redundant-type-conversion]
score = float(1.0)  # [redundant-type-conversion]
label = str(f"score={score}")  # [redundant-type-conversion]
