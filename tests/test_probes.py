import unittest

from commutator.model_revisions.contracts import ModelError
from commutator.model_revisions.probes import compare, compare_revisions, history_page
from commutator.model_revisions.service import Revisions


class TestProbe(unittest.TestCase):
    def setUp(self):
        self.model = Revisions(2)
        self.model.publish(-3, ('a',))
        self.model.publish(5, ('b',))

    def test_compare_keeps_input_order_and_reports_signed_errors(self):
        request = [{'x': 3, 'revision': 1, 'observed': -12}, {'x': -2}, {'x': 6, 'revision': 0, 'observed': 21}]
        actual = compare(self.model, request)
        self.assertEqual(actual['readings'], [
            {'x': 3, 'revision': 1, 'prediction': -9, 'observed': -12, 'residual': -3},
            {'x': -2, 'revision': 2, 'prediction': -10},
            {'x': 6, 'revision': 0, 'prediction': 12, 'observed': 21, 'residual': 9}])
        self.assertEqual(actual['observations'], 2)
        self.assertEqual(actual['absolute_error'], 12)
        self.assertEqual(actual['signed_error'], 6)

    def test_comparison_accounts_for_net_and_absolute_movement(self):
        actual = compare_revisions(self.model, 0, 2, [{'x': 3, 'observed': 12}, {'x': -3}, {'x': 0}])
        self.assertEqual(actual['source'], 0)
        self.assertEqual(actual['target'], 2)
        self.assertEqual(actual['net_movement'], 0)
        self.assertEqual(actual['absolute_movement'], 18)
        self.assertEqual(actual['absolute_error_improvement'], 3)
        self.assertEqual(actual['readings'][0], {'x': 3, 'before': 6, 'after': 15, 'movement': 9,
                                                  'observed': 12, 'absolute_error_improvement': 3})

    def test_history_cursor_neither_repeats_nor_skips_revisions(self):
        first = history_page(self.model, -1, 2)
        self.assertEqual(first['next_after'], 1)
        second = history_page(self.model, first['next_after'], 2)
        self.assertEqual(second['next_after'], None)
        self.assertEqual([row['revision'] for row in first['entries']+second['entries']], [0, 1, 2])
        self.assertEqual(history_page(self.model, 2, 2)['entries'], [])

    def test_comparison_rejects_revision_and_field_conflicts(self):
        for item in [{'x': 1, 'revision': 0}, {'x': True}, {'x': 1, 'observed': 2.0}, {'revision': 1}]:
            with self.subTest(item=item), self.assertRaises(ModelError):
                compare_revisions(self.model, 0, 1, [item])
        with self.assertRaises(ModelError):
            compare(self.model, [{'x': 1}] * 129)
        with self.assertRaises(ModelError):
            history_page(self.model, 3, 2)

    def test_readback_with_large_integer_predictions_never_uses_float(self):
        big = (1 << 63) + 23
        self.model.publish(big, ('wide',))
        readings = compare(self.model, [{'x': 2147483647, 'observed': 0},
                                        {'x': -2147483647, 'observed': 0}])
        expected = big * 2147483647
        self.assertEqual(readings['readings'][0]['prediction'], expected)
        self.assertEqual(readings['readings'][1]['prediction'], -expected)
        self.assertEqual(readings['absolute_error'], 2 * expected)
        self.assertEqual(readings['signed_error'], 0)
        with self.assertRaises(ModelError):
            compare_revisions(self.model, None, 1, [{'x': 1}])

    def test_history_pages_preserve_all_ticket_names(self):
        start = history_page(self.model, -1, 1)
        self.assertEqual(start['entries'][0]['adopted'], [])
        self.assertEqual(start['next_after'], 0)
        cursor = history_page(self.model, 0, 1)
        self.assertEqual(cursor['entries'][0]['adopted'], ['a'])
        self.assertEqual(cursor['next_after'], 1)
        tail = history_page(self.model, 1, 1)
        self.assertEqual(tail['entries'][0]['adopted'], ['b'])
        self.assertIsNone(tail['next_after'])
