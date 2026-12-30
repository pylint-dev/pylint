from pathlib import Path

path = Path("data.txt")
with open(path, encoding="utf-8") as stream:
    text = stream.read()
