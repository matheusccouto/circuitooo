"""circuitooo: guess the Formula 1 circuit from a satellite photo."""

import html
import math
import random
import urllib.parse
import urllib.request
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import streamlit as st
import yaml

ROOT = Path(__file__).parent
START = date(2026, 12, 22)
ARROWS = "↑↗→↘↓↙←↖"


def load_catalog() -> list[dict]:
    return yaml.safe_load((ROOT / "data/circuits.yml").read_text(encoding="utf-8"))


def daily_circuit(catalog: list[dict], today: date) -> tuple[dict, int]:
    days = (today - START).days
    cycle, index = divmod(days, len(catalog))
    order = random.Random(cycle).sample(catalog, len(catalog))
    return order[index], days + 1


def distance_km(a: dict, b: dict) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, [a["lat"], a["lon"], b["lat"], b["lon"]])
    h = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    return 12742 * math.asin(math.sqrt(h))


def arrow(a: dict, b: dict) -> str:
    lat1, lon1, lat2, lon2 = map(math.radians, [a["lat"], a["lon"], b["lat"], b["lon"]])
    x = math.sin(lon2 - lon1) * math.cos(lat2)
    y = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(
        lon2 - lon1
    )
    return ARROWS[round(math.degrees(math.atan2(x, y)) / 45) % 8]


def feedback(guess: dict, answer: dict) -> str:
    if guess["id"] == answer["id"]:
        return "✅"
    km = f"{round(distance_km(guess, answer)):,}".replace(",", ".")
    return f"{arrow(guess, answer)} {km} km"


@st.cache_data(ttl=86400)
def eox_photo(lat: float, lon: float, radius: int, year: int) -> bytes:
    x = 6378137 * math.radians(lon)
    y = 6378137 * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))
    r = radius / math.cos(math.radians(lat))
    query = urllib.parse.urlencode(
        {
            "SERVICE": "WMS",
            "VERSION": "1.1.1",
            "REQUEST": "GetMap",
            "LAYERS": f"s2cloudless-{year}_3857",
            "STYLES": "",
            "SRS": "EPSG:3857",
            "BBOX": f"{x - r},{y - r},{x + r},{y + r}",
            "WIDTH": 800,
            "HEIGHT": 800,
            "FORMAT": "image/jpeg",
        }
    )
    request = urllib.request.Request(
        f"https://tiles.maps.eox.at/wms?{query}",
        headers={"User-Agent": "circuitooo (github.com/matheusccouto/circuitooo)"},
    )
    return urllib.request.urlopen(request, timeout=30).read()


def photo(circuit: dict) -> bytes:
    if "image" in circuit:
        return (ROOT / "data/img" / circuit["image"]).read_bytes()
    return eox_photo(
        circuit["lat"], circuit["lon"], circuit["radius"], circuit.get("eox_year", 2025)
    )


def main() -> None:
    st.set_page_config(page_title="circuitooo", page_icon="🏁")
    st.markdown(
        "<style>header, footer {visibility: hidden}"
        ".guesses {width: 100%; border-collapse: collapse; border: none !important}"
        ".guesses td {padding: .4rem 0; border: none !important;"
        "border-bottom: 1px solid rgba(128,128,128,.25) !important}"
        ".guesses td:last-child {text-align: right; white-space: nowrap}</style>",
        unsafe_allow_html=True,
    )
    catalog = load_catalog()
    today = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
    answer, edition = daily_circuit(catalog, today)
    by_id = {c["id"]: c for c in catalog}
    guesses = st.session_state.setdefault(f"guesses-{today}", [])
    finished = answer["id"] in guesses or len(guesses) == 5

    st.title("circuitooo")
    st.caption(f"#{edition} · Que circuito de F1 é esse?")
    st.image(photo(answer), width="stretch")

    if not finished:
        labels = {f"{c['name']}, {c['country']}": c["id"] for c in catalog}
        choice = st.selectbox(
            "Palpite", labels, index=None, placeholder="Digite pra filtrar…"
        )
        clicked = st.button(
            "Palpitar", disabled=choice is None or labels[choice] in guesses
        )
        if clicked and choice is not None:
            guesses.append(labels[choice])
            st.rerun()

    if guesses:
        rows = "".join(
            f"<tr><td>{html.escape(by_id[g]['name'])}</td>"
            f"<td>{feedback(by_id[g], answer)}</td></tr>"
            for g in guesses
        )
        st.markdown(f"<table class='guesses'>{rows}</table>", unsafe_allow_html=True)

    if finished:
        score = len(guesses) if answer["id"] in guesses else "X"
        lines = [feedback(by_id[g], answer) for g in guesses]
        st.header(answer["name"])
        st.caption(f"{answer['city']}, {answer['country']} · F1 em {answer['years']}")
        st.code(f"circuitooo #{edition} {score}/5\n" + "\n".join(lines))

    if "image" in answer:
        source = "Landsat (USGS/NASA)"
    else:
        year = answer.get("eox_year", 2025)
        source = (
            "[EOxCloudless](https://cloudless.eox.at) by EOX IT Services GmbH "
            f"(Contains modified Copernicus Sentinel data {year})"
        )
    st.caption(f"Foto: {source} · Dados: F1DB")


if __name__ == "__main__":
    main()
