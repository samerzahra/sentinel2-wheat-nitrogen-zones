"""Select the largest winter wheat fields in the test area and save them as GeoPackage.

Field data: harmonized field data for Lower Saxony (Fields of the World),
based on data by ML/SLA Niedersachsen (DL-DE-BY-2.0).
"""
from pathlib import Path

import duckdb
import geopandas as gpd

YEAR = 2026  # pinned edition, matches the Sentinel-2 season (see #3)
URL = f"https://data.source.coop/ftw/harmonized-field-data/de_nds/year={YEAR}/de_nds-{YEAR}.parquet"

CROP_CODE = "115"  # winter soft wheat
N_FIELDS = 5

# Test area from #1 (west of Braunschweig) in EPSG:25832 (ETRS89 / UTM zone 32N)
XMIN, YMIN, XMAX, YMAX = 588_000, 5_795_000, 593_000, 5_800_000

OUTPUT = Path("data/fields.gpkg")

query = f"""
    SELECT flik,
           subfield_id,
           "crop:code"    AS crop_code,
           "hcat:name_en" AS crop_name,
           "metrics:area" AS area_m2,
           geometry
    FROM read_parquet('{URL}')
    WHERE "crop:code" = '{CROP_CODE}'
      AND bbox.xmin >= {XMIN} AND bbox.xmax <= {XMAX}
      AND bbox.ymin >= {YMIN} AND bbox.ymax <= {YMAX}
    ORDER BY "metrics:area" DESC
    LIMIT {N_FIELDS}
"""
df = duckdb.sql(query).df()

# DuckDB returns the geometries as WKB bytes: convert them to shapely geometries
fields = gpd.GeoDataFrame(
    df.drop(columns="geometry"),
    geometry=gpd.GeoSeries.from_wkb(df["geometry"].map(bytes)),
    crs="EPSG:25832",
)
fields.insert(0, "field_id", [f"WW{i:02d}" for i in range(1, len(fields) + 1)])
fields["area_ha"] = (fields.pop("area_m2") / 10_000).round(2)
fields["year"] = YEAR
fields["source"] = "FTW de_nds, (c) ML/SLA Niedersachsen, DL-DE-BY-2.0"

OUTPUT.parent.mkdir(exist_ok=True)
fields.to_file(OUTPUT, layer="fields", driver="GPKG")

print(fields.drop(columns=["geometry", "source"]).to_string(index=False))
print(f"\nSaved {len(fields)} fields to {OUTPUT}")