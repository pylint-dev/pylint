from dataclasses import dataclass, field


@dataclass(frozen=True)
class Point:
    x: int
    y: int
    label: str = field(compare=False, hash=True)  # [dataclass-field-hash-mismatch]
