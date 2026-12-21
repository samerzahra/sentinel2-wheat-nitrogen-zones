"""Check that open Sentinel-2 L2A scenes can be found via the Earth Search STAC API."""
from pystac_client import Client

STAC_URL = "https://earth-search.aws.element84.com/v1"
BBOX = [10.30, 52.30, 10.36, 52.34]  # test area west of Braunschweig (lon/lat)
DATES = "2026-03-01/2026-07-31"      # main growing season of winter wheat

# Open the STAC catalog and search for Sentinel-2 L2A scenes
catalog = Client.open(STAC_URL)
search = catalog.search(
    collections=["sentinel-2-l2a"],
    bbox=BBOX,
    datetime=DATES,
    query={"eo:cloud_cover": {"lt": 60}},  # skip scenes with 60 % or more cloud cover
)
items = list(search.items())

print(f"Found {len(items)} scenes with < 60 % cloud cover")
if not items:
    raise SystemExit("No scenes found - check bbox, dates or network connection.")

for item in items:
    print(item.id, item.datetime.date(), f"{item.properties['eo:cloud_cover']:.0f} % clouds")

print("\nAvailable bands:", list(items[0].assets))