"""KIPHOM municipal panel (Streamlit). Owner: Juan M.

Run from the repository root:   streamlit run panel/app.py
Secrets: .env locally, st.secrets on Streamlit Community Cloud.
"""

import sys
from pathlib import Path

# Streamlit only adds panel/ to the path; the project root is needed for db/.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import folium  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402
from streamlit_folium import st_folium  # noqa: E402

from db import database  # noqa: E402
from panel import display  # noqa: E402
from panel.aggregation import build_sector_summary, detect_alerts  # noqa: E402

PANEL_ACTOR = "tecnico_panel"  # no login in the MVP: one generic actor, no names

st.set_page_config(page_title="KIPHOM · Panel municipal", page_icon="🏗️", layout="wide")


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
st.title("🏗️ KIPHOM · Panel municipal")
st.caption(
    "Muestra en qué sectores se están armando columnas con errores, según las revisiones "
    "anónimas del bot «Antes del Vaciado», para enfocar inspecciones y capacitaciones. "
    "Sin nombres, teléfonos ni ubicaciones de viviendas: solo el sector."
)

col_info, col_refresh, col_recalc = st.columns([3, 1, 1])
with col_refresh:
    if st.button("🔄 Actualizar datos"):
        refresh()
with col_recalc:
    if st.button("🚨 Recalcular alertas", type="primary"):
        st.cache_data.clear()
        try:
            with st.spinner("Buscando patrones por sector..."):
                new_alerts = detect_alerts()
            st.session_state["flash"] = (
                f"Se crearon {len(new_alerts)} alertas nuevas. Revísalas en la pestaña Alertas."
                if new_alerts else "No hay alertas nuevas."
            )
        except database.DatabaseError as exc:
            st.session_state["flash_error"] = f"No se pudieron recalcular las alertas: {exc}"
        st.rerun()

if "flash" in st.session_state:
    st.success(st.session_state.pop("flash"))
if "flash_error" in st.session_state:
    st.error(st.session_state.pop("flash_error"))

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

tab_map, tab_alerts, tab_reviews = st.tabs(["🗺️ Mapa", "🚨 Alertas", "📋 Revisiones"])

# --------------------------------------------------------------------------- map
with tab_map:
    st.markdown(
        f"Cada círculo es un sector. **Tamaño:** cantidad de revisiones. **Color:** "
        f"<span style='color:{display.COLOR_LOW}'>●</span> menos de 30 % en rojo · "
        f"<span style='color:{display.COLOR_MEDIUM}'>●</span> 30 a 59 % · "
        f"<span style='color:{display.COLOR_HIGH}'>●</span> 60 % o más · "
        f"<span style='color:{display.COLOR_NO_DATA}'>●</span> sin revisiones. "
        "Haz clic en un círculo para ver el resumen.",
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
    st_folium(fmap, height=480, use_container_width=True, returned_objects=[])

    st.markdown("**Resumen por sector**")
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

# --------------------------------------------------------------------------- alerts
def decide(alert_id: str, status: str) -> None:
    """Validate or dismiss; update_alert_status() also writes decision_log."""
    try:
        database.update_alert_status(alert_id, status, actor=PANEL_ACTOR)
        word = "validada" if status == "validated" else "descartada"
        st.session_state["flash"] = f"Alerta {word}. La decisión quedó registrada."
    except database.DatabaseError as exc:
        st.session_state["flash_error"] = str(exc)
    st.rerun()


with tab_alerts:
    st.markdown(
        "El sistema detecta un sector cuando **un mismo punto falla en la mitad o más de "
        "sus revisiones (mínimo 5)**. Los números los calcula el código; la IA solo redacta "
        "la frase. **Tú decides** si la alerta se valida o se descarta."
    )
    try:
        all_alerts = database.get_alerts()
    except database.DatabaseError as exc:
        st.error(f"No se pudieron cargar las alertas: {exc}")
        all_alerts = []

    sector_names = {s["id"]: s["name"] for s in sectors}
    names = display.point_names(reviews)
    pending = [a for a in all_alerts if a["status"] == "pending"]
    decided = [a for a in all_alerts if a["status"] != "pending"]

    if not pending:
        st.info("No hay alertas pendientes. Usa «Recalcular alertas» para buscar nuevas.")

    for a in pending:
        with st.container(border=True):
            sector = sector_names.get(a["sector_id"], f"Sector {a['sector_id']}")
            point = names.get(a["point_id"], a["point_id"])
            st.markdown(f"#### {sector} · {point}")
            st.write(a["text"])
            st.caption(
                f"📊 {display.alert_evidence(a)} · Detectada el "
                f"{display.format_date(a.get('created_at'))}"
            )
            b1, b2, _ = st.columns([1, 1, 4])
            with b1:
                if st.button("✅ Validar", key=f"validate-{a['id']}"):
                    decide(a["id"], "validated")
            with b2:
                if st.button("✖️ Descartar", key=f"dismiss-{a['id']}"):
                    decide(a["id"], "dismissed")

    if decided:
        with st.expander(f"Historial de alertas decididas ({len(decided)})"):
            st.dataframe(
                pd.DataFrame([
                    {
                        "Sector": sector_names.get(a["sector_id"], a["sector_id"]),
                        "Punto": names.get(a["point_id"], a["point_id"]),
                        "Estado": display.ALERT_STATUS_LABELS.get(a["status"], a["status"]),
                        "Evidencia": f"{a['n_failed']} de {a['n_reviews']}",
                        "Decidida el": display.format_date(a.get("decided_at")),
                    }
                    for a in decided
                ]),
                hide_index=True,
            )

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
