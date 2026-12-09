from commutator.gradient_packets.service import evaluate

from .contracts import Choice, Pending


def choose(pair, current):
    weight = current.weight
    left_last = evaluate(pair.right, evaluate(pair.left, weight))
    right_last = evaluate(pair.left, evaluate(pair.right, weight))
    if left_last == right_last:
        return Choice(left_last, pair.keys())
    adopted_weight = evaluate(pair.left, weight)
    deferred = Pending(pair.right, evaluate(pair.right, adopted_weight), current.revision + 1)
    return Choice(adopted_weight, (pair.left.key,), (deferred,))


def finish(pending, current):
    return evaluate(pending.ticket, current.weight)
