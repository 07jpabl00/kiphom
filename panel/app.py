"""KIPHOM municipal panel (Streamlit). Owner: Juan M.

Run from the repository root:   streamlit run panel/app.py
Secrets: .env locally, st.secrets on Streamlit Community Cloud.
"""

import sys
from pathlib import Path

# Streamlit only adds panel/ to the path; the project root is needed for db/.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import folium  # noqa: E402
from folium.plugins import Fullscreen  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402
from streamlit_folium import st_folium  # noqa: E402

from db import database  # noqa: E402
from panel import display  # noqa: E402
from panel.aggregation import build_sector_summary  # noqa: E402

st.set_page_config(page_title="KIPHOM · Panel municipal", page_icon="🗺️", layout="wide")

# Visual style only (colors also live in .streamlit/config.toml).
st.markdown(
    """
    <style>
    .kp-legend { font-size: 0.92rem; color: #3e4c59; margin-bottom: 0.4rem; }
    iframe[title="streamlit_folium.st_folium"] {
        border-radius: 12px; box-shadow: 0 4px 16px rgba(16, 24, 40, 0.14);
    }
    .stApp { background-color: #f4f6f9; color: #1f2933; }
    button[kind="primary"], [data-testid="stBaseButton-primary"] {
        background-color: #ef5b4f; border-color: #ef5b4f; color: #ffffff;
    }
    button[kind="primary"]:hover, [data-testid="stBaseButton-primary"]:hover {
        background-color: #d94a3f; border-color: #d94a3f;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# --------------------------------------------------------------------------- data
@st.cache_data(ttl=30, show_spinner=False)
def load_sectors() -> list[dict]:
    return database.get_sectors()


@st.cache_data(ttl=30, show_spinner=False)
def load_reviews(include_examples: bool) -> list[dict]:
    return database.get_reviews(include_examples=include_examples)


def refresh() -> None:
    st.cache_data.clear()
    st.rerun()


# --------------------------------------------------------------------------- header
st.title("🗺️ KIPHOM · Panel municipal")
st.write(
    "Muestra en qué sectores se están armando columnas con errores, según las revisiones "
    "anónimas del bot «Antes del Vaciado», para enfocar inspecciones y capacitaciones. "
    "Sin nombres, teléfonos ni ubicaciones de viviendas: solo el sector."
)

col_info, col_buttons = st.columns([4, 1], vertical_alignment="center")
with col_buttons:
    if st.button("Actualizar datos", type="primary", width="stretch"):
        refresh()

try:
    sectors = load_sectors()
    reviews = load_reviews(include_examples=False)
except database.DatabaseError as exc:
    st.error(f"No se pudieron cargar los datos: {exc}")
    st.stop()

summary = build_sector_summary(reviews=reviews, sectors=sectors)
with col_info:
    total = len(reviews)
    total_red = sum(1 for r in reviews if r.get("overall") == "red")
    st.markdown(
        f"**{total}** revisiones en **{len(sectors)}** sectores · "
        f"**{total_red}** con algún punto en rojo"
    )

tab_map, tab_live, tab_reviews = st.tabs(["Mapa", "En vivo", "Revisiones"])

# --------------------------------------------------------------------------- map
with tab_map:
    st.markdown(
        f"<div class='kp-legend'>Cada círculo es un sector. Tamaño: cantidad de revisiones. Color: "
        f"<span style='color:{display.COLOR_LOW}'>●</span> menos de 30 % en rojo · "
        f"<span style='color:{display.COLOR_MEDIUM}'>●</span> 30 a 59 % · "
        f"<span style='color:{display.COLOR_HIGH}'>●</span> 60 % o más · "
        "Haz clic en un círculo para ver el resumen.</div>",
        unsafe_allow_html=True,
    )

    max_reviews = max((s["n_reviews"] for s in summary), default=0)
    fmap = folium.Map(location=display.map_center(summary), zoom_start=13,
                      tiles="OpenStreetMap")
    for s in summary:
        if s["center_lat"] is None or s["center_lon"] is None:
            continue
        color = display.sector_color(s["n_reviews"], s["red_ratio"])
        folium.CircleMarker(
            location=(s["center_lat"], s["center_lon"]),
            radius=display.circle_radius(s["n_reviews"], max_reviews),
            color=color,
            fill=True,
            fill_color=color,
            fill_opacity=0.55,
            tooltip=s["name"],
            popup=folium.Popup(display.popup_html(s), max_width=280),
        ).add_to(fmap)
    # Icon-only button on the map: expands to full screen and, once expanded,
    # the same button shrinks it back (Esc also works).
    Fullscreen(
        position="topright",
        title="Ampliar mapa",
        title_cancel="Reducir mapa",
        force_separate_button=True,
    ).add_to(fmap)
    st_folium(fmap, height=480, use_container_width=True, returned_objects=[])

    st.subheader("Resumen por sector")
    st.dataframe(
        pd.DataFrame([
            {
                "Sector": s["name"],
                "Revisiones": s["n_reviews"],
                "En rojo": s["n_red"],
                "% en rojo": f"{s['red_ratio']:.0%}" if s["n_reviews"] else "—",
                "Punto que más falla": (
                    f"{s['top_point_name']} ({s['top_point_failed']})"
                    if s["top_point_name"] else "—"
                ),
            }
            for s in summary
        ]),
        hide_index=True,
    )

# --------------------------------------------------------------------------- live
LIVE_REFRESH_SECONDS = 5  # cada cuántos segundos se busca si hay revisiones nuevas
LIVE_MAX_CARDS = 10       # cuántas revisiones recientes se muestran

with tab_live:
    st.write(
        "Aquí aparecen las revisiones apenas el bot las guarda, sin recargar la página. "
        f"Se actualiza sola cada {LIVE_REFRESH_SECONDS} segundos."
    )
    live_sector_names = {s["id"]: s["name"] for s in sectors}

    @st.fragment(run_every=LIVE_REFRESH_SECONDS)
    def live_feed() -> None:
        try:
            latest = database.get_reviews(include_examples=True)[:LIVE_MAX_CARDS]
        except database.DatabaseError as exc:
            st.warning(f"Sin conexión con la base de datos por ahora: {exc}")
            return

        # Aviso emergente solo para las revisiones que llegaron mientras el panel está abierto.
        ids = {r["id"] for r in latest}
        seen = st.session_state.get("live_seen_ids")
        if seen is not None:
            for r in latest:
                if r["id"] not in seen:
                    sector = live_sector_names.get(r["sector_id"], "un sector")
                    st.toast(f"🔔 Nueva revisión en {sector}")
        st.session_state["live_seen_ids"] = (seen or set()) | ids

        if not latest:
            st.info("Todavía no hay revisiones. Haz una en el bot y aparecerá aquí.")
            return

        for r in latest:
            card = display.live_card(r, live_sector_names)
            with st.container(border=True):
                st.markdown(card["title"])
                st.write(card["body"])
                st.caption(card["meta"])

    live_feed()

# --------------------------------------------------------------------------- reviews
with tab_reviews:
    include_examples = st.checkbox(
        "Incluir revisiones de /ejemplo (pruebas hechas con fotos precargadas)", value=False
    )
    try:
        table_reviews = load_reviews(include_examples=include_examples)
    except database.DatabaseError as exc:
        st.error(f"No se pudieron cargar las revisiones: {exc}")
        table_reviews = []

    rows = display.reviews_table(table_reviews, sectors)
    f1, f2 = st.columns(2)
    with f1:
        chosen_sectors = st.multiselect("Sector", [s["name"] for s in sectors])
    with f2:
        chosen_results = st.multiselect("Resultado", list(display.OVERALL_LABELS.values()))

    if chosen_sectors:
        rows = [r for r in rows if r["Sector"] in chosen_sectors]
    if chosen_results:
        rows = [r for r in rows if r["Resultado"] in chosen_results]

    st.caption(f"{len(rows)} revisiones · las más recientes primero")
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True)
    else:
        st.write("No hay revisiones con esos filtros.")
