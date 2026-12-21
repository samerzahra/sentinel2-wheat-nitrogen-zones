# Sentinel-2 Wheat Nitrogen Zones

Open-source workflow from Sentinel-2 L2A imagery to in-field management zones
for winter wheat in Lower Saxony, Germany.

> Work in progress: built step by step via issues and pull requests.

## Data
- **Sentinel-2 Level-2A** (surface reflectance), open and free via the
  [Earth Search STAC API](https://earth-search.aws.element84.com/v1) by Element 84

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
