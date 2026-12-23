"""Calculate NDVI and red-edge indices per pixel and summarise them per field and date.

Input:  data/processed/s2_l2a_2026_masked.nc (from mask_observations.py)
Output: data/processed/indices_2026.nc (per-pixel indices, not committed)
        results/index_time_series.csv
        results/index_time_series.png
"""
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import pandas as pd
import xarray as xr

matplotlib.use("Agg")  # only save figures to files: no GUI backend (avoids loading Qt)

MASKED = Path("data/processed/s2_l2a_2026_masked.nc")
OUTPUT = Path("data/processed/indices_2026.nc")
TABLE = Path("results/index_time_series.csv")
FIGURE = Path("results/index_time_series.png")

MIN_MTCI_DENOMINATOR = 0.01  # B5 - B4 below 1 % reflectance makes MTCI unstable
INDICES = ["NDVI", "NDRE", "CIre", "MTCI"]

cube = xr.open_dataset(MASKED)


# Earth Search stores harmonized values: the BOA offset (-0.1) is already applied to the
# pixel values, although the STAC metadata still lists it. Checked in #9: the median red
# value in June is 361 (3.6 % reflectance) and 77 % of all red values are below 1000,
# which would mean negative reflectance if the offset were applied again.
APPLY_OFFSET = False


def to_reflectance(band):
    """Convert the stored integers to surface reflectance (0 = no data)."""
    values = cube[band]
    reflectance = values.where(values > 0) * values.attrs["reflectance_scale"]
    if APPLY_OFFSET:
        reflectance = reflectance + values.attrs["reflectance_offset"]
    return reflectance


# Sentinel-2 bands: B4 = red, B5-B7 = red edge 1-3, B8 = NIR
b4 = to_reflectance("red")
b5 = to_reflectance("rededge1")
b6 = to_reflectance("rededge2")
b7 = to_reflectance("rededge3")
b8 = to_reflectance("nir")

indices = xr.Dataset({
    "NDVI": (b8 - b4) / (b8 + b4),
    "NDRE": (b8 - b5) / (b8 + b5),
    "CIre": b7 / b5 - 1,
    "MTCI": ((b6 - b5) / (b5 - b4)).where((b5 - b4) > MIN_MTCI_DENOMINATOR),
}).astype("float32")


# Plausibility check: normalized indices must lie between -1 and 1
for index in ["NDVI", "NDRE"]:
    if float(abs(indices[index]).max()) > 1:
        raise ValueError(f"{index} outside [-1, 1]: check the reflectance conversion")

# Field statistics for usable dates only (see #7)
rows = []
for number, field_id in enumerate(cube["field_id"].values, start=1):
    in_field = cube["field_raster"] == number
    usable = cube["usable"].sel(field_id=field_id).values
    for index in INDICES:
        values = indices[index].where(in_field).isel(time=usable)
        stats = values.quantile([0.1, 0.5, 0.9], dim=["x", "y"])
        count = values.count(dim=["x", "y"])
        for i, date in enumerate(values.time.values):
            rows.append({
                "field_id": field_id,
                "date": pd.Timestamp(date).date(),
                "index": index,
                "p10": round(float(stats.sel(quantile=0.1)[i]), 4),
                "median": round(float(stats.sel(quantile=0.5)[i]), 4),
                "p90": round(float(stats.sel(quantile=0.9)[i]), 4),
                "n_pixels": int(count[i]),
            })
table = pd.DataFrame(rows)

# Plot: one panel per index, one line per field (median) with the 10-90 % range
fig, axes = plt.subplots(2, 2, figsize=(12, 8), sharex=True)
for ax, index in zip(axes.flat, INDICES):
    for field_id, group in table[table["index"] == index].groupby("field_id"):
        dates = pd.to_datetime(group["date"])
        line, = ax.plot(dates, group["median"], marker="o", markersize=3, label=field_id)
        ax.fill_between(dates, group["p10"], group["p90"], color=line.get_color(), alpha=0.15)
    ax.set_title(index)
    ax.grid(alpha=0.3)
axes[0, 0].legend(title="Field")
fig.suptitle("Winter wheat 2026, west of Braunschweig: median and 10-90 % range per field")
fig.autofmt_xdate()
fig.tight_layout()

# Save results
indices["field_raster"] = cube["field_raster"]
indices["usable"] = cube["usable"]
if "spatial_ref" in cube:
    indices["spatial_ref"] = cube["spatial_ref"]
OUTPUT.parent.mkdir(parents=True, exist_ok=True)
TABLE.parent.mkdir(parents=True, exist_ok=True)
indices.to_netcdf(OUTPUT, encoding={index: {"zlib": True, "complevel": 4} for index in INDICES})
table.to_csv(TABLE, index=False)
fig.savefig(FIGURE, dpi=150)

print(table.groupby("index")["median"].describe()[["count", "min", "50%", "max"]].round(3).to_string())
print(f"\nSaved {OUTPUT}, {TABLE} and {FIGURE}")