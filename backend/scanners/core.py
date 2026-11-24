from dataclasses import asdict, dataclass, field
from enum import StrEnum
import time


class Status(StrEnum):
    OK = 'Correcto'
    TIP = 'Recomendación'
    WARN = 'Advertencia'
    ERROR = 'Error'
    UNKNOWN = 'No verificable'
    NA = 'No aplicable'


@dataclass
class Finding:
    id: str
    name: str
    category: str
    status: str
    severity: str
    evidence: str
    explanation: str
    consequences: str
    recommendation: str
    docs: list[str] = field(default_factory=list)
    weight: int = 1

    def json(self) -> dict:
        return asdict(self)


class ScanError(Exception):
    """Expected safe error, without credentials or raw network exception strings."""


class Budget:
    def __init__(self, seconds: float = 35, queries: int = 60):
        self.deadline = time.monotonic() + seconds
        self.queries = queries

    def remaining(self) -> float:
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise ScanError('Tiempo máximo de comprobación agotado.')
        return min(3.0, remaining)

    def query(self) -> float:
        self.queries -= 1
        if self.queries < 0:
            raise ScanError('Presupuesto de consultas agotado.')
        return self.remaining()


def score(findings: list[dict]) -> dict:
    factors = {Status.OK: 1.0, Status.TIP: .8, Status.WARN: .4, Status.ERROR: 0.0}
    assessed = [f for f in findings if f['status'] in factors]
    weight = sum(f['weight'] for f in assessed)
    total = sum(f['weight'] for f in findings if f['status'] != Status.NA)
    return {
        'value': round(100 * sum(f['weight'] * factors[f['status']] for f in assessed) / weight)
        if weight else None,
        'coverage': round(100 * weight / total) if total else 0,
        'assessed': len(assessed), 'total': len(findings), 'version': '1.0',
    }
