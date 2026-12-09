from commutator.model_revisions.contracts import ModelError

from .contracts import BatchError
from .policy import choose, finish

MAX_TICKETS = 2048


class BatchDecisions:
    def __init__(self, model):
        self.model = model
        self._seen = set()
        self._pending = {}
        self._adopted = {}
        self._batches = 0

    def pending(self):
        return {'revision': self.model.current.revision, 'pending': sorted(self._pending)}

    def apply(self, pair):
        prior = self.model.current
        keys = pair.keys()
        if keys[0] == keys[1]:
            raise BatchError('duplicate_ticket', 'the two ticket identifiers must be distinct')
        if any(key in self._seen for key in keys):
            raise BatchError('duplicate_ticket', 'a ticket can only enter one round')
        if len(self._seen) + len(keys) > MAX_TICKETS:
            raise BatchError('ticket_limit', 'close the session before accepting more tickets')
        choice = choose(pair, prior)
        state = self.model.publish(choice.weight, choice.adopted)
        self._seen.update(keys)
        self._adopted.update(dict.fromkeys(choice.adopted, state.revision))
        self._pending.update({entry.ticket.key: entry for entry in choice.deferred})
        self._batches += 1
        return state.wire() | {'pending': sorted(self._pending)}

    def confirm(self, confirmation):
        original = self.model.replay(confirmation)
        if original is not None:
            return original.wire()
        try:
            entry = self._pending[confirmation.ticket]
        except KeyError as error:
            raise BatchError('not_pending', 'ticket is not awaiting confirmation') from error
        current = self.model.current
        if confirmation.revision != current.revision:
            raise ModelError('stale_revision', 'confirmation revision must match current revision')
        state = self.model.confirm(confirmation, finish(entry, current))
        del self._pending[confirmation.ticket]
        self._adopted[confirmation.ticket] = state.revision
        return state.wire()

    def ticket(self, name):
        if name in self._pending:
            return {'state': 'pending'} | self._pending[name].wire()
        if name in self._adopted:
            return {'state': 'adopted', 'ticket': name, 'revision': self._adopted[name]}
        raise BatchError('unknown_ticket', 'ticket has never entered a round')

    def inspect(self):
        return {'batches': self._batches, 'seen_tickets': len(self._seen),
                'pending_tickets': len(self._pending), 'adopted_tickets': len(self._adopted)}
