# LoL Esports AI Content

Prototipo educativo (no comercial) que extrae datos de partidos de League of Legends desde la API Open Access de GRID (powered by Riot Games) y genera hilos para redes sociales usando un LLM compatible con OpenAI.

## Requisitos

- Python 3.10+
- Cuenta/clave de GRID Open Access (`GRID_API_KEY`)
- Clave de OpenAI o proveedor compatible (`OPENAI_API_KEY`, opcional `OPENAI_BASE_URL`)

## Ejecución local

1. Clona el repositorio:

   ```bash
   git clone <tu-repo-url>
   cd lol-esports-ai-content
   ```

2. Crea y activa un entorno virtual:

   ```bash
   python -m venv .venv
   # Windows
   .venv\\Scripts\\activate
   # macOS/Linux
   source .venv/bin/activate
   ```

3. Instala las dependencias:

   ```bash
   pip install -r requirements.txt
   ```

4. Configura las variables de entorno:

   ```bash
   cp .env.example .env
   # Edita .env y agrega tus claves
   ```

5. Ejecuta la app:

   ```bash
   streamlit run app.py
   ```

## Despliegue en Streamlit Community Cloud

1. Sube el proyecto a un repositorio de GitHub (público o privado).
2. Accede a https://share.streamlit.io/ e inicia sesión con GitHub.
3. Haz clic en **New app**.
4. Selecciona el repositorio, la rama (por ejemplo `main`) y el archivo principal `app.py`.
5. En **Advanced settings**, agrega las variables de entorno (`GRID_API_KEY`, `OPENAI_API_KEY`, `OPENAI_BASE_URL`) en **Secrets**.
6. Haz clic en **Deploy**. Streamlit instalará automáticamente las dependencias de `requirements.txt`.

## Aviso legal

Este es un prototipo educativo y no comercial. Los datos son proporcionados por Riot Games Open Access powered by GRID. Este proyecto no está afiliado a Riot Games y no debe usarse para apuestas o juegos de azar.