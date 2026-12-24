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
            "attributionControl": False,
        }
    )
    return f"""
<link href="https://unpkg.com/maplibre-gl@5.14.0/dist/maplibre-gl.css" rel="stylesheet">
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


def squares(guess: dict, answer: dict) -> str:
    proximity = max(0, 100 - distance_km(guess, answer) / 200)
    green, yellow = divmod(int(proximity // 10), 2)
    return "🟩" * green + "🟨" * yellow + "⬛" * (5 - green - yellow)


def share_text(edition: int, guesses: list[str], by_id: dict, answer: dict) -> str:
    score = len(guesses) if answer["id"] in guesses else "X"
    rows = [
        f"{squares(by_id[g], answer)} {feedback(by_id[g], answer)}" for g in guesses
    ]
    header = f"🏁 circuitooo #{edition} · {score}/5"
    return "\n".join([header, *rows, "https://circuitooo.streamlit.app"])


def share_button(text: str) -> None:
    components.html(
        f"""
<button id="share" style="width:100%;padding:.6rem;font-size:1rem;
border:1px solid rgba(128,128,128,.4);border-radius:.5rem;
background:transparent;cursor:pointer">Compartilhar 📋</button>
<script>
const text = {json.dumps(text)};
document.getElementById("share").onclick = async (event) => {{
  if (navigator.share) {{ await navigator.share({{text}}); return; }}
  await navigator.clipboard.writeText(text);
  event.target.textContent = "Copiado! ✅";
}};
</script>
""",
        height=52,
    )


def parse_saved(value: str | None, today: date, by_id: dict) -> list[str]:
    if not value:
        return []
    day, _, ids = value.partition(":")
    if day != today.isoformat():
        return []
    return [i for i in ids.split(",") if i in by_id][:5]


def persist(today: date, guesses: list[str]) -> None:
    value = f"{today.isoformat()}:{','.join(guesses)}"
    st.query_params["g"] = value
    components.html(
        f"<script>document.cookie = 'circuitooo={value}; max-age=172800; "
        f"path=/; domain=.streamlit.app; SameSite=Lax'; "
        f"localStorage.setItem('circuitooo', '{value}')</script>",
        height=0,
    )


def restore(today: date, by_id: dict) -> list[str]:
    saved = parse_saved(st.query_params.get("g"), today, by_id)
    if saved:
        return saved
    return parse_saved(st.context.cookies.get("circuitooo"), today, by_id)


def main() -> None:
    st.set_page_config(page_title="circuitooo", page_icon="🏁")
    style = "<style>header, footer {visibility: hidden}</style>"
    st.markdown(style, unsafe_allow_html=True)
    catalog = load_catalog()
    today = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
    answer, edition = daily_circuit(catalog, today)
    by_id = {c["id"]: c for c in catalog}
    saved = restore(today, by_id)
    guesses = st.session_state.setdefault(f"guesses-{today}", saved)
    if guesses:
        persist(today, guesses)
    else:
        components.html(
            f"""<script>
const saved = localStorage.getItem('circuitooo');
const url = new URL(window.parent.location.href);
if (saved && saved.startsWith('{today.isoformat()}:') && !url.searchParams.has('g')) {{
  url.searchParams.set('g', saved);
  window.parent.location.replace(url);
}}
</script>""",
            height=0,
        )
    finished = answer["id"] in guesses or len(guesses) == 5

    st.title("circuitooo")
    st.caption(f"#{edition} · Que circuito de F1 é esse?")
    show_photo(answer)

    if not finished:
        labels = {f"{c['name']}, {c['country']}": c["id"] for c in catalog}
        choice = st.selectbox(
            "Palpite", labels, index=None, placeholder="Digite pra filtrar…"
        )

        def guess() -> None:
            if choice is not None and labels[choice] not in guesses:
                guesses.append(labels[choice])

        st.button(
            "Palpitar",
            disabled=choice is None or labels[choice] in guesses,
            on_click=guess,
        )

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
        st.header(answer["name"])
        st.caption(f"{answer['city']}, {answer['country']} · F1 em {answer['years']}")
        share_button(share_text(edition, guesses, by_id, answer))

    if "image" in answer:
        st.caption("Foto: Landsat (USGS/NASA)")
    else:
        st.caption("Powered by [Esri](https://www.esri.com)")
        with st.expander("Fontes"):
            st.caption(
                "Sources: Esri, Vantor, GeoEye, Earthstar Geographics, "
                "CNES/Airbus DS, USDA, USGS, AeroGRID, IGN, and the GIS "
                "User Community · Dados: F1DB"
            )


if __name__ == "__main__":
    main()
