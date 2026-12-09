from dataclasses import dataclass

from commutator.gradient_packets.contracts import identifier

from .contracts import BatchError

MAX_LOOKUP = 128


@dataclass(frozen=True, slots=True)
class TicketLookup:
    keys: tuple[str, ...]
    unresolved: bool

    @classmethod
    def decode(cls, raw, unresolved):
        if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_LOOKUP:
            raise BatchError('invalid_request', f'expected one through {MAX_LOOKUP} ticket IDs')
        if type(unresolved) is not bool:
            raise BatchError('invalid_request', 'unresolved_only must be a boolean')
        keys = tuple(identifier(key) for key in raw)
        if len(keys) != len(set(keys)):
            raise BatchError('invalid_request', 'ticket IDs in a lookup must be distinct')
        return cls(keys, unresolved)

    def read(self, decisions):
        entries = []
        for ticket in self.keys:
            try:
                entry = decisions.ticket(ticket)
            except BatchError as error:
                if error.code != 'unknown_ticket':
                    raise
                entry = {'state': 'unknown', 'ticket': ticket}
            if not self.unresolved or entry['state'] != 'adopted':
                entries.append(entry)
        current = decisions.model.current.revision
        return {'revision': current, 'tickets': entries}
