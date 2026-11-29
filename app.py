import os

import streamlit as st
from dotenv import load_dotenv

# Load .env from the project directory regardless of the current working dir.
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

from services.grid_client import GridEsportsClient
from services.content_service import calculate_match_highlights, generate_social_thread


def get_config(key: str) -> str | None:
    """Read a value from Streamlit secrets first, then from environment."""
    try:
        if key in st.secrets:
            return st.secrets[key]
    except Exception:
        pass
    return os.getenv(key)

DISCLAIMER = (
    "Este es un prototipo educativo y no comercial. Los datos son proporcionados "
    "por Riot Games Open Access powered by GRID. Este proyecto no está afiliado a "
    "Riot Games y no debe usarse para apuestas o juegos de azar."
)

st.set_page_config(page_title="LoL Esports AI Content", layout="wide")

st.title("LoL Esports AI Content")
st.caption("Genera contenido para redes sociales a partir de datos de GRID.")

with st.sidebar:
    st.header("Configuración")
    series_id = st.text_input("Series ID", value="3018394")
    generate_button = st.button("Generar Contenido")

if generate_button:
    if not series_id.strip():
        st.error("Por favor, introduce un Series ID válido.")
    else:
        try:
            grid_api_key = get_config("GRID_API_KEY")
            if not grid_api_key:
                st.error(
                    "Falta GRID_API_KEY. Configúrala en .env o en los Secrets "
                    "de Streamlit."
                )
                st.stop()

            with st.spinner("Extrayendo datos de GRID..."):
                client = GridEsportsClient(api_key=grid_api_key)
                series_details = client.fetch_series_details(series_id.strip())
                series_state = client.fetch_series_state(series_id.strip())
                player_stats_df = client.extract_player_stats(series_state)

                # Annotate the winning team (from Series State) when available.
                try:
                    state_obj = GridEsportsClient._extract_series_state(series_state)
                    winning_teams = [
                        t.get("name")
                        for t in state_obj.get("teams", [])
                        if isinstance(t, dict) and t.get("won") is True
                    ]
                    if winning_teams and player_stats_df is not None and not player_stats_df.empty:
                        player_stats_df = player_stats_df.copy()
                        player_stats_df["won"] = player_stats_df["team"].isin(winning_teams)
                except Exception:
                    pass

            st.subheader("Estadísticas de jugadores")
            if player_stats_df is not None and not player_stats_df.empty:
                st.dataframe(player_stats_df, width="stretch")
            else:
                st.warning("No se encontraron estadísticas de jugadores.")

            st.subheader("Metadatos de la serie")
            st.json(series_details)

            highlights = calculate_match_highlights(player_stats_df)
            st.subheader("Highlights del partido")
            st.json(highlights)

            try:
                from openai import OpenAI
            except ImportError as exc:
                st.error(f"No se pudo importar OpenAI: {exc}")
                st.stop()

            openai_api_key = get_config("OPENAI_API_KEY")
            openai_base_url = get_config("OPENAI_BASE_URL")

            if not openai_base_url:
                os.environ.pop("OPENAI_BASE_URL", None)
            else:
                os.environ["OPENAI_BASE_URL"] = openai_base_url

            if not openai_api_key:
                st.warning(
                    "No se encontró OPENAI_API_KEY. Se omitió la generación del "
                    "hilo. Agrega la clave en .env o en los Secrets de Streamlit "
                    "para habilitarla."
                )
            else:
                openai_kwargs = {"api_key": openai_api_key}
                if openai_base_url:
                    openai_kwargs["base_url"] = openai_base_url
                llm_client = OpenAI(**openai_kwargs)

                with st.spinner("Generando hilo para redes sociales..."):
                    tweets = generate_social_thread(
                        highlights, series_details, llm_client
                    )

                st.subheader("Hilo generado")
                for index, tweet in enumerate(tweets, start=1):
                    with st.container():
                        st.text_area(
                            f"Tuit {index}",
                            value=tweet,
                            height=120,
                            key=f"tweet_{index}",
                        )
        except Exception as exc:
            st.error(f"Ocurrió un error: {exc}")

st.markdown(
    f"""
    <style>
    .footer {{
        position: fixed;
        left: 0;
        bottom: 0;
        width: 100%;
        background-color: #0e1117;
        color: #fafafa;
        text-align: center;
        padding: 10px;
        font-size: 12px;
        z-index: 9999;
    }}
    </style>
    <div class="footer">{DISCLAIMER}</div>
    """,
    unsafe_allow_html=True,
)