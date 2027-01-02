from typing import Any


def errors(*codes: int) -> dict[int | str, dict[str, Any]]:
    # опис відмов для OpenAPI
    names = {401: "немає користувача", 403: "немає прав", 404: "не знайдено", 409: "конфлікт стану"}
    return {code: {"description": names[code]} for code in codes}
