"""Derive three management zones per field from the CIre time series.

Input:  data/processed/indices_2026.nc (from compute_indices.py), data/fields.gpkg
Output: results/zones.gpkg (zone polygons with area per zone)
        results/zones_map.png
"""
import os

# Avoid a known KMeans memory-leak warning on Windows with MKL: must be set before sklearn is imported
os.environ.setdefault("OMP_NUM_THREADS", "1")

from pathlib import Path  # noqa: E402

import geopandas as gpd
import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import xarray as xr
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch
from rasterio.features import shapes
from rasterio.transform import from_origin
from scipy.ndimage import uniform_filter
from shapely.geometry import shape
from sklearn.cluster import KMeans

matplotlib.use("Agg")  # only save figures to files: no GUI backend (avoids loading Qt)

INDICES = Path("data/processed/indices_2026.nc")
FIELDS = Path("data/fields.gpkg")
ZONES = Path("results/zones.gpkg")
FIGURE = Path("results/zones_map.png")

INDEX = "CIre"                         # does not saturate like NDVI (see #9)
PERIOD = ("2026-04-15", "2026-06-15")  # main growth phase before senescence
N_ZONES = 3
ZONE_NAMES = {1: "low", 2: "medium", 3: "high"}
ZONE_COLOURS = ["#d7191c", "#fdae61", "#1a9641"]

cube = xr.open_dataset(INDICES)
fields = gpd.read_file(FIELDS)
index = cube[INDEX].sel(time=slice(*PERIOD))
field_raster = cube["field_raster"].values
field_ids = cube["field_id"].values

zones = np.zeros(field_raster.shape, dtype="uint8")
vigour = np.full(field_raster.shape, np.nan)
stability = np.full(field_raster.shape, np.nan)
n_dates = {}

# 1. Vigour score and k-means zones per field
for number, field_id in enumerate(field_ids, start=1):
    in_field = field_raster == number
    usable = cube["usable"].sel(field_id=field_id, time=index.time).values
    values = index.isel(time=usable).values[:, in_field]  # dates x pixels
    n_dates[field_id] = values.shape[0]

    # z-score of each pixel relative to its field, per date
    median = np.nanmedian(values, axis=1, keepdims=True)
    spread = np.nanstd(values, axis=1, keepdims=True)
    z = (values - median) / spread
    field_vigour = np.nanmean(z, axis=0)    # repeatedly weaker (< 0) or stronger (> 0)
    field_stability = np.nanstd(z, axis=0)  # low = similar behaviour on all dates

    # k-means on the vigour score; clusters are sorted from low to high vigour
    valid = ~np.isnan(field_vigour)
    kmeans = KMeans(n_clusters=N_ZONES, n_init=10, random_state=0)
    labels = kmeans.fit_predict(field_vigour[valid].reshape(-1, 1))
    rank = np.empty(N_ZONES, dtype="uint8")
    rank[np.argsort(kmeans.cluster_centers_.ravel())] = np.arange(1, N_ZONES + 1)
    field_zones = np.zeros(int(in_field.sum()), dtype="uint8")
    field_zones[valid] = rank[labels]

    zones[in_field] = field_zones
    vigour[in_field] = field_vigour
    stability[in_field] = field_stability

# 2. 3 x 3 majority filter: each pixel takes the most frequent zone around it
counts = np.stack([
    uniform_filter((zones == zone).astype(float), size=3, mode="constant")
    for zone in range(1, N_ZONES + 1)
])
zones = np.where(zones > 0, counts.argmax(axis=0) + 1, 0).astype("uint8")

# 3. Polygons per field and zone (code = field number * 10 + zone)
resolution = float(cube.x[1] - cube.x[0])
transform = from_origin(
    float(cube.x[0]) - resolution / 2, float(cube.y[0]) + resolution / 2, resolution, resolution
)
codes = np.where(zones > 0, field_raster.astype("int32") * 10 + zones, 0).astype("int32")
polygons = gpd.GeoDataFrame(
    [{"code": int(value), "geometry": shape(geometry)}
     for geometry, value in shapes(codes, mask=codes > 0, transform=transform)],
    crs=fields.crs,
)
polygons["field_id"] = field_ids[polygons["code"] // 10 - 1]
polygons["zone"] = polygons["code"] % 10
zone_polygons = polygons.drop(columns="code").dissolve(by=["field_id", "zone"], as_index=False)

# 4. Statistics per field and zone
rows = []
for number, field_id in enumerate(field_ids, start=1):
    in_field = field_raster == number
    for zone in range(1, N_ZONES + 1):
        selected = in_field & (zones == zone)
        rows.append({
            "field_id": field_id,
            "zone": zone,
            "zone_name": ZONE_NAMES[zone],
            "area_ha": round(selected.sum() * resolution**2 / 10_000, 2),
            "share_pct": round(100 * selected.sum() / (in_field & (zones > 0)).sum(), 1),
            "mean_vigour": round(float(np.nanmean(vigour[selected])), 2),
            "mean_stability": round(float(np.nanmean(stability[selected])), 2),
            "n_dates": n_dates[field_id],
        })
stats = pd.DataFrame(rows)
zone_polygons = zone_polygons.merge(stats, on=["field_id", "zone"])

ZONES.parent.mkdir(parents=True, exist_ok=True)
zone_polygons.to_file(ZONES, layer="zones", driver="GPKG")

# 5. Map: one column per field, vigour score (top) and zones (bottom)
extent = [float(cube.x.min()) - resolution / 2, float(cube.x.max()) + resolution / 2,
          float(cube.y.min()) - resolution / 2, float(cube.y.max()) + resolution / 2]
fig, axes = plt.subplots(2, len(fields), figsize=(3.2 * len(fields), 7), layout="constrained",
                         squeeze=False)
for column, (_, field) in enumerate(fields.iterrows()):
    top, bottom = axes[0, column], axes[1, column]
    in_field = field_raster == column + 1  # show only this field, not its neighbours
    image = top.imshow(np.where(in_field, vigour, np.nan), extent=extent,
                       cmap="RdYlGn", vmin=-1.5, vmax=1.5)
    bottom.imshow(np.where(in_field & (zones > 0), zones, np.nan), extent=extent,
                  cmap=ListedColormap(ZONE_COLOURS), vmin=0.5, vmax=N_ZONES + 0.5)
    top.set_title(f"{field['field_id']} ({field['area_ha']:.1f} ha)")
    xmin, ymin, xmax, ymax = field.geometry.bounds
    for ax in (top, bottom):
        gpd.GeoSeries([field.geometry.boundary], crs=fields.crs).plot(ax=ax, color="black", linewidth=0.8)
        ax.set_xlim(xmin - 20, xmax + 20)
        ax.set_ylim(ymin - 20, ymax + 20)
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_xlabel("")
        ax.set_ylabel("")
        for spine in ax.spines.values():
            spine.set_visible(False)

axes[0, 0].set_ylabel("Vigour score")
axes[1, 0].set_ylabel("Management zone")
fig.colorbar(image, ax=axes[0, :], shrink=0.8, label="Mean z-score of CIre")
fig.legend(handles=[Patch(color=c, label=n) for c, n in zip(ZONE_COLOURS, ZONE_NAMES.values())],
           title="Zone", loc="outside lower center", ncol=N_ZONES)
fig.suptitle(f"Winter wheat 2026: zones from {INDEX}, {PERIOD[0]} to {PERIOD[1]}")
fig.savefig(FIGURE, dpi=150)

print(stats.to_string(index=False))
print(f"\nSaved {ZONES} and {FIGURE}")