import numpy as np
import pandas as pd
import pytest

from dustcheck import readings


def test_missing_column_stops(frame, save):
    with pytest.raises(ValueError, match="humidity"):
        readings.load(save(frame.drop(columns="humidity")))


def test_repeated_reading_stops(frame, save):
    with pytest.raises(ValueError, match="two readings"):
        readings.load(save(pd.concat([frame, frame.head(1)])))


def test_odd_times_stop(frame, save):
    d = frame.copy()
    d.loc[0, "ts"] += pd.Timedelta(minutes=7)
    with pytest.raises(ValueError, match="15-minute"):
        readings.load(save(d))


def test_empty_file_stops(frame, save):
    with pytest.raises(ValueError, match="no rows"):
        readings.load(save(frame.head(0)))


def test_dropped_rows_become_gaps(frame, save):
    r = readings.load(save(frame.drop(index=[5, 6])))
    assert np.flatnonzero(np.isnan(r.values["pm10"][0])).tolist() == [5, 6]


def test_peers_leave_out_the_station_itself(frame, save):
    d = frame.copy()
    d.loc[d.station == "Station A", "pm10"] = 5000
    r = readings.load(save(d))
    assert np.nanmax(r.peers(0)) < 1000


def test_too_few_peers_gives_no_answer(frame, save):
    r = readings.load(save(frame[frame.station < "Station E"]))
    assert np.isnan(r.peers(0)).all()
