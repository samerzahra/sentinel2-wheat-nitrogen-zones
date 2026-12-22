"""Load a Sentinel-2 L2A time series for the study fields and save it as NetCDF.

The result has one time step per acquisition date: duplicates from the two
overlapping tiles (32UNC, 32UND) and from several processing versions are merged.
"""
from pathlib import Path

import geopandas as gpd
import odc.stac
from pystac_client import Client

STAC_URL = "https://earth-search.aws.element84.com/v1"
COLLECTION = "sentinel-2-l2a"
DATES = "2026-03-01/2026-07-31"
MAX_CLOUD = 60  # tile-level cloud cover in %, only a loose pre-filter
BANDS = ["red", "nir", "rededge1", "rededge2", "rededge3", "scl"]

FIELDS = Path("data/fields.gpkg")
OUTPUT = Path("data/raw/s2_l2a_2026.nc")


def keep_latest_processing(items):
    """Keep only the latest processing version per tile and day.

    Item IDs look like S2B_32UNC_20260624_1_L2A: the number before "L2A"
    counts the processing versions of the same tile and day.
    """
    latest = {}
    for item in items:
        _, tile, day, version, _ = item.id.split("_")
        key = (tile, day)
        if key not in latest or int(version) > int(latest[key].id.split("_")[3]):
            latest[key] = item
    return list(latest.values())


# Search area: bounding box of the study fields in lon/lat
fields = gpd.read_file(FIELDS)
bbox = fields.to_crs("EPSG:4326").total_bounds.tolist()

catalog = Client.open(STAC_URL)
search = catalog.search(
    collections=[COLLECTION],
    bbox=bbox,
    datetime=DATES,
    query={"eo:cloud_cover": {"lt": MAX_CLOUD}},
)
items = list(search.items())
unique_items = keep_latest_processing(items)
print(f"Found {len(items)} scenes, {len(unique_items)} after removing older processing versions")

# Load all bands on the 10 m grid of the fields (EPSG:25832).
# groupby="solar_day" merges the two tiles of the same acquisition into one time step.
# The 20 m red-edge bands are resampled bilinearly; the SCL classes must stay
# unchanged, so they use nearest neighbour.
print("Loading data, this can take a few minutes ...")
odc.stac.configure_rio(cloud_defaults=True)
cube = odc.stac.load(
    unique_items,
    bands=BANDS,
    bbox=bbox,
    crs="EPSG:25832",
    resolution=10,
    groupby="solar_day",
    resampling={"*": "bilinear", "scl": "nearest"},
)

# Keep scale and offset as listed in the STAC metadata. Note: Earth Search pixel values
# already include the offset, so only the scale is applied later (see #9).
# Own attribute names, so xarray does not apply them automatically when reading the file.
for band in BANDS:
    raster = unique_items[0].assets[band].extra_fields.get("raster:bands", [{}])[0]
    cube[band].attrs["reflectance_scale"] = raster.get("scale", 1.0)
    cube[band].attrs["reflectance_offset"] = raster.get("offset", 0.0)

OUTPUT.parent.mkdir(parents=True, exist_ok=True)
cube.to_netcdf(OUTPUT)

print(f"\nTime steps: {cube.sizes['time']} | grid: {cube.sizes['y']} x {cube.sizes['x']} pixels")
print("Dates:", ", ".join(str(t)[:10] for t in cube.time.values))
print("Bands:", list(cube.data_vars))
print("Scale/offset (red):", cube["red"].attrs["reflectance_scale"], cube["red"].attrs["reflectance_offset"])
print(f"Saved to {OUTPUT} ({OUTPUT.stat().st_size / 1e6:.1f} MB)")