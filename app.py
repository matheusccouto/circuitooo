"""circuitooo: guess the Formula 1 circuit from a satellite photo."""

import html
import json
import math
import random
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import streamlit as st
import streamlit.components.v1 as components
import yaml

ROOT = Path(__file__).parent
START = date(2026, 12, 22)
ARROWS = "↑↗→↘↓↙←↖"
ESRI_STYLE = (
    "https://basemapstyles-api.arcgis.com/arcgis/rest/services/styles/v2/"
    "styles/arcgis/imagery/standard?token="
)
PHOTO_PX = 480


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


def zoom(circuit: dict) -> float:
    meters_per_pixel = 2 * circuit["radius"] / PHOTO_PX
    return math.log2(
        78271.51696 * math.cos(math.radians(circuit["lat"])) / meters_per_pixel
    )


def esri_html(circuit: dict, key: str) -> str:
    config = json.dumps(
        {
            "style": ESRI_STYLE + key,
            "center": [circuit["lon"], circuit["lat"]],
            "zoom": zoom(circuit),
        }
    )
    return f"""
<link href="https://unpkg.com/maplibre-gl@5.14.0/dist/maplibre-gl.css" rel="stylesheet">
<style>
.maplibregl-ctrl-attrib {{
  background: rgba(255, 255, 255, .65);
  font-size: 9px;
  line-height: 1.3;
  padding: 1px 5px;
}}
</style>
<div id="photo" style="height:{PHOTO_PX}px"></div>
<script src="https://unpkg.com/maplibre-gl@5.14.0/dist/maplibre-gl.js"></script>
<script>
new maplibregl.Map({{container: "photo", interactive: false, ...{config}}});
</script>
"""


def show_photo(circuit: dict) -> None:
    if "image" in circuit:
        st.image((ROOT / "data/img" / circuit["image"]).read_bytes(), width="stretch")
        return
    components.html(esri_html(circuit, st.secrets["ESRI_API_KEY"]), height=PHOTO_PX)


def main() -> None:
    st.set_page_config(page_title="circuitooo", page_icon="🏁")
    style = "<style>header, footer {visibility: hidden}</style>"
    st.markdown(style, unsafe_allow_html=True)
    catalog = load_catalog()
    today = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
    answer, edition = daily_circuit(catalog, today)
    by_id = {c["id"]: c for c in catalog}
    guesses = st.session_state.setdefault(f"guesses-{today}", [])
    finished = answer["id"] in guesses or len(guesses) == 5

    st.title("circuitooo")
    st.caption(f"#{edition} · Que circuito de F1 é esse?")
    show_photo(answer)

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
        row = (
            "display:flex;justify-content:space-between;padding:.4rem 0;"
            "border-bottom:1px solid rgba(128,128,128,.25)"
        )
        rows = "".join(
            f"<div style='{row}'><span>{html.escape(by_id[g]['name'])}</span>"
            f"<span>{feedback(by_id[g], answer)}</span></div>"
            for g in guesses
        )
        st.markdown(rows, unsafe_allow_html=True)

    if finished:
        score = len(guesses) if answer["id"] in guesses else "X"
        lines = [feedback(by_id[g], answer) for g in guesses]
        st.header(answer["name"])
        st.caption(f"{answer['city']}, {answer['country']} · F1 em {answer['years']}")
        st.code(f"circuitooo #{edition} {score}/5\n" + "\n".join(lines))

    if "image" in answer:
        source = "Landsat (USGS/NASA)"
    else:
        source = "Powered by [Esri](https://www.esri.com)"
    st.caption(f"Foto: {source} · Dados: F1DB")


if __name__ == "__main__":
    main()
