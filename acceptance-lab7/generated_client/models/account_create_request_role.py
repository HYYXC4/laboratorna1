from enum import StrEnum

class AccountCreateRequestRole(StrEnum):
    ADMIN = "admin"
    EMPLOYEE = "employee"
    USER = "user"

    def __str__(self) -> str:
        return str(self.value)
