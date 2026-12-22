# The data

`pune_2026.parquet` holds 417,231 rows, one for each station and 15-minute step from 1 January to 16 December 2026. It covers 14 official air quality stations in Pune and Pimpri-Chinchwad.

**Source:** Central Pollution Control Board, collected by the [india-cpcb-aqi](https://github.com/Vonter/india-cpcb-aqi) project (2026 file, downloaded on 23 December 2026).

**License:** the source is under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). This smaller file is made from it, so it is under the same license. If you share a changed version, credit both and keep it open.

| Column | Meaning |
|---|---|
| `station`, `city` | Station name, shortened, and its city |
| `ts` | Time of the reading. The source labels it UTC, but it is Indian time |
| `pm10`, `pm25` | Dust, µg/m³ |
| `temp`, `humidity`, `sun` | Temperature (°C), relative humidity (%), sunlight (W/m²) |

**What I changed**
- Kept the 14 Pune stations and these columns, out of the whole country.
- Shortened station names and rounded to two decimals.
- Removed the UTC label and left the clock times as they were.

**No reading was corrected or removed.** The faults are the point of the project.

The 24-hour limits used (100 µg/m³ for PM10, 60 for PM2.5) are from India's National Ambient Air Quality Standards, 2009.
