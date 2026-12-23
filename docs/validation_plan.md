# Field validation plan

## Purpose
1. Test whether the Sentinel-2 red-edge indices (#9) track the nitrogen
   status of the crop.
2. Test whether the management zones (#11) reflect real differences in
   nitrogen uptake and yield.
3. Test whether the stripes in WW05 come from uneven fertiliser spreading.

## Sampling design
Sampling points are created by `scripts/make_sampling_points.py`
(`results/sampling_points.gpkg` and `results/sampling_points.csv`):

- **45 zone points:** 3 per zone in each of the five fields, stratified
  random, at least 20 m inside the zone (10 m in the narrow low zone of WW05)
- **23 transect points:** every 10 m across WW05, perpendicular to the stripes

Each point stands for one 10 m Sentinel-2 pixel. Measurements are taken
within a radius of 5 m around the point, outside tramlines. Navigation with
QField (QGIS on a smartphone) or any GNSS app using the CSV; the actual
position of each sample is recorded.

## Measurements
| Measurement | Method | Timing |
|---|---|---|
| Chlorophyll | Chlorophyll meter (SPAD or N-Tester), 30 youngest fully developed leaves, mean | each campaign |
| Above-ground biomass | Cut of 0.5 m², dried at 60 °C, t dry matter per ha | each campaign |
| Plant N content | Dumas combustion analysis in the lab | each campaign |
| N uptake | Biomass × N content, kg N per ha | derived |
| Growth stage | BBCH per field | each campaign |
| Grain yield | Yield monitor or hand harvest of 1 m² per point | harvest |
| Field records | Sowing date, variety, N doses and dates, spreader working width, tramline spacing | interview with the farmer |

## Timing
- **Campaign 1 – BBCH 30–32** (start of stem elongation): decision on the
  second N dose
- **Campaign 2 – BBCH 37–39** (flag leaf): decision on the last N dose
- **Harvest:** yield

Each campaign takes place within ±3 days of a clear Sentinel-2 acquisition
that is usable for the field (see #7). With three satellites, a clear
acquisition is available about every 5–6 days per field.

## Matching field and satellite data
- Index values are taken from the pixel that contains the sampling point,
  with the 3 × 3 pixel mean as a robustness check.
- Points without a usable acquisition within ±3 days are excluded.

## Analysis
1. **Indices vs. nitrogen status:** regression of NDVI, NDRE, CIre and MTCI
   against N uptake and chlorophyll meter readings; R² and RMSE with
   leave-one-field-out cross-validation, because fields are the independent
   units. Expected: NDVI saturates in dense canopies, CIre and MTCI less.
2. **Zones:** differences in N uptake and yield between zones, with a mixed
   model (zone as fixed effect, field as random effect). Effect sizes and
   confidence intervals are reported, not only p-values.
3. **Stripes in WW05:** before the campaign, the unsmoothed vigour score
   along the transect is analysed for a regular period (autocorrelation).
   If the period matches the spreader working width from the field records,
   uneven spreading is likely. In the field, chlorophyll meter readings and
   biomass along the transect test this directly.

## Uncertainty and limitations
- 3 points per zone is the minimum for a first test; robust statistics per
  field need more points.
- Sources of error: position accuracy (smartphone about 3–5 m), time lag
  between satellite acquisition and sampling, residual haze, measurement
  error of the chlorophyll meter (repeated readings).
- One season and five fields near Braunschweig: results do not transfer
  automatically to other sites or years.
- Zones are relative within each field. Turning them into nitrogen rates
  needs a calibration, for example a target N uptake per zone.