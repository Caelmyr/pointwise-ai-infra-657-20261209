from dataclasses import dataclass

from .contracts import (MAX_COUNT, MAX_ORIGIN, MAX_TERM, InvalidPacket, WorkerPart,
                        fields, number)

MAX_OBSERVED = (1 << 31) - 1


@dataclass(frozen=True, slots=True)
class Observation:
    stimulus: int
    measured: int

    @classmethod
    def decode(cls, raw):
        data = fields(raw, ('x', 'y'))
        stimulus = number(data['x'], -1, 1, 'sample x')
        measured = number(data['y'], -MAX_OBSERVED, MAX_OBSERVED, 'sample y')
        return cls(stimulus, measured)

    def squared_input(self):
        return self.stimulus * self.stimulus

    def residual(self, origin):
        return self.stimulus * origin - self.measured


class WorkerAccumulator:
    def __init__(self, origin):
        self.origin = number(origin, -MAX_ORIGIN, MAX_ORIGIN, 'origin')
        self.count = 0
        self.gradient = 0
        self.curvature = 0
        self.squared_errors = 0

    def record(self, observation):
        if self.count == MAX_COUNT:
            raise InvalidPacket('worker sample count exceeds its part limit')
        residual = observation.residual(self.origin)
        self.gradient += observation.stimulus * residual
        self.curvature += observation.squared_input()
        self.squared_errors += residual * residual
        self.count += 1

    def part(self):
        if not self.count:
            raise InvalidPacket('a part needs at least one sample')
        if abs(self.gradient) > MAX_TERM:
            raise InvalidPacket('gradient outside the supported report range')
        return WorkerPart(self.origin, self.gradient, self.curvature, self.count)


def collect_samples(origin, rows):
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_COUNT:
        raise InvalidPacket(f'expected one through {MAX_COUNT} observation rows')
    worker = WorkerAccumulator(origin)
    for row in rows:
        worker.record(Observation.decode(row))
    return {'part': worker.part().export(), 'squared_errors': worker.squared_errors}
