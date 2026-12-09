from dataclasses import dataclass

from .contracts import MAX_PARTS, InvalidPacket, Ticket, fields, identifier
from .samples import collect_samples


@dataclass(frozen=True, slots=True)
class WorkerReport:
    worker: str
    origin: int
    rows: list

    @classmethod
    def decode(cls, raw):
        payload = fields(raw, ('worker', 'origin', 'samples'))
        return cls(identifier(payload['worker']), payload['origin'], payload['samples'])

    def collect(self):
        result = collect_samples(self.origin, self.rows)
        return {'worker': self.worker, 'squared_errors': result['squared_errors'], 'part': result['part']}


def assemble(ticket_id, workers):
    name = identifier(ticket_id)
    if not isinstance(workers, list) or not 1 <= len(workers) <= MAX_PARTS:
        raise InvalidPacket(f'expected one through {MAX_PARTS} workers')
    reports = [WorkerReport.decode(raw) for raw in workers]
    labels = [report.worker for report in reports]
    if len(labels) != len(set(labels)):
        raise InvalidPacket('every contributing worker must have a unique name')
    output = [report.collect() for report in reports]
    packet = Ticket.decode({'id': name, 'parts': [report['part'] for report in output]})
    residuals = {report['worker']: report['squared_errors'] for report in output}
    return {'ticket': packet.export(), 'worker_squared_errors': residuals, 'samples': packet.sample_count}
