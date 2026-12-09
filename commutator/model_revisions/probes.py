from dataclasses import dataclass

from .contracts import MAX_REVISIONS, MAX_STIMULUS, ModelError, bounded_integer

MAX_PROBES = 128
MAX_HISTORY_PAGE = 128
MAX_OBSERVED = (1 << 127) - 1


@dataclass(frozen=True, slots=True)
class Probe:
    stimulus: int
    revision: int | None
    observed: int | None

    @classmethod
    def decode(cls, raw):
        if not isinstance(raw, dict) or 'x' not in raw or raw.keys() - {'x', 'revision', 'observed'}:
            raise ModelError('invalid_request', 'a probe needs x and may specify revision and observed')
        stimulus = bounded_integer(raw['x'], -MAX_STIMULUS, MAX_STIMULUS, 'x')
        revision = observed = None
        if 'revision' in raw:
            revision = bounded_integer(raw['revision'], 0, MAX_REVISIONS - 1, 'revision')
        if 'observed' in raw:
            observed = bounded_integer(raw['observed'], -MAX_OBSERVED, MAX_OBSERVED, 'observed')
        return cls(stimulus, revision, observed)

    def read(self, model):
        outcome = model.probe(self.stimulus, self.revision)
        outcome['x'] = self.stimulus
        if self.observed is not None:
            outcome['observed'] = self.observed
            outcome['residual'] = self.observed - outcome['prediction']
        return outcome


def compare(model, raw):
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_PROBES:
        raise ModelError('invalid_request', f'expected one through {MAX_PROBES} probes')
    planned = [Probe.decode(entry) for entry in raw]
    readings = [probe.read(model) for probe in planned]
    errors = [reading['residual'] for reading in readings if 'residual' in reading]
    return {'revision': model.current.revision, 'readings': readings, 'observations': len(errors),
            'absolute_error': sum(map(abs, errors)), 'signed_error': sum(errors)}


def history_page(model, after, limit):
    bounded_integer(after, -1, MAX_REVISIONS - 1, 'after')
    bounded_integer(limit, 1, MAX_HISTORY_PAGE, 'limit')
    last = model.current.revision
    if after > last:
        raise ModelError('unknown_revision', 'history cursor is beyond the current revision')
    stop = min(last + 1, after + limit + 1)
    entries = [model.at(index).wire() for index in range(after + 1, stop)]
    return {'entries': entries, 'next_after': stop - 1 if stop <= last else None, 'revision': last}


@dataclass(frozen=True, slots=True)
class PairedReading:
    stimulus: int
    before: int
    after: int
    observed: int | None

    @property
    def movement(self):
        return self.after - self.before

    def absolute_gain(self):
        if self.observed is None:
            return 0
        return abs(self.observed - self.before) - abs(self.observed - self.after)

    def wire(self):
        result = {'x': self.stimulus, 'before': self.before, 'after': self.after, 'movement': self.movement}
        if self.observed is not None:
            result['observed'] = self.observed
            result['absolute_error_improvement'] = self.absolute_gain()
        return result


def compare_revisions(model, source_revision, target_revision, raw):
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_PROBES:
        raise ModelError('invalid_request', f'expected one through {MAX_PROBES} probes')
    source_number = bounded_integer(source_revision, 0, MAX_REVISIONS - 1, 'source')
    target_number = bounded_integer(target_revision, 0, MAX_REVISIONS - 1, 'target')
    source = model.at(source_number)
    target = model.at(target_number)
    readings = []
    for entry in raw:
        probe = Probe.decode(entry)
        if probe.revision is not None:
            raise ModelError('invalid_request', 'paired probe revision comes from the comparison endpoints')
        readings.append(PairedReading(probe.stimulus, source.predict(probe.stimulus),
                                     target.predict(probe.stimulus), probe.observed))
    return {'source': source.revision, 'target': target.revision,
            'readings': [reading.wire() for reading in readings],
            'net_movement': sum(reading.movement for reading in readings),
            'absolute_movement': sum(abs(reading.movement) for reading in readings),
            'absolute_error_improvement': sum(reading.absolute_gain() for reading in readings)}
