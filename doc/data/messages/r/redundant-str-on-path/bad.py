from pathlib import Path

path = Path("data.txt")
with open(str(path), encoding="utf-8") as stream:  # [redundant-str-on-path]
    text = stream.read()
