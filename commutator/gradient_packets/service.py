from .contracts import InvalidPacket, Ticket
from .reduction import combine_at, combine_parts, round_ratio


def parse_pair(raw):
    if not isinstance(raw, list) or len(raw) != 2:
        raise InvalidPacket('a publication round requires exactly two tickets')
    left, right = (Ticket.decode(item) for item in raw)
    if left.key == right.key:
        raise InvalidPacket('the two ticket identifiers must be distinct')
    return left, right


def describe(ticket):
    snapshot = combine_parts(ticket.parts)
    return {'ticket': ticket.key, 'parts': len(ticket.parts), 'origins': sorted({part.origin for part in ticket.parts}),
            'summary': snapshot.as_dict()}


def evaluate(ticket, weight):
    summary = combine_at(ticket.parts, weight)
    return weight - round_ratio(summary.gradient, summary.count)
