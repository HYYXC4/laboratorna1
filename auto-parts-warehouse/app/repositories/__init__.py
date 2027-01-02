"""Шар доступу до даних: репозиторії не знають про HTTP і не роблять commit.

Коміт/відкат — відповідальність залежності ``get_db`` (межа транзакції),
репозиторії лише виконують запити та ``flush`` у межах поточної транзакції.
"""

from app.repositories.accounts import AccountRepository
from app.repositories.issues import IssueRepository
from app.repositories.parts import PartRepository
from app.repositories.workshops import WorkshopRepository

__all__ = ["AccountRepository", "IssueRepository", "PartRepository", "WorkshopRepository"]
