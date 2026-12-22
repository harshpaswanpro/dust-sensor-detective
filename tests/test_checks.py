import numpy as np
import pytest

from dustcheck import checks
from dustcheck.checks import Settings

NAN = float("nan")
rng = np.random.default_rng(0)
AIR = 80 + 40 * np.sin((np.arange(384) - 12) / 96 * 2 * np.pi) + rng.normal(0, 2, 384)
USUAL = float(np.log(0.8))
SET = Settings(stuck=12, spike=2, drift=2, clock=0.05)


def test_runs_keeps_only_long_stretches():
    assert checks.runs(np.array([1, 1, 0, 1, 1, 1], bool), 3) == [(3, 6)]
    assert checks.runs(np.zeros(4, bool), 1) == []


def test_stuck_needs_the_full_length():
    x = np.array([1, 5, 5, 5, 5, 2.0])
    assert checks.stuck(x, 4) == [(1, 5)]
    assert checks.stuck(x, 5) == []


def test_a_gap_is_not_a_stuck_sensor():
    assert checks.stuck(np.full(20, NAN), 4) == []
    assert checks.stuck(np.array([5, 5, NAN, 5, 5]), 3) == []


def test_swapped_needs_two_readings_in_a_row():
    pm10 = np.array([50, 20, 50, 20, 20.0])
    assert checks.swapped(pm10, np.full(5, 30.0)) == [(3, 5)]


def test_limits_catches_zero_and_ceiling():
    assert checks.limits(np.array([40, 0, 40, 999.99, NAN])) == [(1, 2), (3, 4)]


def test_spike_must_beat_both_neighbours():
    assert checks.spike(np.array([50, 300, 60.0]), 2) == [(1, 2)]
    assert checks.spike(np.array([50, 300, 280.0]), 2) == []  # a real rise stays up
    assert checks.spike(np.array([5, 20, 5.0]), 2) == []  # tiny changes in clean air do not count
    assert checks.spike(np.array([50, 300, NAN]), 2) == []


def test_a_healthy_sensor_raises_nothing():
    found = checks.check(AIR * 0.8, AIR * 0.3, AIR, USUAL, SET)
    assert not any(found.values())


def test_drift_is_found_either_way():
    for by in (2.6, 1 / 2.6):
        x = AIR * 0.8
        x[192:] *= by
        got = checks.drift(x, AIR, USUAL, 2)
        assert got and got[-1][1] == 384


def test_a_smoky_city_is_not_drift():
    smoke = np.where(np.arange(384) > 192, 6, 1)
    assert checks.drift(AIR * 0.8 * smoke, AIR * smoke, USUAL, 2) == []


@pytest.mark.parametrize("way", [checks.SHIFT, -checks.SHIFT])
def test_wrong_clock_is_found(way):
    assert checks.clock(np.roll(AIR, way), AIR, 0.05) == [(0, 384)]


def test_match_needs_a_day_of_readings():
    x = np.full(384, NAN)
    x[:50] = AIR[:50]
    assert np.isnan(checks.match(x, AIR))
    assert checks.clock_score(x, AIR) == 0
