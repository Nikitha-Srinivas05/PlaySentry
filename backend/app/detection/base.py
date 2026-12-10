from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.models import Event


@dataclass
class AlertData:
    description: str
    src_ip: str | None = None
    event_ids: list[int] = field(default_factory=list)


class Rule(ABC):
    name: str
    severity: str  # low, medium, high, critical

    @abstractmethod
    def evaluate(self, event: Event, db: Session) -> AlertData | None:
        """Return AlertData if this event triggers the rule, otherwise None."""