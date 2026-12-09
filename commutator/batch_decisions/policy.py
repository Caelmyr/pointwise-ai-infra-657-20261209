from commutator.gradient_packets.service import evaluate

from .contracts import Choice


def choose(pair, current):
    left_weight = evaluate(pair.left, current.weight)
    last_weight = evaluate(pair.right, left_weight)
    return Choice(last_weight, pair.keys())


def finish(pending, current):
    return pending.proposed_weight
