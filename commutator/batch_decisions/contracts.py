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
    """A ticket deferred by its round and still awaiting confirmation.

    arrived_at is the revision published by the deferring round. proposed_weight
    is the coefficient the ticket would have produced at arrival; confirmation
    always recomputes the target against the then-current model.
    """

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
