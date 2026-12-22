import copy

import numpy as np
import pytest

from dustcheck import checks, study


@pytest.fixture(scope="module")
def window(made):
    r, peers, _ = made
    return study.cut(r, peers, 2, 4000, 384)


@pytest.mark.parametrize("kind", study.FAULTS)
def test_planting_never_touches_the_real_reading(window, kind):
    before = window.pm10.copy(), window.pm25.copy()
    f = study.plant(window, kind, np.random.default_rng(0))
    assert np.array_equal(window.pm10, before[0]) and np.array_equal(window.pm25, before[1])
    assert not np.array_equal(f.pm10, window.pm10)
    if kind != "clock":
        outside = np.r_[0:f.a, f.b:384]
        assert np.array_equal(f.pm10[outside], window.pm10[outside])


def test_unknown_fault_stops(window):
    with pytest.raises(ValueError, match="unknown"):
        study.plant(window, "gremlin", np.random.default_rng(0))


def test_usual_gap_looks_only_backwards():
    g = np.r_[np.zeros(1000), np.full(1000, 9.0)]
    assert study.usual_gap(g, 1000) == 0
    assert np.isnan(study.usual_gap(g, 100))


def test_strength_agrees_with_the_checks(made, cfg):
    r, peers, _ = made
    rng = np.random.default_rng(5)
    for w in study.sample(r, peers, 0, len(r.times), 12, 384, rng):
        for kind in study.TUNED:
            x = study.plant(w, kind, rng).pm10
            for setting in cfg["try"][kind]:
                s = checks.Settings(**{k: setting if k == kind else cfg["try"][k][0] for k in study.TUNED})
                flagged = bool(checks.check(x, w.pm25, w.peers, w.usual, s)[kind])
                assert flagged == bool(study.flags(kind, np.array([study.strength(kind, x, w)]), setting)[0]), (kind, setting)


def test_settings_do_not_depend_on_later_months(made, cfg):
    r, peers, _ = made
    split = r.step(cfg["split"])
    other = copy.deepcopy(r)
    other.values["pm10"][:, split:] = np.random.default_rng(9).uniform(1, 900, other.values["pm10"][:, split:].shape)
    a = study.run(r, peers, cfg)
    b = study.run(other, [other.peers(i) for i in range(len(other.stations))], cfg)
    assert a["settings"] == b["settings"] and a["tried"] == b["tried"]
    assert a["late"] != b["late"]


def test_clean_city_gives_a_strong_result(made, cfg):
    r, peers, _ = made
    late = study.run(r, peers, cfg)["late"]
    assert late["any_untouched"] <= 0.05
    assert late["swapped"]["share"] == 1
    assert late["clock"]["share"] > 0.9


def test_impossible_target_stops(made, cfg):
    r, peers, _ = made
    w = study.sample(r, peers, 0, len(r.times), 10, 384, np.random.default_rng(0))
    with pytest.raises(ValueError, match="false alarms"):
        study.choose(w, {**cfg, "max_false_rate": -1})


def test_too_little_data_stops(made):
    r, peers, _ = made
    with pytest.raises(ValueError, match="usable windows"):
        study.sample(r, peers, 0, 850, 5, 384, np.random.default_rng(0))
