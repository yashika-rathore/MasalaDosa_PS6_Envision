# Data folder

| File | What it is |
| --- | --- |
| `SolarShield_Master_2015_2025.csv` | **Your original Round 1 dataset, unchanged** (96,432 hourly rows, 2015-01-01 to 2025-12-31 UTC). |
| `SolarShield_prepared_2015_2025.csv` | **New file** created by `python -m src.run_pipeline`. Same rows plus extra columns: `kp`, `activity_category`, `dst_level`, `storm_from_kp`, `storm_label_matches_kp`. Timestamps are written as ISO-8601 UTC (`...Z`). |

SHA-256 of the original file (to prove it was not altered):
`03188c66fe1ecb40b1160d946272bf37c83070260842f2a83797c2acfddf1e79`

You can check it yourself: `certutil -hashfile data\SolarShield_Master_2015_2025.csv SHA256` (Windows) or `shasum -a 256 data/SolarShield_Master_2015_2025.csv` (macOS/Linux).

## If the CSV is missing

The dashboard looks for the data in this order:

1. `data/SolarShield_Master_2015_2025.csv` (the original; preferred)
2. `SolarShield_Master_2015_2025.csv` in the project's top folder
3. `data/SolarShield_prepared_2015_2025.csv` (fallback only)

If none exists it shows a clear message. Copy your Round 1 file into this `data` folder (keep the exact name) and refresh the browser.

## Columns in the original CSV

| Column | Meaning | Unit |
| --- | --- | --- |
| `timestamp` | Hour of observation (UTC) | - |
| `solar_wind_speed` | Solar wind bulk speed | km/s |
| `proton_density` | Proton number density | cm^-3 |
| `imf_bz_gsm` | North-south component of the interplanetary magnetic field (GSM) | nT |
| `magnetic_field` | Magnitude of the interplanetary magnetic field | nT |
| `flow_pressure` | Solar wind flow pressure | nPa |
| `proton_temperature` | Proton temperature | K |
| `kp_raw` | Kp index x 10 (so Kp = kp_raw / 10); updated every 3 hours | - |
| `dst` | Dst index (hourly) | nT |
| `storm` | Round 1 binary label (1 if Kp >= 5) | 0/1 |
| `year` | Calendar year | - |

Missing measurements are empty cells. They are never replaced by zero.
