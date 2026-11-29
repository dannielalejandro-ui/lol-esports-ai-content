import streamlit as st

DISCLAIMER = (
    "Este es un prototipo educativo y no comercial. Los datos son proporcionados "
    "por Riot Games Open Access powered by GRID. Este proyecto no está afiliado a "
    "Riot Games y no debe usarse para apuestas o juegos de azar."
)

st.set_page_config(page_title="LoL Esports AI Content", layout="wide")

st.title("LoL Esports AI Content")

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