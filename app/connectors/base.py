from abc import ABC, abstractmethod
from app.models import EnterpriseRecord

class Connector(ABC):
    name: str

    @abstractmethod
    async def health(self) -> dict:
        raise NotImplementedError

    @abstractmethod
    async def fetch_records(self, cursor: str | None = None) -> tuple[list[EnterpriseRecord], str | None]:
        """Fetch one page and return (records, next_cursor). Implementations must be restartable."""
        raise NotImplementedError
