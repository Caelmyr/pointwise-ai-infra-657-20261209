from dataclasses import dataclass

from commutator.gradient_packets.contracts import Ticket


class BatchError(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True, slots=True)
class Pair:
    left: Ticket
    right: Ticket

    def keys(self):
        return self.left.key, self.right.key


@dataclass(frozen=True, slots=True)
class Pending:
    ticket: Ticket
    proposed_weight: int
    arrived_at: int

    def wire(self):
        return {'ticket': self.ticket.key, 'arrived_at': self.arrived_at,
                'samples': self.ticket.sample_count}


@dataclass(frozen=True, slots=True)
class Choice:
    weight: int
    adopted: tuple[str, ...]
    deferred: tuple[Pending, ...] = ()
