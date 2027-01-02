import os
from pathlib import Path

os.path.join("x", "/foo")  # [path-join-with-absolute-path]
Path("x") / "/foo"  # [path-join-with-absolute-path]
