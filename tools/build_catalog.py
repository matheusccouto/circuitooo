"""Build data/circuits.yml from F1DB (CC BY 4.0) and jschoubben/f1-circuits (MIT).

Center and radius come from the bounding box of the latest F1 layout outline.
Overrides below cover outlines that are missing, empty or wrong in the source;
their coordinates come from OpenStreetMap bounding boxes or the F1DB point.
"""

import csv
import io
import json
import math
import re
import subprocess
import tarfile
import tempfile
import urllib.request
from collections import defaultdict
from pathlib import Path
from typing import Any

import yaml

F1DB_URL = "https://github.com/f1db/f1db/releases/download/v2026.23.0/f1db-csv.tgz"
GEOJSON_REPO = "https://git.novox.be/jschoubben/f1-circuits.git"
ROOT = Path(__file__).parent.parent

ALIASES = {
    "aida": "okayama",
    "austin": "americas",
    "brands-hatch": "brands_hatch",
    "buenos-aires": "galvez",
    "bugatti": "lemans",
    "clermont-ferrand": "charade",
    "east-london": "george",
    "las-vegas": "vegas",
    "long-beach": "long_beach",
    "lusail": "losail",
    "magny-cours": "magny_cours",
    "marina-bay": "marina_bay",
    "melbourne": "albert_park",
    "mexico-city": "rodriguez",
    "mont-tremblant": "tremblant",
    "montreal": "villeneuve",
    "paul-ricard": "ricard",
    "porto": "boavista",
    "rouen": "essarts",
    "sirius": "sochi",
    "spa-francorchamps": "spa",
    "spielberg": "red_bull_ring",
    "watkins-glen": "watkins_glen",
    "yas-marina": "yas_marina",
}
NAMES = {
    "austin": "Circuit of the Americas",
    "interlagos": "Interlagos",
    "jacarepagua": "Jacarepaguá",
    "sirius": "Sochi Autodrom",
}
CITIES = {
    "berlin": "Berlim", "bern": "Berna",
    "istanbul": "Istambul",
    "lisbon": "Lisboa",
    "mexico city": "Cidade do México",
    "monte carlo": "Monte Carlo",
    "sirius": "Sochi",
}
COUNTRIES = {
    "argentina": "Argentina",
    "australia": "Austrália",
    "austria": "Áustria",
    "azerbaijan": "Azerbaijão",
    "bahrain": "Bahrein",
    "belgium": "Bélgica",
    "brazil": "Brasil",
    "canada": "Canadá",
    "china": "China",
    "france": "França",
    "germany": "Alemanha",
    "hungary": "Hungria",
    "india": "Índia",
    "italy": "Itália",
    "japan": "Japão",
    "malaysia": "Malásia",
    "mexico": "México",
    "monaco": "Mônaco",
    "morocco": "Marrocos",
    "netherlands": "Holanda",
    "portugal": "Portugal",
    "qatar": "Catar",
    "russia": "Rússia",
    "saudi-arabia": "Arábia Saudita",
    "singapore": "Singapura",
    "south-africa": "África do Sul",
    "south-korea": "Coreia do Sul",
    "spain": "Espanha",
    "sweden": "Suécia",
    "switzerland": "Suíça",
    "turkey": "Turquia",
    "united-arab-emirates": "Emirados Árabes Unidos",
    "united-kingdom": "Reino Unido",
    "united-states-of-america": "Estados Unidos",
}
# id: (lat, lon, radius_m). Caesars Palace is cut: demolished, and the
# pre-demolition Landsat image is indiscernible at 30 m/px.
OVERRIDES = {
    "buddh": (28.3492, 77.5350, 1280),
    "donington": (52.8298, -1.3796, 900),
    "east-london": (-33.0491, 27.8758, 870),
    "mont-tremblant": (46.1875, -74.6105, 1110),
    "yeongam": (34.7349, 126.4127, 1640),
}
IMAGES = {  # pre-generated Landsat, demolished circuits
    "jacarepagua": "jacarepagua.jpg",
    "nivelles": "nivelles.jpg",
    "riverside": "riverside.jpg",
}
EOX_YEARS = {"sirius": 2021}  # layout shortened after F1 left
CUT = {"caesars-palace"}


