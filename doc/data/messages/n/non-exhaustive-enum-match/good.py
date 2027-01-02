from enum import Enum


class Status(Enum):
    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"


def notify(status: Status):
    match status:
        case Status.PENDING:
            print("Waiting to send")
        case Status.SENT:
            print("Message sent")
        case Status.FAILED:
            print("Delivery failed")
