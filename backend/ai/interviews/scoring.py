"""Score technical answers with plain arithmetic. The model is not involved."""
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal


@dataclass(frozen=True)
class Tally:
    covered: int
    expected: int

    @property
    def score(self) -> Decimal | None:
        """Points covered out of 100, or None when there was nothing to score."""
        if not self.expected:
            return None
        return (Decimal(100) * self.covered / self.expected).quantize(Decimal("0.01"), ROUND_HALF_UP)

    @property
    def is_strong(self) -> bool:
        return self.expected > 0 and 3 * self.covered >= 2 * self.expected


def total(tallies: list[Tally]) -> Tally:
    """Every expected point counts the same, whichever question it belongs to."""
    return Tally(sum(item.covered for item in tallies), sum(item.expected for item in tallies))
