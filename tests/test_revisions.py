import unittest

from commutator.model_revisions.contracts import Confirmation, ModelError, Publication
from commutator.model_revisions.service import Revisions


class TestRevision(unittest.TestCase):
    def test_initial_and_historical_values_stay_immutable(self):
        book = Revisions(-4)
        first = book.publish(9, ('north',))
        second = book.publish(3, ('west', 'south'))
        self.assertEqual(first, Publication(1, 9, ('north',)))
        self.assertEqual(second, Publication(2, 3, ('west', 'south')))
        self.assertIs(book.at(1), first)
        self.assertEqual(book.probe(-3, 0), {'revision': 0, 'prediction': 12})
        self.assertEqual(book.probe(-3, 1), {'revision': 1, 'prediction': -27})
        self.assertEqual(book.probe(-3), {'revision': 2, 'prediction': -9})
        self.assertEqual(book.probe(0, 2), {'revision': 2, 'prediction': 0})

    def test_capacity_rejects_without_replacing_old_versions(self):
        book = Revisions(0, capacity=2)
        stable = book.publish(6, ('a', 'b'))
        self.assertEqual(book.available, 0)
        with self.assertRaisesRegex(ModelError, 'close the session'):
            book.publish(99, ('c',))
        self.assertEqual(book.probe(3), {'revision': 1, 'prediction': 18})
        self.assertIs(book.current, stable)
        self.assertEqual(book.inspect(), {'revision': 1, 'stored': 2, 'capacity': 2, 'confirmed': 0})

    def test_a_confirmed_receipt_survives_later_writes(self):
        # TRAP-57
        book = Revisions(2)
        proof = Confirmation('latch', 0, 3, 9)
        resolved = book.confirm(proof, 3)
        book.publish(-4, ('again',))
        self.assertIs(book.replay(proof), resolved)
        self.assertEqual(book.inspect()['confirmed'], 1)
        self.assertEqual(book.inspect()['stored'], 3)
        self.assertEqual(resolved.wire(), {'revision': 1, 'weight': 3, 'adopted': ['latch']})
        self.assertEqual(book.probe(3), {'revision': 2, 'prediction': -12})
        different = Confirmation('latch', 0, 6, 18)
        with self.assertRaises(ModelError) as captured:
            book.replay(different)
        self.assertEqual(captured.exception.code, 'already_adopted')

    def test_stale_and_wrong_predictions_do_not_preserve_any_receipt(self):
        # TRAP-26
        book = Revisions(3)
        head = book.publish(5, ('ready',))
        for proof, code in [(Confirmation('b', 0, 2, 8), 'stale_revision'),
                            (Confirmation('b', 1, 2, 9), 'prediction_mismatch')]:
            with self.subTest(code=code), self.assertRaises(ModelError) as captured:
                book.confirm(proof, 4)
            self.assertEqual(captured.exception.code, code)
            self.assertIsNone(book.replay(proof))
            self.assertIs(book.current, head)
        self.assertEqual(book.confirm(Confirmation('b', 1, 2, 8), 4).revision, 2)

    def test_unknown_or_boolean_revision_is_rejected(self):
        book = Revisions(2)
        for revision in (-1, 1, False, 0.0):
            with self.subTest(revision=revision), self.assertRaisesRegex(ModelError, 'has not been published'):
                book.at(revision)
