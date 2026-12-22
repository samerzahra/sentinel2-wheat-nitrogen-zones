# Sentinel-2 Wheat Nitrogen Zones

Open-source workflow from Sentinel-2 L2A imagery to in-field management zones
for winter wheat in Lower Saxony, Germany.

> Work in progress: built step by step via issues and pull requests.

## Data
- **Sentinel-2 Level-2A** (surface reflectance), open and free via the
  [Earth Search STAC API](https://earth-search.aws.element84.com/v1) by Element 84
- **Field boundaries and crop types**: harmonized field data for Lower Saxony
  (`de_nds`, edition 2026) by
  [Fields of the World](https://source.coop/ftw/harmonized-field-data/de_nds).
  © ML/SLA Niedersachsen (2024), DL-DE-BY-2.0
  (www.govdata.de/DL-DE-BY-2.0), Daten bearbeitet

## Study area
The five largest winter wheat fields (crop code 115) in a 5 × 5 km test area
west of Braunschweig, 8.6–15.1 ha each (`data/fields.gpkg`, EPSG:25832).

## Setup
```bash
conda env create -f environment.yml
conda activate s2-wheat
```

## Usage
Check access to the Sentinel-2 archive and list available scenes:
```bash
python scripts/check_stac_access.py
```

Select the study fields from the open field data:
```bash
python scripts/select_fields.py
```

Load the Sentinel-2 time series for the study fields
(saved locally to `data/raw/`, not committed):
```bash
python scripts/load_time_series.py
```

Mask clouds, shadows and field edges, and list usable observations per field:
```bash
python scripts/mask_observations.py
```