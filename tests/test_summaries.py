from fractions import Fraction
from random import Random
import unittest

from commutator.gradient_packets.contracts import InvalidPacket, MAX_COUNT, Ticket, WorkerPart
from commutator.gradient_packets.reduction import Summary, combine_parts, round_ratio
from commutator.gradient_packets.samples import Observation, WorkerAccumulator, collect_samples
from commutator.gradient_packets.service import describe, evaluate


class TestSummary(unittest.TestCase):
    def test_ties_are_even_for_both_signs(self):
        # TRAP-24
        cases = [(-13, 2, -6), (-11, 2, -6), (-3, 2, -2), (-1, 2, 0),
                 (1, 2, 0), (3, 2, 2), (11, 2, 6), (13, 2, 6)]
        for numerator, denominator, expected in cases:
            with self.subTest(numerator=numerator, denominator=denominator):
                self.assertEqual(round_ratio(numerator, denominator), expected)

    def test_round_ratio_matches_fraction_for_large_signed_values(self):
        source = Random(443)
        for _ in range(256):
            numerator = source.randint(-(1 << 95), 1 << 95)
            denominator = source.randint(1, 1 << 24)
            expected = round(Fraction(numerator, denominator))
            self.assertEqual(round_ratio(numerator, denominator), expected)

    def test_microbatch_tail_uses_sample_count(self):
        # TRAP-39
        common = WorkerPart(4, 20, 3, 9)
        tail = WorkerPart(4, -5, 1, 1)
        packet = Ticket('tail', (common, tail))
        self.assertEqual(combine_parts(packet.parts), Summary(10, 15, 4))
        self.assertEqual(evaluate(packet, 4), 2)
        self.assertEqual(evaluate(Ticket('joined', (WorkerPart(4, 15, 4, 10),)), 4), 2)
        self.assertEqual(evaluate(Ticket('reversed', (tail, common)), 4), 2)

    def test_worker_direct_residuals_are_signed(self):
        actual = collect_samples(2, [{'x': -1, 'y': -4}, {'x': 0, 'y': 5}, {'x': 1, 'y': 3}])
        self.assertEqual(actual, {'part': {'origin': 2, 'gradient': -3, 'curvature': 2, 'count': 3},
                                  'squared_errors': 30})

    def test_worker_cannot_create_empty_or_oversized_part(self):
        worker = WorkerAccumulator(0)
        with self.assertRaises(InvalidPacket):
            worker.part()
        still = Observation(0, 1)
        for _ in range(MAX_COUNT):
            worker.record(still)
        self.assertEqual(worker.part(), WorkerPart(0, 0, 0, MAX_COUNT))
        self.assertEqual(worker.squared_errors, MAX_COUNT)
        with self.assertRaises(InvalidPacket):
            worker.record(still)
        self.assertEqual(worker.part().count, MAX_COUNT)

    def test_signed_partition_summaries_are_readable(self):
        source = Ticket('wave', (WorkerPart(-8, -12, 2, 4), WorkerPart(5, 20, 2, 5)))
        self.assertEqual(describe(source), {'ticket': 'wave', 'parts': 2, 'origins': [-8, 5],
                                            'summary': {'count': 9, 'gradient': 8, 'curvature': 4}})
        self.assertEqual(Summary(4, -12, 2).combine(Summary(5, 20, 2)), Summary(9, 8, 4))
