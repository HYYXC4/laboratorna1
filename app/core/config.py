from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # без значення за замовчуванням: без APP_NAME застосунок не стартує
    app_name: str
    hash_iterations: int = 79_000
    wait_seconds: float = 0.2
