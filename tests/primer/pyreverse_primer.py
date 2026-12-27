# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

from __future__ import annotations

from pathlib import Path

from pylint.testutils._primer.pyreverse_primer import PyreversePrimer
from pylint.testutils._primer.shared_clones import use_shared_clones

CHECKOUT = Path(__file__).resolve().parent.parent.parent
PRIMER_DIRECTORY = Path(__file__).parent.parent / ".pyreverse_primer_tests/"
PACKAGES_TO_PRIME_PATH = Path(__file__).parent / "packages_to_prime.json"


if __name__ == "__main__":
    primer = PyreversePrimer(
        PRIMER_DIRECTORY,
        PACKAGES_TO_PRIME_PATH,
    )
    # The paths given to 'compare' are relative to the current directory
    if primer.config.command != "compare":
        use_shared_clones(CHECKOUT)
    primer.run()
