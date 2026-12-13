import math

import numpy as np
import pytest

from models.poisson import (poisson_distribution, poisson_pmf, score_matrix,
                            score_matrix_raw, tail_probability)


def test_pmf_known_values():
    assert poisson_pmf(0, 1.0) == pytest.approx(math.exp(-1), abs=1e-12)
    assert poisson_pmf(2, 2.0) == pytest.approx(math.exp(-2) * 2.0, abs=1e-12)
    assert poisson_pmf(3, 1.5) == pytest.approx(math.exp(-1.5) * 1.5**3 / 6, abs=1e-12)


def test_pmf_matches_scipy():
    scipy_stats = pytest.importorskip("scipy.stats")
    for lam in [0.3, 1.0, 2.7]:
        for k in range(8):
            assert poisson_pmf(k, lam) == pytest.approx(float(scipy_stats.poisson.pmf(k, lam)), abs=1e-10)


def test_distribution_sums_to_one_minus_tail():
    dist = poisson_distribution(1.8, max_goals=15)
    assert dist.sum() == pytest.approx(1.0 - tail_probability(1.8, 15), abs=1e-9)
    assert dist.sum() > 0.999999


def test_zero_lambda():
    assert poisson_pmf(0, 0.0) == 1.0
    assert poisson_pmf(1, 0.0) == 0.0


def test_negative_lambda_rejected():
    with pytest.raises(ValueError):
        poisson_pmf(1, -0.5)


def test_score_matrix_renormalised_sums_to_one():
    m = score_matrix(1.6, 1.1, max_goals=10)
    assert m.sum() == pytest.approx(1.0)
    assert m.shape == (11, 11)


def test_score_matrix_raw_tail_positive_but_small():
    raw = score_matrix_raw(1.6, 1.1, max_goals=10)
    assert 0.99 < raw.sum() < 1.0


def test_score_matrix_independence_cell():
    lam_h, lam_a = 1.4, 1.0
    m = score_matrix_raw(lam_h, lam_a, max_goals=12)
    assert m[2, 1] == pytest.approx(poisson_pmf(2, lam_h) * poisson_pmf(1, lam_a))
