from dataclasses import dataclass

MAX_REVISIONS = 1024
MAX_INITIAL_WEIGHT = (1 << 31) - 1
MAX_STIMULUS = (1 << 31) - 1


class ModelError(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def bounded_integer(value, lower, upper, field):
    if type(value) is not int or not lower <= value <= upper:
        raise ModelError('invalid_request', f'{field} must be an integer from {lower} through {upper}')
    return value


@dataclass(frozen=True, slots=True)
class Publication:
    revision: int
    weight: int
    adopted: tuple[str, ...]

    def wire(self):
        return {'revision': self.revision, 'weight': self.weight, 'adopted': list(self.adopted)}

    def predict(self, stimulus):
        return self.weight * stimulus


@dataclass(frozen=True, slots=True)
class Confirmation:
    ticket: str
    revision: int
    stimulus: int
    expected: int

    def same_observation(self, other):
        return (self.ticket, self.revision, self.stimulus, self.expected) == (
            other.ticket, other.revision, other.stimulus, other.expected)
