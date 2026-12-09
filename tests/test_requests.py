import unittest

from commutator.session import Session


class TestRequest(unittest.TestCase):
    def setUp(self):
        self.session = Session()
        self.session.handle({'op': 'open', 'weight': 6})

    def test_invalid_open_keeps_the_existing_session(self):
        error = self.session.handle({'op': 'open', 'weight': True})
        self.assertEqual(error['error'], 'invalid_request')
        self.assertEqual(error['revision'], 0)
        self.assertEqual(self.session.handle({'op': 'probe', 'x': 3}), {'revision': 0, 'prediction': 18})
        self.assertEqual(self.session.handle({'op': 'open', 'weight': -2, 'capacity': 5})['weight'], -2)
        self.assertEqual(self.session.handle({'op': 'inspect'})['capacity'], 5)

    def test_malformed_round_does_not_consume_ticket_ids(self):
        a = {'id': 'a', 'parts': [{'origin': 6, 'gradient': 0, 'curvature': 0, 'count': 2}]}
        b = {'id': 'b', 'parts': [{'origin': 6, 'gradient': 0, 'curvature': 0, 'count': 2}]}
        invalid = {'op': 'round', 'tickets': [a, b | {'parts': []}]}
        self.assertEqual(self.session.handle(invalid)['error'], 'invalid_packet')
        status = self.session.handle({'op': 'inspect'})
        self.assertEqual(status['seen_tickets'], 0)
        self.assertEqual(status['revision'], 0)
        result = self.session.handle({'op': 'round', 'tickets': [a, b]})
        self.assertEqual(result['revision'], 1)
        self.assertEqual(result['adopted'], ['a', 'b'])

    def test_confirmation_input_is_checked_without_consuming_state(self):
        proof = {'op': 'confirm', 'ticket': 'a', 'revision': 0, 'x': 1, 'expected': 9}
        for raw in (proof | {'x': 0}, proof | {'revision': -1}, proof | {'expected': True},
                    proof | {'unexpected': 1}):
            errors = self.session.handle(raw)
            self.assertEqual(errors['error'], 'invalid_request')
            self.assertEqual(errors['revision'], 0)
        self.assertEqual(self.session.handle(proof)['error'], 'not_pending')
        self.assertEqual(self.session.handle({'op': 'inspect'})['confirmed'], 0)

    def test_close_clears_session_but_worker_can_continue_preparing_packets(self):
        closed = self.session.handle({'op': 'close'})
        self.assertEqual(closed['state'], 'closed')
        error = self.session.handle({'op': 'pending'})
        self.assertEqual(error['error'], 'no_session')
        self.assertNotIn('revision', error)
        assembled = self.session.handle({'op': 'summarize', 'origin': 2, 'samples': [{'x': 1, 'y': 8}]})
        self.assertEqual(assembled['part']['gradient'], -6)
        opened = self.session.handle({'op': 'open', 'weight': 0})
        self.assertEqual(opened['revision'], 0)
        self.assertEqual(self.session.handle({'op': 'pending'})['pending'], [])

    def test_unknown_keys_and_operations_have_explicit_codes(self):
        for payload, code in (([], 'invalid_request'), ({'op': 3}, 'invalid_request'),
                              ({'op': 'rewind'}, 'unknown_operation'),
                              ({'op': 'probe', 'x': 0, 'extra': 0}, 'invalid_request'),
                              ({'op': 'history', 'limit': 0}, 'invalid_request'),
                              ({'op': 'ticket', 'ticket': 'missing'}, 'unknown_ticket')):
            with self.subTest(payload=payload):
                result = self.session.handle(payload)
                self.assertEqual(result['error'], code)
                self.assertEqual(result['revision'], 0)

    def test_group_probe_error_does_not_change_the_served_coefficient(self):
        result = self.session.handle({'op': 'compare', 'probes': [
            {'x': 3, 'observed': 19}, {'x': 2, 'revision': 1}]})
        self.assertEqual(result['error'], 'unknown_revision')
        self.assertEqual(result['revision'], 0)
        valid = self.session.handle({'op': 'compare', 'probes': [{'x': 3, 'observed': 19}]})
        self.assertEqual(valid['absolute_error'], 1)
        self.assertEqual(valid['readings'][0]['prediction'], 18)
        self.assertEqual(self.session.handle({'op': 'history'})['entries'][0]['weight'], 6)
        self.assertEqual(self.session.handle({'op': 'inspect'})['stored'], 1)
