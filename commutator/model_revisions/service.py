from .contracts import (MAX_INITIAL_WEIGHT, MAX_REVISIONS, MAX_STIMULUS, Confirmation,
                        ModelError, Publication, bounded_integer)


class Revisions:
    def __init__(self, initial_weight, capacity=MAX_REVISIONS):
        bounded_integer(initial_weight, -MAX_INITIAL_WEIGHT, MAX_INITIAL_WEIGHT, 'weight')
        bounded_integer(capacity, 2, MAX_REVISIONS, 'capacity')
        self.capacity = capacity
        self._history = [Publication(0, initial_weight, ())]
        self._confirmations = {}

    @property
    def current(self):
        return self._history[-1]

    @property
    def available(self):
        return self.capacity - len(self._history)

    def at(self, number=None):
        if number is None:
            return self.current
        if type(number) is not int or not 0 <= number <= self.current.revision:
            raise ModelError('unknown_revision', 'requested revision has not been published')
        return self._history[number]

    def publish(self, weight, adopted):
        if self.available == 0:
            raise ModelError('history_full', 'close the session before publishing more revisions')
        new = Publication(self.current.revision + 1, weight, tuple(adopted))
        self._history.append(new)
        return new

    def probe(self, stimulus, number=None):
        bounded_integer(stimulus, -MAX_STIMULUS, MAX_STIMULUS, 'x')
        state = self.at(number)
        return {'revision': state.revision, 'prediction': state.predict(stimulus)}

    def replay(self, confirmation):
        entry = self._confirmations.get(confirmation.ticket)
        if entry is None:
            return None
        previous, published = entry
        if not previous.same_observation(confirmation):
            raise ModelError('already_adopted', 'ticket has already been confirmed')
        return published

    def confirm(self, confirmation, target_weight):
        if not isinstance(confirmation, Confirmation):
            raise TypeError('expected Confirmation')
        if confirmation.revision != self.current.revision:
            raise ModelError('stale_revision', 'confirmation revision must match current revision')
        if target_weight * confirmation.stimulus != confirmation.expected:
            raise ModelError('prediction_mismatch', 'confirmation differs from the expected prediction')
        published = self.publish(target_weight, (confirmation.ticket,))
        self._confirmations[confirmation.ticket] = confirmation, published
        return published

    def inspect(self):
        return {'revision': self.current.revision, 'stored': len(self._history),
                'capacity': self.capacity, 'confirmed': len(self._confirmations)}
