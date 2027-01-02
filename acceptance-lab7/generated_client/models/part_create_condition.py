from enum import StrEnum

class PartCreateCondition(StrEnum):
    NEW = "new"
    REFURBISHED = "refurbished"
    USED = "used"

    def __str__(self) -> str:
        return str(self.value)
