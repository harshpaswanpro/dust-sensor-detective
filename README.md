# Dust sensor detective

> **Which dust sensor is lying?** 1,420 problems in a year of real readings, and the clock label was wrong too.

[![tests](https://github.com/harshpaswanpro/dust-sensor-detective/actions/workflows/ci.yml/badge.svg)](https://github.com/harshpaswanpro/dust-sensor-detective/actions/workflows/ci.yml)

A dust monitoring dashboard is only as good as its sensors. This project finds the faulty ones in a year of real readings from Pune, logs each problem, and **measures how many faults it misses**.

**[Open the live page](https://harshpaswanpro.github.io/dust-sensor-detective/)**

![A tour of the page](assets/tour.gif)

## What it found

It checks 786,171 PM10 and PM2.5 readings from 14 official stations, 1 January to 16 December 2026.

**1. The clock label is wrong.** The public file says its times are in UTC. But its sunlight sensors are brightest around noon in the file, and noon in Pune is about 07:05 UTC. Five light sensors put the file 5.5 hours ahead, which is Indian time. Trusting the label changes the daily limit verdict on **99 of 4,003** PM10 station-days and **91 of 4,059** for PM2.5.

![Sunlight sensor against the real sun](assets/clock.png)

**2. Sensors fell silent on the smokiest night.** On Diwali night 34% of PM10 readings were missing, against 19% on the seven nights before. Ten stations read 900 or more, close to the ceiling of 1,000.

![Diwali night](assets/diwali.png)

**3. A reading at the ceiling is not always a fault.** Of 33 readings flagged at a sensor's limit, 22 came while the rest of the city was smoky too. The log marks them "probably real".

**4. 1,420 problems are logged**, including one station stuck on 19.69 for 40 hours and thermometers reading -32 °C. The full list is in [`results/issues.csv`](results/issues.csv).

## How good are the checks?

I planted known faults in real readings. The settings were chosen on January to June, then tested **once** on July to December: 500 windows of four days for each fault.

| Fault | Caught | Untouched windows flagged |
|---|---|---|
| PM2.5 and PM10 swapped | **100%** | 0.4% |
| One reading far too high | **89%** | 1.0% |
| Stuck on one value | **79%** | 0.6% |
| Clock off by 5.5 hours | **73%** | 0.6% |
| Slow drift | **65%** | 4.6% |

Together the checks caught 2,027 of 2,500 planted faults and flagged 6.8% of untouched windows. Real readings hold real faults, so some of those flags are correct.

**It misses small faults.** It finds every sensor stuck for 4 hours or more, 59% of those stuck for 2 to 4 hours, and none under 2 hours. It finds 98% of drifts of 2.5 times or more, but 12% of drifts below 1.6 times. The drift check was also noisier in the later months (4.6%) than the 2% it was set for.

![Planted faults caught](assets/caught.png)

## What you can do on the page

- **Walk the site.** A 3D building site where each post replays a real station. Dust and smoke follow the readings, and the sun follows the real time of day.
- **Find the liar.** Six stations, one planted fault. Name the sensor and the fault, then see if the checker did better.
- **Fix the clock.** Slide the file's clock until its sunlight matches the real sun.
- **Tune the checker.** Move four settings and rerun every check on 180 windows in your browser.
- **Read the issue log.** Filter by station and problem, and download it as CSV.

It works with a keyboard, on a phone, and with reduced motion turned on. The 3D is plain WebGL with no libraries.

## How each check works

| Check | Rule |
|---|---|
| Missing | No PM10 for 2 hours or more |
| Stuck | The same value 12 times in a row (3 hours) |
| Spike | One reading over 2 times both neighbours, and 50 µg/m³ above them |
| Swapped | PM2.5 above PM10 twice in a row, which is impossible |
| At its limit | PM10 at zero or below, or 900 and above |
| Drift | A day at 2 times the station's usual gap to the other stations |
| Clock | Matches the other stations better when moved by 5.5 hours |
| Weather | Impossible temperature or humidity, or sunlight at night |

The drift and clock checks compare a sensor with its neighbours, so a smoky night across the whole city does not count as a fault.

## What this does not show

- These are **city air stations, not sensors on building sites**. The building site on the page is imaginary.
- The planted faults are clean examples. Real faults can be messier, so real results may be lower.
- An issue is something to look at, not proof of a fault. Nobody has inspected these stations for this project.
- Neighbour checks need at least four other working stations.

## Run it

```bash
pip install -e ".[dev]"
dustcheck run     # checks the data, runs the study, writes results/, assets/ and docs/index.html
pytest            # 45 tests
```

Or with Docker: `docker build -t dustcheck . && docker run --rm dustcheck`

Every setting is in [`config.yml`](config.yml).

| Path | What it holds |
|---|---|
| `src/dustcheck/readings.py` | Loads the readings and stops on repeated rows, missing columns or odd times |
| `src/dustcheck/checks.py` | The checks |
| `src/dustcheck/study.py` | Planting faults, choosing the settings and the later test |
| `src/dustcheck/sun.py` | Works out the real clock from the sun |
| `src/dustcheck/daily.sql` | The daily report and the clock comparison, in DuckDB SQL |
| `src/dustcheck/issues.py` | The issue log |
| `src/dustcheck/site.py`, `site.html` | The 3D page |
| `results/` | The summary, issue log and daily report |
| `data/` | The readings and [where they came from](data/README.md) |

GitHub runs the code checks, the tests and the full build on Python 3.11 and 3.13 on each push. The page repeats the checks in JavaScript. I compared the two on 180 windows with three groups of settings, and all 2,700 results matched.

## Credit

Readings: Central Pollution Control Board, through [india-cpcb-aqi](https://github.com/Vonter/india-cpcb-aqi) by Vonter, under the Open Database License. The code is under the MIT License.

**[See all my projects](https://harshpaswanpro.github.io/)** in one room.
