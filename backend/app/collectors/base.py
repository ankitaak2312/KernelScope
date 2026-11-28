from abc import ABC, abstractmethod

from app.models.sample import Sample


class Collector(ABC):
    source: str = "base"

    @abstractmethod
    def collect(self, pid: int) -> list[Sample]:
        # every collector returns a list of samples for a pid
        raise NotImplementedError