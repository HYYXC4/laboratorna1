from enum import StrEnum

class PartUpdateUnitType0(StrEnum):
    КГ = "кг"
    КОМПЛ = "компл"
    Л = "л"
    М = "м"
    ШТ = "шт"

    def __str__(self) -> str:
        return str(self.value)
