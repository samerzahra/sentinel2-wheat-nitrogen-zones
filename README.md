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

Derive three management zones per field from the CIre time series:
```bash
python scripts/make_zones.py
```


Calculate NDVI and red-edge indices and plot their time series per field:
```bash
python scripts/compute_indices.py
```


## Results (work in progress)

### Index time series 2026
![Index time series of the five winter wheat fields](results/index_time_series.png)

- NDVI saturates at about 0.9 from mid-May, while the red-edge indices
  (CIre, MTCI) keep separating the fields until their peak in late May
  to early June.
- Within-field variability (10–90 % range) is largest during green-up in April.
- Earth Search pixel values already include the BOA offset, so only the
  scale (0.0001) is applied. A plausibility check stops the script if NDVI
  or NDRE leave the range [−1, 1] (see #9).

  ### Management zones
![Management zones of the five winter wheat fields](results/zones_map.png)

- **Vigour score:** mean z-score of CIre per pixel relative to its field,
  over 10–13 usable dates between 15 April and 15 June. Three zones per
  field with k-means, smoothed with a 3 × 3 majority filter.
- **Stable patterns:** the mean standard deviation of the z-scores is
  0.2–0.5, so weak and strong areas were the same on most dates.
- **Management signals:** several zone borders are straight lines (stripes
  in WW05, edge bands in WW01 and WW05). They point to effects such as
  fertiliser spreading or headlands rather than soil, and should be checked
  against aerial images and farm records.
- **Relative zones:** zones compare areas within each field. Linking them to
  nitrogen supply needs field measurements.

  ### Validation plan
A field campaign to test the indices and zones is described in
[docs/validation_plan.md](docs/validation_plan.md). The 68 sampling points
(45 stratified by zone, 23 on a transect across WW05) are created with:

```bash
python scripts/make_sampling_points.py
```