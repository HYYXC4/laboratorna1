from enum import StrEnum

class PartsListV1ConditionType0(StrEnum):
    NEW = "new"
    REFURBISHED = "refurbished"
    USED = "used"

    def __str__(self) -> str:
        return str(self.value)
