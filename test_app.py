from datetime import date, timedelta
from pathlib import Path

from app import (
    START,
    arrow,
    daily_circuit,
    distance_km,
    esri_html,
    feedback,
    load_catalog,
    parse_saved,
    share_text,
    squares,
    zoom,
)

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


def test_zoom_frames_the_diameter():
    interlagos = BY_ID["interlagos"]
    assert 14 < zoom(interlagos) < 15
    assert zoom(BY_ID["pescara"]) < zoom(interlagos)
    for circuit in CATALOG:
        assert 10 < zoom(circuit) < 17


def test_esri_photo_is_locked():
    page = esri_html(BY_ID["interlagos"], "dummy")
    assert "interactive: false" in page
    assert "arcgis/imagery/standard?token=dummy" in page


def test_demolished_keep_local_image():
    local = {c["id"] for c in CATALOG if "image" in c}
    assert local == {"jacarepagua", "nivelles", "riverside"}


def test_share_text_is_colorful():
    answer = BY_ID["interlagos"]
    assert squares(answer, answer) == "🟩🟩🟩🟩🟩"
    text = share_text(3, ["jacarepagua", "interlagos"], BY_ID, answer)
    assert text.startswith("🏁 circuitooo #3 · 2/5")
    assert text.endswith("https://circuitooo.streamlit.app")
    assert "✅" in text


def test_saved_guesses_only_for_today():
    today = date(2026, 12, 24)
    assert parse_saved("2026-12-24:interlagos,monza", today, BY_ID) == [
        "interlagos",
        "monza",
    ]
    assert parse_saved("2026-12-23:interlagos", today, BY_ID) == []
    assert parse_saved("2026-12-24:nope", today, BY_ID) == []
    assert parse_saved(None, today, BY_ID) == []
