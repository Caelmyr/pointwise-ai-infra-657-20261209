from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Summary:
    count: int = 0
    gradient: int = 0
    curvature: int = 0

    def combine(self, other):
        return Summary(self.count + other.count, self.gradient + other.gradient,
                       self.curvature + other.curvature)

    def as_dict(self):
        return {'count': self.count, 'gradient': self.gradient, 'curvature': self.curvature}


def round_ratio(numerator, denominator):
    whole, rest = divmod(numerator, denominator)
    twice_remainder = 2 * rest
    if twice_remainder > denominator or twice_remainder == denominator and whole % 2:
        return whole + 1
    return whole


def combine_parts(parts):
    count = 0
    gradient = 0
    curvature = 0
    for part in parts:
        count += part.count
        gradient += part.gradient
        curvature += part.curvature
    return Summary(count, gradient, curvature)


def combine_at(parts, weight):
    count = 0
    gradient = 0
    curvature = 0
    for part in parts:
        count += part.count
        gradient += part.gradient + part.curvature * (weight - part.origin)
        curvature += part.curvature
    return Summary(count, gradient, curvature)
