"""PLANTED by review 12 (never commit): platform maths the M35a guard should flag."""
import math as m
import statistics

import numpy as np


def a(x: float) -> float:
    return float(np.exp(x))  # numpy's SIMD exp


def b(x: float) -> float:
    return m.exp(x)  # math aliased


def c(x: float) -> float:
    return pow(x, 0.5)  # builtin pow on floats


def d(p: float) -> float:
    return statistics.NormalDist().inv_cdf(p)  # C-free but erf/log in statistics


def e(xs: list[float]) -> float:
    return statistics.geometric_mean(xs)  # log and exp


def f(x: float) -> float:
    return float(np.power(x, 0.3)) + float(np.tanh(x)) + float(np.log1p(x))
