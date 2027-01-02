``disable-next`` now suppresses messages on every line of the statement that
follows the pragma, instead of only on its first line. A function signature or
any other statement that a formatter split over several lines can therefore be
disabled with a single pragma.

Closes #7601
