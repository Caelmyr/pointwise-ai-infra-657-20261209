from dataclasses import dataclass
import re

MAX_ORIGIN = (1 << 31) - 1
MAX_COUNT = 65535
MAX_PARTS = 64
MAX_TERM = (1 << 63) - 1
_IDENTIFIER = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,47}')


class InvalidPacket(ValueError):
    pass


def number(value, lower, upper, label):
    if type(value) is not int or not lower <= value <= upper:
        raise InvalidPacket(f'{label} must be an integer from {lower} through {upper}')
    return value


def fields(value, required):
    if not isinstance(value, dict) or value.keys() != set(required):
        raise InvalidPacket(f'expected fields {", ".join(required)}')
    return value


def identifier(value):
    if not isinstance(value, str) or not _IDENTIFIER.fullmatch(value):
        raise InvalidPacket('invalid ticket identifier')
    return value


@dataclass(frozen=True, slots=True)
class WorkerPart:
    origin: int
    gradient: int
    curvature: int
    count: int

    @classmethod
    def decode(cls, raw):
        data = fields(raw, ('origin', 'gradient', 'curvature', 'count'))
        origin = number(data['origin'], -MAX_ORIGIN, MAX_ORIGIN, 'origin')
        gradient = number(data['gradient'], -MAX_TERM, MAX_TERM, 'gradient')
        count = number(data['count'], 1, MAX_COUNT, 'count')
        curvature = number(data['curvature'], 0, count, 'curvature')
        if not curvature and gradient:
            raise InvalidPacket('zero curvature requires a zero gradient')
        return cls(origin, gradient, curvature, count)

    def export(self):
        return {'origin': self.origin, 'gradient': self.gradient,
                'curvature': self.curvature, 'count': self.count}


@dataclass(frozen=True, slots=True)
class Ticket:
    key: str
    parts: tuple[WorkerPart, ...]

    @classmethod
    def decode(cls, raw):
        data = fields(raw, ('id', 'parts'))
        key = identifier(data['id'])
        parts = data['parts']
        if not isinstance(parts, list) or not 1 <= len(parts) <= MAX_PARTS:
            raise InvalidPacket(f'expected one through {MAX_PARTS} worker parts')
        return cls(key, tuple(WorkerPart.decode(part) for part in parts))

    @property
    def sample_count(self):
        return sum(part.count for part in self.parts)

    def export(self):
        return {'id': self.key, 'parts': [part.export() for part in self.parts]}
