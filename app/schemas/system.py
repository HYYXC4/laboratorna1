from pydantic import BaseModel


class Health(BaseModel):
    status: str


class Waited(BaseModel):
    waited: float


class Digest(BaseModel):
    digest: str