def download_f1db(tmp: Path) -> Path:
    data = urllib.request.urlopen(F1DB_URL, timeout=60).read()
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        tar.extractall(tmp, filter="data")
    return tmp / "package" / "data"


def outlines(tmp: Path) -> dict:
    subprocess.run(
        ["git", "clone", "-q", "--depth", "1", GEOJSON_REPO, str(tmp / "geo")],
        check=True,
    )
    index = json.loads((tmp / "geo/circuits/circuits.json").read_text())
    found = {}
    for country, cv in index.items():
        for locality, lv in cv["localities"].items():
            for slug, circuit in lv["circuits"].items():
                path = tmp / "geo/circuits" / country / locality / slug
                found[circuit["ergastId"]] = (path, circuit["layouts"])
    return found


def latest_layout(layouts: dict) -> str:
    def end(key: str) -> tuple[int, int]:
        years = [int(y) for y in re.findall(r"\d{4}", key)]
        return (9999 if key.endswith("-") else years[-1], years[0])

    return max(layouts, key=end)


def framing(path: Path, layouts: dict) -> tuple[float, float, int]:
    geojson = json.loads((path / f"{latest_layout(layouts)}.geo.json").read_text())
    coords = geojson["features"][0]["geometry"]["coordinates"]
    lats = [c[1] for c in coords]
    lons = [c[0] for c in coords]
    lat, lon = (min(lats) + max(lats)) / 2, (min(lons) + max(lons)) / 2
    width = (max(lons) - min(lons)) * 111320 * math.cos(math.radians(lat))
    height = (max(lats) - min(lats)) * 110574
    radius = max(650, round(max(width, height) / 2 * 1.35, -1))
    return round(lat, 5), round(lon, 5), int(radius)


def year_ranges(years: list[int]) -> str:
    ranges = []
    start = prev = years[0]
    for year in years[1:]:
        if year != prev + 1:
            ranges.append(str(start) if start == prev else f"{start}–{prev}")
            start = year
        prev = year
    ranges.append(str(start) if start == prev else f"{start}–{prev}")
    return ", ".join(ranges)


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp_name:
        tmp = Path(tmp_name)
        f1db = download_f1db(tmp)
        geo = outlines(tmp)
        circuits = list(csv.DictReader((f1db / "f1db-circuits.csv").open()))
        years = defaultdict(set)
        for race in csv.DictReader((f1db / "f1db-races.csv").open()):
            years[race["circuitId"]].add(int(race["year"]))

        catalog: list[dict[str, Any]] = []
        for circuit in circuits:
            cid = circuit["id"]
            if cid in CUT:
                continue
            if cid in OVERRIDES:
                lat, lon, radius = OVERRIDES[cid]
            else:
                lat, lon, radius = framing(*geo[ALIASES.get(cid, cid)])
            entry = {
                "id": cid,
                "name": NAMES.get(cid, circuit["name"]),
                "city": CITIES.get(circuit["placeName"].lower(), circuit["placeName"]),
                "country": COUNTRIES[circuit["countryId"]],
                "years": year_ranges(sorted(years[cid])),
                "lat": lat,
                "lon": lon,
                "radius": radius,
            }
            if cid in IMAGES:
                entry["image"] = IMAGES[cid]
            if cid in EOX_YEARS:
                entry["eox_year"] = EOX_YEARS[cid]
            catalog.append(entry)

    catalog.sort(key=lambda c: c["name"].casefold())
    header = "# Generated by tools/build_catalog.py. Sources: F1DB (CC BY 4.0),\n"
    header += "# jschoubben/f1-circuits outlines (MIT), OpenStreetMap overrides.\n"
    text = yaml.safe_dump(catalog, allow_unicode=True, sort_keys=False)
    (ROOT / "data/circuits.yml").write_text(header + text, encoding="utf-8")
    print(f"{len(catalog)} circuits")


if __name__ == "__main__":
    main()
