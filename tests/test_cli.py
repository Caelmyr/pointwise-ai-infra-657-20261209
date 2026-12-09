import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from commutator.cli import MAX_LINE


class TestCLI(unittest.TestCase):
    def run_bytes(self, payload, *extra):
        process = subprocess.run([sys.executable, '-m', 'commutator', *extra], input=payload,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
        self.assertEqual(process.stderr, b'')
        return [json.loads(row) for row in process.stdout.splitlines()]

    def test_sample_file_complete_cli_receipts(self):
        payload = Path('sample_data/calibrate.jsonl').read_bytes()
        output = self.run_bytes(payload)
        self.assertEqual(len(output), 7)
        self.assertEqual(output[0]['squared_errors'], 4)
        self.assertEqual(output[2]['adopted'], ['west', 'quiet'])
        self.assertEqual(output[3], {'prediction': 2, 'revision': 1})
        self.assertEqual(output[4], {'prediction': 0, 'revision': 0})
        self.assertEqual(output[6]['state'], 'closed')

    def test_failed_frames_keep_session_alive(self):
        commands = (b'{"op":"open","weight":7}\n', b'\xff\n',
                    b'{"op":"probe","x":1,"x":1}\n', b'{"op":"probe","x":NaN}\n',
                    b'x'*(MAX_LINE+80)+b'\n', b'\n', b'{"op":"probe","x":-3}')
        output = self.run_bytes(b''.join(commands))
        self.assertEqual([row['error'] for row in output[1:6]],
                         ['invalid_encoding', 'invalid_json', 'invalid_json', 'line_limit', 'invalid_json'])
        for row in output[1:6]:
            self.assertEqual(row['revision'], 0)
        self.assertEqual(output[6], {'prediction': -21, 'revision': 0})

    def test_following_file_can_read_prior_session(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = Path(tmp) / 'first.jsonl'
            next_file = Path(tmp) / 'next.jsonl'
            first.write_text('{"op":"open","weight":-2}\n')
            next_file.write_text('{"op":"probe","x":4}\n{"op":"close"}\n')
            output = self.run_bytes(b'', '--input', str(first), '--input', str(next_file))
            self.assertEqual(output[0], {'adopted': [], 'revision': 0, 'weight': -2})
            self.assertEqual(output[1], {'revision': 0, 'prediction': -8})
            self.assertEqual(output[2]['state'], 'closed')

    def test_round_after_worker_collection_and_historical_comparison(self):
        operations = [
            {'op': 'assemble', 'ticket': 'pulse', 'workers': [
                {'worker': 'single', 'origin': 0, 'samples': [{'x': 1, 'y': 3}]},
                {'worker': 'tail', 'origin': 0, 'samples': [{'x': 0, 'y': 8}, {'x': 1, 'y': 3}]}]},
            {'op': 'open', 'weight': 0},
            {'op': 'round', 'tickets': [
                {'id': 'pulse', 'parts': [{'origin': 0, 'gradient': -3, 'curvature': 1, 'count': 1},
                                          {'origin': 0, 'gradient': -3, 'curvature': 1, 'count': 2}]},
                {'id': 'quiet', 'parts': [{'origin': 0, 'gradient': 0, 'curvature': 0, 'count': 1}]}]},
            {'op': 'compare_revisions', 'source': 0, 'target': 1,
             'probes': [{'x': -1, 'observed': -2}, {'x': 1, 'observed': 3}]},
            {'op': 'lookup_tickets', 'tickets': ['pulse', 'next', 'quiet']},
        ]
        output = self.run_bytes(''.join(json.dumps(item)+'\n' for item in operations).encode())
        assembled, opened, published, comparison, lookup = output
        self.assertEqual(assembled['ticket'], operations[2]['tickets'][0])
        self.assertEqual(assembled['worker_squared_errors'], {'single': 9, 'tail': 73})
        self.assertEqual(opened['weight'], 0)
        self.assertEqual(published['weight'], 2)
        self.assertEqual(comparison['absolute_movement'], 4)
        self.assertEqual(comparison['net_movement'], 0)
        self.assertEqual(comparison['absolute_error_improvement'], 4)
        self.assertEqual(lookup['tickets'], [{'ticket': 'pulse', 'revision': 1, 'state': 'adopted'},
                                            {'ticket': 'next', 'state': 'unknown'},
                                            {'ticket': 'quiet', 'revision': 1, 'state': 'adopted'}])

    def test_many_quiet_rounds_use_history_pages_and_preserve_receipts(self):
        operations = [{'op': 'open', 'weight': 11}]
        for index in range(80):
            operations.append({'op': 'round', 'tickets': [
                {'id': f'{index}-a', 'parts': [{'origin': 0, 'gradient': 0, 'curvature': 0, 'count': 1}]},
                {'id': f'{index}-b', 'parts': [{'origin': 0, 'gradient': 0, 'curvature': 0, 'count': 3}]}]})
        operations += [{'op': 'history', 'limit': 60}, {'op': 'history', 'after': 59, 'limit': 60},
                       {'op': 'inspect'}, {'op': 'probe', 'x': -4, 'revision': 0}]
        output = self.run_bytes(''.join(json.dumps(item)+'\n' for item in operations).encode())
        for revision in range(1, 81):
            self.assertEqual(output[revision], {'revision': revision, 'weight': 11, 'pending': [],
                                                'adopted': [f'{revision-1}-a', f'{revision-1}-b']})
        first, second, status, old_probe = output[-4:]
        self.assertEqual(first['next_after'], 59)
        self.assertIsNone(second['next_after'])
        self.assertEqual([entry['revision'] for entry in first['entries']+second['entries']], list(range(81)))
        self.assertEqual(status['seen_tickets'], 160)
        self.assertEqual(status['adopted_tickets'], 160)
        self.assertEqual(old_probe, {'revision': 0, 'prediction': -44})

    def test_recovery_reuses_new_ids_after_rejected_full_session(self):
        quiet = {'origin': 0, 'gradient': 0, 'curvature': 0, 'count': 1}
        def pair(left, right):
            return {'op': 'round', 'tickets': [{'id': left, 'parts': [quiet]}, {'id': right, 'parts': [quiet]}]}
        payload = [{'op': 'open', 'weight': 28, 'capacity': 2}, pair('a', 'b'), pair('c', 'd'),
                   {'op': 'lookup_tickets', 'tickets': ['d', 'b']}, {'op': 'inspect'},
                   {'op': 'open', 'weight': -9}, pair('c', 'd'), {'op': 'probe', 'x': 4}]
        outputs = self.run_bytes(''.join(json.dumps(item)+'\n' for item in payload).encode())
        self.assertEqual(outputs[2]['error'], 'history_full')
        self.assertEqual(outputs[2]['revision'], 1)
        self.assertEqual(outputs[3]['tickets'], [{'ticket': 'd', 'state': 'unknown'},
                                                 {'ticket': 'b', 'state': 'adopted', 'revision': 1}])
        self.assertEqual(outputs[4]['seen_tickets'], 2)
        self.assertEqual(outputs[6]['adopted'], ['c', 'd'])
        self.assertEqual(outputs[7], {'revision': 1, 'prediction': -36})
