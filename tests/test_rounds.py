import unittest

from commutator.batch_decisions.contracts import BatchError, Pair
from commutator.batch_decisions.service import BatchDecisions
from commutator.batch_decisions.support import TicketLookup
from commutator.gradient_packets.contracts import Ticket, WorkerPart
from commutator.model_revisions.contracts import Confirmation, ModelError
from commutator.model_revisions.service import Revisions


def ticket(key, gradient, count=2):
    return Ticket(key, (WorkerPart(0, gradient, 0 if gradient == 0 else 1, count),))


class TestRound(unittest.TestCase):
    def setUp(self):
        self.model = Revisions(0)
        self.decisions = BatchDecisions(self.model)

    def test_simple_round_publishes_two_tickets_and_keeps_the_initial_revision(self):
        # One quiet worker and one update at the initial model.
        pair = Pair(ticket('north', -8), ticket('quiet', 0))
        result = self.decisions.apply(pair)
        self.assertEqual(result, {'revision': 1, 'weight': 4, 'adopted': ['north', 'quiet'], 'pending': []})
        self.assertEqual(self.decisions.ticket('north'), {'ticket': 'north', 'state': 'adopted', 'revision': 1})
        self.assertEqual(self.model.probe(3, 1), {'prediction': 12, 'revision': 1})
        self.assertEqual(self.model.probe(3, 0), {'prediction': 0, 'revision': 0})
        self.assertEqual(self.decisions.inspect(), {'batches': 1, 'seen_tickets': 2, 'pending_tickets': 0, 'adopted_tickets': 2})

    def test_duplicate_ids_leave_the_current_state_exactly_unchanged(self):
        self.decisions.apply(Pair(ticket('a', -2), ticket('b', 0)))
        initial = self.model.current
        counts = self.decisions.inspect()
        with self.assertRaises(BatchError) as captured:
            self.decisions.apply(Pair(ticket('new', -2), ticket('b', 0)))
        self.assertEqual(captured.exception.code, 'duplicate_ticket')
        self.assertEqual(self.decisions.inspect(), counts)
        self.assertIs(self.model.current, initial)
        self.assertEqual(self.decisions.apply(Pair(ticket('new', 0), ticket('more', 0)))['revision'], 2)

    def test_ticket_lookup_reports_unknown_in_requested_order(self):
        self.decisions.apply(Pair(ticket('w', -2), ticket('e', 0)))
        all_states = TicketLookup.decode(['e', 'never', 'w'], False).read(self.decisions)
        self.assertEqual(all_states, {'revision': 1, 'tickets': [
            {'state': 'adopted', 'ticket': 'e', 'revision': 1},
            {'state': 'unknown', 'ticket': 'never'},
            {'state': 'adopted', 'ticket': 'w', 'revision': 1}]})
        unresolved = TicketLookup.decode(['w', 'never', 'e'], True).read(self.decisions)
        self.assertEqual(unresolved['tickets'], [{'state': 'unknown', 'ticket': 'never'}])
        with self.assertRaises(BatchError):
            TicketLookup.decode(['w', 'w'], False)

    def test_full_history_does_not_consume_a_new_pair(self):
        model = Revisions(0, 2)
        decisions = BatchDecisions(model)
        decisions.apply(Pair(ticket('a', 0), ticket('b', 0)))
        state = model.current
        with self.assertRaises(ModelError) as captured:
            decisions.apply(Pair(ticket('c', -6), ticket('d', 0)))
        self.assertEqual(captured.exception.code, 'history_full')
        self.assertIs(model.current, state)
        self.assertEqual(decisions.inspect()['seen_tickets'], 2)
        self.assertEqual(decisions.pending()['pending'], [])
        with self.assertRaises(BatchError):
            decisions.ticket('c')

    def test_quiet_rounds_are_independently_recorded(self):
        for index in range(32):
            result = self.decisions.apply(Pair(ticket(f'first-{index}', 0), ticket(f'second-{index}', 0)))
            self.assertEqual(result['weight'], 0)
            self.assertEqual(result['revision'], index+1)
        self.assertEqual(self.decisions.inspect()['adopted_tickets'], 64)
        for index in range(33):
            self.assertEqual(self.model.probe(5, index), {'revision': index, 'prediction': 0})

    def test_order_independent_round_still_adopts_both_tickets(self):
        left = Ticket('left', (WorkerPart(0, -3, 1, 2),))
        right = Ticket('right', (WorkerPart(0, -2, 1, 2),))
        result = self.decisions.apply(Pair(left, right))
        self.assertEqual(result, {'revision': 1, 'weight': 2, 'adopted': ['left', 'right'], 'pending': []})
        self.assertEqual(self.decisions.inspect()['pending_tickets'], 0)

    def test_non_commuting_round_adopts_one_ticket_and_defers_the_other(self):
        first = Ticket('first', (WorkerPart(0, -3, 2, 2),))
        second = Ticket('second', (WorkerPart(0, 1, 1, 2),))
        result = self.decisions.apply(Pair(first, second))
        self.assertEqual(result, {'revision': 1, 'weight': 2, 'adopted': ['first'], 'pending': ['second']})
        self.assertEqual(self.decisions.ticket('second'),
                         {'state': 'pending', 'ticket': 'second', 'arrived_at': 1, 'samples': 2})
        self.assertEqual(self.decisions.ticket('first'),
                         {'state': 'adopted', 'ticket': 'first', 'revision': 1})
        # An immediate confirmation completes the left-then-right order.
        receipt = self.decisions.confirm(Confirmation('second', 1, 4, 0))
        self.assertEqual(receipt, {'revision': 2, 'weight': 0, 'adopted': ['second']})
        self.assertEqual(self.decisions.pending(), {'revision': 2, 'pending': []})
        # A repeated delivery of the same confirmation returns the original receipt.
        self.assertEqual(self.decisions.confirm(Confirmation('second', 1, 4, 0)), receipt)
        self.assertEqual(self.model.current.revision, 2)
        with self.assertRaises(ModelError) as captured:
            self.decisions.confirm(Confirmation('second', 1, 4, 4))
        self.assertEqual(captured.exception.code, 'already_adopted')

    def test_pending_confirmation_is_checked_against_the_current_model(self):
        first = Ticket('first', (WorkerPart(0, -3, 2, 2),))
        second = Ticket('second', (WorkerPart(0, 1, 1, 2),))
        self.decisions.apply(Pair(first, second))
        boost = Ticket('boost', (WorkerPart(0, -5, 1, 1),))
        quiet = Ticket('quiet', (WorkerPart(0, 0, 0, 1),))
        result = self.decisions.apply(Pair(boost, quiet))
        self.assertEqual(result, {'revision': 2, 'weight': 5,
                                  'adopted': ['boost', 'quiet'], 'pending': ['second']})
        # A stale revision keeps the pending ticket and the current revision.
        with self.assertRaises(ModelError) as captured:
            self.decisions.confirm(Confirmation('second', 1, 2, 4))
        self.assertEqual(captured.exception.code, 'stale_revision')
        # A mismatched prediction keeps the pending ticket and the current revision.
        with self.assertRaises(ModelError) as captured:
            self.decisions.confirm(Confirmation('second', 2, 2, 2))
        self.assertEqual(captured.exception.code, 'prediction_mismatch')
        self.assertEqual(self.model.current.revision, 2)
        self.assertEqual(self.decisions.ticket('second')['state'], 'pending')
        # The deferred ticket is applied to the current coefficient: 5 - round(6/2) = 2.
        receipt = self.decisions.confirm(Confirmation('second', 2, 2, 4))
        self.assertEqual(receipt, {'revision': 3, 'weight': 2, 'adopted': ['second']})
        self.assertEqual(self.decisions.ticket('second'),
                         {'state': 'adopted', 'ticket': 'second', 'revision': 3})
