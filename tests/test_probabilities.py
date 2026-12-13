import math

import numpy as np
import pytest

from models.dixon_coles import dixon_coles_matrix, tau
from models.poisson import poisson_pmf, score_matrix
from prediction.goals_analysis import analytic_total_distribution, total_goals_distribution
from prediction.probability_engine import half_time_markets, markets_from_matrix


def test_1x2_sums_to_one():
    mk = markets_from_matrix(score_matrix(1.7, 1.0))
    assert mk["home_win"] + mk["draw"] + mk["away_win"] == pytest.approx(1.0)


def test_stronger_home_team_favoured():
    mk = markets_from_matrix(score_matrix(2.2, 0.7))
    assert mk["home_win"] > mk["away_win"] > 0.05


def test_over_under_complements():
    mk = markets_from_matrix(score_matrix(1.5, 1.2))
    for line in [0.5, 1.5, 2.5, 3.5, 4.5]:
        assert mk["over"][line] + mk["under"][line] == pytest.approx(1.0, abs=1e-9)


def test_btts_analytic():
    lam_h, lam_a = 1.6, 1.2
    mk = markets_from_matrix(score_matrix(lam_h, lam_a, max_goals=15))
    expected = (1 - math.exp(-lam_h)) * (1 - math.exp(-lam_a))
    assert mk["btts_yes"] == pytest.approx(expected, abs=2e-3)
    assert mk["btts_yes"] + mk["btts_no"] == pytest.approx(1.0)


def test_correct_score_buckets_sum_to_one():
    mk = markets_from_matrix(score_matrix(1.5, 1.1))
    assert sum(mk["correct_score"].values()) == pytest.approx(1.0)
    assert mk["correct_score"]["1-1"] == pytest.approx(poisson_pmf(1, 1.5) * poisson_pmf(1, 1.1), abs=0.01)


def test_total_goals_distribution_matches_analytic_poisson():
    m = score_matrix(1.6, 1.2, max_goals=12)
    dist = total_goals_distribution(m)
    analytic = analytic_total_distribution(1.6, 1.2, max_goals=12)
    for k in range(0, 7):
        assert dist[k] == pytest.approx(analytic[k], abs=0.01)


def test_dixon_coles_tau_values():
    assert tau(0, 0, 1.4, 1.1, -0.1) == pytest.approx(1 + 1.4 * 1.1 * 0.1)
    assert tau(0, 1, 1.4, 1.1, -0.1) == pytest.approx(1 - 0.14)
    assert tau(1, 0, 1.4, 1.1, -0.1) == pytest.approx(1 - 0.11)
    assert tau(1, 1, 1.4, 1.1, -0.1) == pytest.approx(1.1)
    assert tau(3, 2, 1.4, 1.1, -0.1) == 1.0


def test_dixon_coles_matrix_sums_and_boosts_00():
    dc = dixon_coles_matrix(1.5, 1.15, rho=-0.10)
    pois = score_matrix(1.5, 1.15)
    assert dc.sum() == pytest.approx(1.0)
    assert dc[0, 0] > pois[0, 0]  # negative rho boosts 0-0


def test_half_time_unavailable_without_data():
    assert half_time_markets(None, None) is None
    ht = half_time_markets(0.7, 0.5)
    assert ht["ht_home_win"] + ht["ht_draw"] + ht["ht_away_win"] == pytest.approx(1.0)


def test_metrics_known_case():
    from evaluation import metrics
    y = np.array([0, 1, 2, 0])
    p = np.eye(3)[y] * 0.8 + 0.1 / 3
    # perfect-ish ranking (argmax correct)
    assert metrics.accuracy(y, p) == pytest.approx(1.0)
    assert metrics.log_loss(y, p) < 0.4
    cm = metrics.confusion_matrix(y, p)
    assert cm.diagonal().sum() == 4
