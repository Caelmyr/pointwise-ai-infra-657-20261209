from commutator.gradient_packets.contracts import identifier
from commutator.gradient_packets.service import parse_pair
from commutator.model_revisions.contracts import (MAX_REVISIONS, MAX_STIMULUS, Confirmation,
                                                  bounded_integer)

from .contracts import BatchError, Pair

MAX_EXPECTED = (1 << 127) - 1


def shape(message, required, optional=()):
    if not isinstance(message, dict):
        raise BatchError('invalid_request', 'expected an object')
    keys = message.keys()
    missing = set(required) - keys
    extras = keys - (set(required) | set(optional))
    if missing:
        raise BatchError('invalid_request', f'missing field: {min(missing)}')
    if extras:
        raise BatchError('invalid_request', f'unknown field: {min(extras)}')
    return message


def operation(message):
    if not isinstance(message, dict) or not isinstance(message.get('op'), str):
        raise BatchError('invalid_request', 'expected an operation name')
    return message['op']


def open_parameters(message):
    raw = shape(message, ('op', 'weight'), ('capacity',))
    return raw['weight'], raw.get('capacity', MAX_REVISIONS)


def decode_pair(message):
    raw = shape(message, ('op', 'tickets'))
    return Pair(*parse_pair(raw['tickets']))


def decode_confirmation(message):
    raw = shape(message, ('op', 'ticket', 'revision', 'x', 'expected'))
    revision = bounded_integer(raw['revision'], 0, MAX_REVISIONS-1, 'revision')
    stimulus = bounded_integer(raw['x'], -MAX_STIMULUS, MAX_STIMULUS, 'x')
    if stimulus == 0:
        raise BatchError('invalid_request', 'a confirmation needs a nonzero stimulus')
    expected = bounded_integer(raw['expected'], -MAX_EXPECTED, MAX_EXPECTED, 'expected')
    return Confirmation(identifier(raw['ticket']), revision, stimulus, expected)


def decode_probe(message):
    raw = shape(message, ('op', 'x'), ('revision',))
    if 'revision' in raw:
        revision = bounded_integer(raw['revision'], 0, MAX_REVISIONS-1, 'revision')
    else:
        revision = None
    return raw['x'], revision


def decode_ticket(message):
    raw = shape(message, ('op', 'ticket'))
    return identifier(raw['ticket'])
