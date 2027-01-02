from enum import Enum


class Status(Enum):
    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"


def notify(status: Status):
    match status:  # [non-exhaustive-enum-match]
        case Status.PENDING:
            print("Waiting to send")
        case Status.SENT:
            print("Message sent")
