import unittest

from commutator.gradient_packets.assembly import assemble
from commutator.gradient_packets.contracts import InvalidPacket, MAX_COUNT, MAX_ORIGIN, MAX_PARTS, MAX_TERM, Ticket, WorkerPart
from commutator.gradient_packets.service import describe, parse_pair


class TestPacket(unittest.TestCase):
    def setUp(self):
        self.payload = {'origin': 3, 'gradient': -7, 'curvature': 1, 'count': 2}

    def raw(self, key='r-2', parts=None):
        return {'id': key, 'parts': [self.payload.copy()] if parts is None else parts}

    def test_export_is_exact_with_extreme_integers(self):
        part = WorkerPart(-MAX_ORIGIN, -MAX_TERM, MAX_COUNT, MAX_COUNT)
        payload = {'origin': -MAX_ORIGIN, 'gradient': -MAX_TERM,
                   'curvature': MAX_COUNT, 'count': MAX_COUNT}
        self.assertEqual(WorkerPart.decode(payload), part)
        self.assertEqual(WorkerPart.decode(payload).export(), payload)
        ticket = Ticket.decode(self.raw(parts=[payload] * MAX_PARTS))
        self.assertEqual(ticket.export(), self.raw(parts=[payload] * MAX_PARTS))
        self.assertEqual(ticket.sample_count, MAX_COUNT * MAX_PARTS)

    def test_shapes_and_numeric_limits_are_checked(self):
        for field, value in [('origin', True), ('gradient', 1.0), ('count', 0),
                             ('count', MAX_COUNT + 1), ('curvature', 3), ('gradient', -MAX_TERM - 1)]:
            with self.subTest(field=field, value=value):
                with self.assertRaises(InvalidPacket):
                    WorkerPart.decode(self.payload | {field: value})
        with self.assertRaises(InvalidPacket):
            WorkerPart.decode(self.payload | {'location': 'west'})
        with self.assertRaises(InvalidPacket):
            WorkerPart.decode(self.payload | {'curvature': 0})

    def test_pair_rejects_duplicate_and_malformed_ticket_ids(self):
        west, east = parse_pair([self.raw('r-2'), self.raw('r_3')])
        self.assertEqual((west.key, east.key), ('r-2', 'r_3'))
        invalid = [[self.raw('x'), self.raw('x')], self.raw(), [self.raw('x')],
                   [self.raw('x'), self.raw('@bad')], [self.raw(''), self.raw('ok')]]
        for value in invalid:
            with self.subTest(value=value), self.assertRaises(InvalidPacket):
                parse_pair(value)

    def test_worker_assembly_can_round_trip_through_ticket(self):
        rows = [{'worker': 'low', 'origin': 2, 'samples': [{'x': 1, 'y': 9}, {'x': 0, 'y': 4}]},
                {'worker': 'high', 'origin': -4, 'samples': [{'x': -1, 'y': 5}]}]
        returned = assemble('shot.8', rows)
        self.assertEqual(returned['worker_squared_errors'], {'low': 65, 'high': 1})
        ticket = Ticket.decode(returned['ticket'])
        self.assertEqual(ticket.key, 'shot.8')
        self.assertEqual(returned['samples'], 3)
        self.assertEqual(ticket.parts[0], WorkerPart(2, -7, 1, 2))
        self.assertEqual(ticket.parts[1], WorkerPart(-4, 1, 1, 1))
        self.assertEqual(describe(ticket)['origins'], [-4, 2])

    def test_worker_names_unique_and_inputs_validated(self):
        worker = {'worker': 'beam', 'origin': 0, 'samples': [{'x': 1, 'y': 3}]}
        for raw in [[worker, worker], [], [worker | {'origin': 2.0}],
                    [worker | {'samples': [{'x': 2, 'y': 2}]}]]:
            with self.subTest(raw=raw), self.assertRaises(InvalidPacket):
                assemble('t', raw)
