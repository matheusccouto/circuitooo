from datetime import timedelta
from pathlib import Path

from app import START, arrow, daily_circuit, distance_km, feedback, load_catalog

CATALOG = load_catalog()
BY_ID = {c["id"]: c for c in CATALOG}


def test_catalog_is_valid():
    assert len(CATALOG) == 77
    assert len(BY_ID) == 77
    assert len({c["name"] for c in CATALOG}) == 77
    for circuit in CATALOG:
        assert -90 <= circuit["lat"] <= 90
        assert -180 <= circuit["lon"] <= 180
        assert 500 <= circuit["radius"] <= 6000
        assert circuit["city"]
        assert circuit["country"]
        assert circuit["years"]
        if "image" in circuit:
            assert (Path("data/img") / circuit["image"]).exists()


def test_daily_cycle_never_repeats():
    days = [
        daily_circuit(CATALOG, START + timedelta(days=i))[0]["id"] for i in range(77)
    ]
    assert len(set(days)) == 77
    assert daily_circuit(CATALOG, START)[1] == 1


def test_distance_and_direction():
    interlagos, jacarepagua = BY_ID["interlagos"], BY_ID["jacarepagua"]
    assert 300 < distance_km(interlagos, jacarepagua) < 400
    assert arrow(interlagos, jacarepagua) == "→"
    assert feedback(interlagos, interlagos) == "✅"
    assert feedback(interlagos, jacarepagua).endswith(" km")
