# Sentinel-2 Wheat Nitrogen Zones

![Python 3.12](https://img.shields.io/badge/python-3.12-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

Open, reproducible workflow from **Sentinel-2 L2A imagery** to **in-field
management zones** for five winter wheat fields west of Braunschweig
(Lower Saxony, Germany), season 2026, including a plan for field validation.

![Management zones of the five winter wheat fields](results/zones_map.png)

- **80 scenes → 37 acquisition dates** (March–July 2026) after removing older
  processing versions and merging two overlapping tiles
- **24–28 clear observations per field** after pixel-level masking of clouds,
  shadows and field edges
- **4 indices:** NDVI, NDRE, CIre and MTCI as time series per field
- **3 management zones per field** from a CIre vigour score
- **68 sampling points** for a field validation campaign

The project was built step by step through issues and pull requests.
The closed issues document the reasoning behind each step.

## Key findings
1. **The BOA offset is already applied in the Earth Search pixel values.**
   The STAC metadata lists an offset of −0.1, but applying it gave NDVI
   values above 1. The raw values confirmed that the offset is already in
   the data (red in June: median 361, 77 % of values below 1000). Only the
   scale is applied now, and a plausibility check stops the workflow if
   NDVI or NDRE leave the range [−1, 1] (#9).
2. **NDVI saturates, red-edge indices do not.** From mid-May NDVI stays at
   about 0.9 in all fields, while CIre and MTCI keep separating the fields
   until their peak in late May to early June (#9).
3. **Zones show soil and management together.** Several zone borders are
   straight lines (stripes in WW05, headland bands in WW01 and WW05), which
   points to effects such as fertiliser spreading rather than soil (#11).
4. **Cloud cover must be judged per field, not per scene.** Tile-level cloud
   cover says little about a single field; the same date can be clear for
   one field and cloudy for another (#7).

## Workflow
```mermaid
flowchart LR
    stac["Earth Search STAC<br/>Sentinel-2 L2A"]
    ftw["Field data Lower Saxony<br/>crop types 2026"]
    sel["select_fields.py"]
    fields[("fields.gpkg")]
    load["load_time_series.py"]
    mask["mask_observations.py"]
    idx["compute_indices.py"]
    zon["make_zones.py"]
    smp["make_sampling_points.py"]
    ts["Index time series"]
    zmap["Zones map and zones.gpkg"]
    pts["Sampling points"]

    ftw --> sel --> fields
    stac --> load
    fields --> load --> mask --> idx --> zon --> smp
    idx --> ts
    zon --> zmap
    smp --> pts
```

## Reproduce
```bash
conda env create -f environment.yml
conda activate s2-wheat

python scripts/check_stac_access.py      # optional: test access to Sentinel-2
python scripts/select_fields.py          # study fields -> data/fields.gpkg
python scripts/load_time_series.py       # Sentinel-2 data cube -> data/raw (about 70 MB)
python scripts/mask_observations.py      # clouds, shadows, field edges -> data/processed
python scripts/compute_indices.py        # indices and time series plot -> results/
python scripts/make_zones.py             # management zones -> results/
python scripts/make_sampling_points.py   # sampling points -> results/
```

Run all scripts from the repository root. The first steps need internet
access; all data come from open sources. `scripts/explore_field_data.py`
documents how the field data were explored before selecting the fields (#3).

## Repository structure
```
├── data/fields.gpkg            study fields (committed)
├── data/raw/, data/processed/  data cubes (created locally, not committed)
├── docs/validation_plan.md     field validation campaign
├── results/                    tables, maps and figures
├── scripts/                    one script per workflow step
└── environment.yml             conda environment
```

## Results

### Index time series 2026
![Index time series of the five winter wheat fields](results/index_time_series.png)

- Median and 10–90 % range per field for each clear observation.
- Within-field variability is largest during green-up in April.
- NDVI saturates at about 0.9 from mid-May; CIre and MTCI keep separating
  the fields.

### Management zones
- **Vigour score:** mean z-score of CIre per pixel relative to its field,
  over 10–13 clear dates between 15 April and 15 June.
- **Zones:** three per field with k-means, smoothed with a 3 × 3 majority
  filter; polygons with area and mean vigour in `results/zones.gpkg`.
- **Stability:** the mean standard deviation of the z-scores is 0.2–0.5,
  so weak and strong areas were the same on most dates.

### Validation plan
[docs/validation_plan.md](docs/validation_plan.md) describes a field campaign
with chlorophyll meter readings, biomass cuts and plant N analysis at two
nitrogen decision stages (BBCH 30–32 and 37–39) and at harvest. The 68
sampling points (45 stratified by zone, 23 on a transect across WW05) are in
`results/sampling_points.gpkg` and `.csv`.

## Limitations and next steps
- No field measurements yet: indices and zones are **not validated**.
- One season and five fields; results do not transfer automatically to
  other sites or years.
- Zones are relative within each field; turning them into nitrogen rates
  needs a calibration.
- Some zones are smaller than 1 ha; a minimum zone size would make them
  easier to manage.
- Small drops in April may come from residual haze not flagged by SCL.

Next steps: analyse the unsmoothed vigour score along the WW05 transect for
a regular stripe pattern, and run the workflow and the field campaign in the
2027 season.

## Data sources and licenses
- **Sentinel-2 Level-2A:** contains modified Copernicus Sentinel data 2026,
  accessed via the [Earth Search STAC API](https://earth-search.aws.element84.com/v1)
  by Element 84.
- **Field boundaries and crop types:** harmonized field data for Lower Saxony
  (`de_nds`, edition 2026) by
  [Fields of the World](https://source.coop/ftw/harmonized-field-data/de_nds).
  © ML/SLA Niedersachsen (2024), DL-DE-BY-2.0
  (www.govdata.de/DL-DE-BY-2.0), Daten bearbeitet.
- **Code:** MIT License, see [LICENSE](LICENSE).

## Author
**Samer Zahra**, agricultural engineer (M.Sc. Crop Science, University of Bonn)
with a focus on sensor-based crop monitoring and geodata.
[LinkedIn](https://www.linkedin.com/in/samer-zahra-b0731014a)