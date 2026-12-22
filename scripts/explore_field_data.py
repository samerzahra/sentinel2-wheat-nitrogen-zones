"""Explore the harmonized field data for Lower Saxony (Fields of the World).

Answers three questions before selecting fields:
1. Which columns and which coordinate reference system does the data use?
2. Which years (editions) are available?
3. Which crops grow in the test area west of Braunschweig?
"""
import json

import duckdb

URL = "https://data.source.coop/ftw/harmonized-field-data/de_nds/latest/de_nds.parquet"
ALL_YEARS = "s3://ftw/harmonized-field-data/de_nds/year=*/*.parquet"

# Test area from #1 (west of Braunschweig) in EPSG:25832 (ETRS89 / UTM zone 32N)
XMIN, YMIN, XMAX, YMAX = 588_000, 5_795_000, 593_000, 5_800_000

con = duckdb.connect()

# 1. Columns and coordinate reference system
print("Columns:")
for name, dtype, *_ in con.sql(f"DESCRIBE SELECT * FROM read_parquet('{URL}')").fetchall():
    print(f"  {name}: {dtype[:40]}")

for key, value in con.sql(f"SELECT key, value FROM parquet_kv_metadata('{URL}')").fetchall():
    if key.decode() == "geo":
        geo = json.loads(value.decode())
        column = geo["primary_column"]
        crs = geo["columns"][column].get("crs", "not stated (GeoParquet default: WGS 84)")
        crs_name = crs.get("name", crs) if isinstance(crs, dict) else crs
        print(f"\nGeometry column: {column} | CRS: {crs_name}")

n_fields = con.sql(f"SELECT COUNT(*) FROM read_parquet('{URL}')").fetchall()[0][0]
print(f"Fields in latest edition: {n_fields:,}")

# 2. Available years (each edition is stored in a folder named year=YYYY)
try:
    con.sql("SET s3_endpoint = 'data.source.coop'")
    con.sql("SET s3_url_style = 'path'")
    files = con.sql(f"SELECT file FROM glob('{ALL_YEARS}')").fetchall()
    print("\nAvailable editions:")
    for (file,) in files:
        print(f"  {file}")
except duckdb.Error as error:
    print(f"\nCould not list editions: {error}")

# 3. Crops in the test area, filtered on the bounding box of each field
print("\nMain crops in the test area:")
print(con.sql(f"""
    SELECT "crop:code",
           COUNT(*) AS n_fields,
           ROUND(SUM("metrics:area") / 10000, 1) AS area_ha
    FROM read_parquet('{URL}')
    WHERE bbox.xmin >= {XMIN} AND bbox.xmax <= {XMAX}
      AND bbox.ymin >= {YMIN} AND bbox.ymax <= {YMAX}
    GROUP BY "crop:code"
    ORDER BY area_ha DESC
    LIMIT 15
"""))