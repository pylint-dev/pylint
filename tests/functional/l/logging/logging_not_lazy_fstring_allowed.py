"""The message suggests f-strings when 'logging-fstring-interpolation' is disabled."""
# pylint: disable=logging-fstring-interpolation, consider-using-f-string

import logging

NAME = "world"

logging.warning("Hello %s" % NAME)  # [logging-not-lazy]
logging.warning("Hello {}".format(NAME))  # [logging-format-interpolation]
logging.warning(f"Hello {NAME}")
