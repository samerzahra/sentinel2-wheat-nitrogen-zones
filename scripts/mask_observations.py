"""Mask clouds, shadows and field edges per pixel, and find usable observations per field.

Input:  data/raw/s2_l2a_2026.nc (from load_time_series.py), data/fields.gpkg
Output: data/processed/s2_l2a_2026_masked.nc (not committed)
        results/valid_share_per_field.csv
"""
from pathlib import Path

import geopandas as gpd
import pandas as pd
import xarray as xr
from rasterio.features import rasterize
from rasterio.transform import from_origin

RAW = Path("data/raw/s2_l2a_2026.nc")
FIELDS = Path("data/fields.gpkg")
OUTPUT = Path("data/processed/s2_l2a_2026_masked.nc")
TABLE = Path("results/valid_share_per_field.csv")

INNER_BUFFER_M = 20    # mixed pixels and shadows at field edges (see #3)
EDGE_BUFFER_PX = 2     # extend invalid areas by 2 pixels = 20 m
MIN_VALID_SHARE = 0.8  # minimum share of valid pixels per field and date

# SCL classes kept as valid: 4 = vegetation, 5 = not vegetated (sparse crop early in the season)
VALID_SCL = [4, 5]
BANDS = ["red", "nir", "rededge1", "rededge2", "rededge3"]

cube = xr.open_dataset(RAW)
fields = gpd.read_file(FIELDS)

# 1. Field raster: every pixel gets the number of its field (0 = outside all fields)
resolution = float(cube.x[1] - cube.x[0])
transform = from_origin(
    float(cube.x[0]) - resolution / 2, float(cube.y[0]) + resolution / 2, resolution, resolution
)
inner_fields = fields.geometry.buffer(-INNER_BUFFER_M)
field_raster = rasterize(
    [(geometry, number) for number, geometry in enumerate(inner_fields, start=1)],
    out_shape=(cube.sizes["y"], cube.sizes["x"]),
    transform=transform,
    fill=0,
    dtype="uint8",
)
field_raster = xr.DataArray(field_raster, dims=("y", "x"), coords={"y": cube.y, "x": cube.x})

# 2. Valid pixels: allowed SCL classes, with invalid areas extended by EDGE_BUFFER_PX
invalid = (~cube["scl"].isin(VALID_SCL)).astype("uint8")
window = 2 * EDGE_BUFFER_PX + 1
invalid = invalid.rolling(x=window, y=window, center=True, min_periods=1).max()
valid = invalid == 0

# 3. Share of valid pixels per field and date
rows = []
for number, field_id in enumerate(fields["field_id"], start=1):
    in_field = field_raster == number
    n_pixels = int(in_field.sum())
    valid_share = valid.where(in_field).sum(dim=["x", "y"]) / n_pixels
    for date, share in zip(cube.time.values, valid_share.values):
        rows.append({
            "field_id": field_id,
            "date": pd.Timestamp(date).date(),
            "n_pixels": n_pixels,
            "valid_share": round(float(share), 3),
        })
table = pd.DataFrame(rows)
table["usable"] = table["valid_share"] >= MIN_VALID_SHARE

# 4. Masked cube: only valid pixels inside the fields keep their values (0 = no data)
keep = valid & (field_raster > 0)
masked = xr.Dataset({band: cube[band].where(keep, 0) for band in BANDS})
for band in BANDS:
    masked[band].attrs = cube[band].attrs
masked["field_raster"] = field_raster
if "spatial_ref" in cube:  # keep the coordinate reference system (EPSG:25832) for maps later
    masked["spatial_ref"] = cube["spatial_ref"]
masked["usable"] = xr.DataArray(
    table.pivot(index="field_id", columns="date", values="usable").loc[fields["field_id"]].values,
    dims=("field_id", "time"),
    coords={"field_id": fields["field_id"].values, "time": cube.time},
)

OUTPUT.parent.mkdir(parents=True, exist_ok=True)
TABLE.parent.mkdir(parents=True, exist_ok=True)
masked.to_netcdf(OUTPUT)
table.to_csv(TABLE, index=False)

summary = table.groupby("field_id").agg(
    pixels=("n_pixels", "first"), usable_dates=("usable", "sum"), dates=("usable", "size")
)
print(summary.to_string())
print(f"\nSaved masked cube to {OUTPUT} and table to {TABLE}")