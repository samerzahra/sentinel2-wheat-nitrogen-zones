"""Create sampling points for a field validation campaign.

1. Stratified random points: a fixed number per field and management zone.
2. Transect: points every 10 m across WW05, perpendicular to the stripes
   (stripes run north-south, see #11), to test the fertiliser spreading hypothesis.

Input:  results/zones.gpkg (from make_zones.py), data/fields.gpkg
Output: results/sampling_points.gpkg (EPSG:25832)
        results/sampling_points.csv (lat/lon in WGS 84 for GPS apps)
"""
from pathlib import Path

import geopandas as gpd
import numpy as np
from shapely.geometry import LineString, Point

ZONES = Path("results/zones.gpkg")
FIELDS = Path("data/fields.gpkg")
POINTS_GPKG = Path("results/sampling_points.gpkg")
POINTS_CSV = Path("results/sampling_points.csv")

POINTS_PER_ZONE = 3
# Distance of points from the zone border: 20 m avoids mixed pixels at zone borders.
# Narrow zones (e.g. headland strips) fall back to 10 m, which is one pixel.
INNER_DISTANCES_M = (20, 10)
MIN_SPACING_M = 30     # minimum distance between points of the same zone
MAX_TRIES = 10_000
SEED = 42              # fixed seed: the same points on every run

TRANSECT_FIELD = "WW05"
TRANSECT_SPACING_M = 10  # one point per Sentinel-2 pixel

rng = np.random.default_rng(SEED)


def random_points(area, n):
    """Draw up to n random points inside an area, keeping a minimum spacing."""
    xmin, ymin, xmax, ymax = area.bounds
    points = []
    for _ in range(MAX_TRIES):
        if len(points) == n:
            break
        candidate = Point(rng.uniform(xmin, xmax), rng.uniform(ymin, ymax))
        if area.contains(candidate) and all(candidate.distance(p) >= MIN_SPACING_M for p in points):
            points.append(candidate)
    return points


zones = gpd.read_file(ZONES).sort_values(["field_id", "zone"])
fields = gpd.read_file(FIELDS)
rows = []

# 1. Stratified random points per field and zone
for _, zone in zones.iterrows():
    for distance in INNER_DISTANCES_M:
        core = zone.geometry.buffer(-distance)
        points = random_points(core, POINTS_PER_ZONE) if not core.is_empty else []
        if len(points) == POINTS_PER_ZONE:
            break
    if len(points) < POINTS_PER_ZONE:
        print(f"Note: {zone.field_id} {zone.zone_name} zone gets only {len(points)} of "
              f"{POINTS_PER_ZONE} points (zone too small or too narrow)")
    elif distance != INNER_DISTANCES_M[0]:
        print(f"Note: {zone.field_id} {zone.zone_name} zone is narrow: points are only "
              f"{distance} m inside the zone")
    for number, point in enumerate(points, start=1):
        rows.append({
            "point_id": f"{zone.field_id}-{zone.zone_name[0].upper()}{number}",
            "field_id": zone.field_id,
            "type": "zone",
            "zone_name": zone.zone_name,
            "distance_inside_zone_m": distance,
            "geometry": point,
        })

# 2. West-east transect through the centre of the transect field
field = fields.loc[fields["field_id"] == TRANSECT_FIELD, "geometry"].iloc[0]
inner = field.buffer(-INNER_DISTANCES_M[0])
xmin, _, xmax, _ = inner.bounds
centre_y = inner.centroid.y
transect = LineString([(xmin, centre_y), (xmax, centre_y)]).intersection(inner)
distances = np.arange(0, transect.length, TRANSECT_SPACING_M)
for number, distance in enumerate(distances, start=1):
    rows.append({
        "point_id": f"{TRANSECT_FIELD}-T{number:02d}",
        "field_id": TRANSECT_FIELD,
        "type": "transect",
        "zone_name": None,
        "geometry": transect.interpolate(distance),
    })

points = gpd.GeoDataFrame(rows, crs=zones.crs)

# Zone of each transect point, from the zone polygons
# ("intersects" also catches points on a zone border; then the first zone is kept)
joined = gpd.sjoin(points[points["type"] == "transect"], zones[["zone_name", "geometry"]],
                   how="left", predicate="intersects")
joined = joined[~joined.index.duplicated(keep="first")]
points.loc[joined.index, "zone_name"] = joined["zone_name_right"]

POINTS_GPKG.parent.mkdir(parents=True, exist_ok=True)
points.to_file(POINTS_GPKG, layer="sampling_points", driver="GPKG")

# CSV with WGS 84 coordinates for GPS apps
wgs84 = points.to_crs("EPSG:4326")
table = wgs84.drop(columns="geometry")
table["lat"] = wgs84.geometry.y.round(6)
table["lon"] = wgs84.geometry.x.round(6)
table.to_csv(POINTS_CSV, index=False)

print(points.groupby(["field_id", "type"]).size().unstack(fill_value=0).to_string())
print(f"\nSaved {len(points)} points to {POINTS_GPKG} and {POINTS_CSV}")