from enum import StrEnum

class IssuesListStatusType0(StrEnum):
    OPEN = "open"
    RETURNED = "returned"

    def __str__(self) -> str:
        return str(self.value)
