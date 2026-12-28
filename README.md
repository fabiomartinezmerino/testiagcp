# Asistente de Viaje

Aplicación conversacional en español que consulta el clima actual de una ciudad y recomienda qué llevar según la temperatura, las condiciones meteorológicas y el tipo de actividad. Está construida con Streamlit y Google Agent Development Kit (ADK).

## Funcionalidades

- Consulta geocodificación y clima actual mediante las API públicas de Open-Meteo; no se necesita una clave de Open-Meteo.
- Usa un agente de Google ADK con herramientas para consultar el clima y sugerir ropa y accesorios.
- Permite usar Gemini API (AI Studio) o Vertex AI, según la configuración de Google Gen AI.
- Muestra el historial de la conversación, los datos del clima y, opcionalmente, las llamadas y respuestas de las herramientas.
- Mantiene sesiones en memoria; el historial no se persiste al reiniciar la aplicación.

## Requisitos

- Python 3.12
- Una clave de Google AI Studio o acceso configurado a Vertex AI
- Docker, si se ejecuta en contenedor

## Configuración

El agente carga las variables de entorno desde `asistente_viaje/.env`. Crea ese archivo localmente y elige una de estas configuraciones. No guardes claves reales en el repositorio.

### Gemini API (AI Studio)

```dotenv
GOOGLE_API_KEY=tu_clave_de_google
GEMINI_MODEL=gemini-2.5-flash
GOOGLE_GENAI_USE_VERTEXAI=FALSE
```

### Vertex AI

```dotenv
GOOGLE_GENAI_USE_VERTEXAI=TRUE
GOOGLE_CLOUD_PROJECT=tu-proyecto
GOOGLE_CLOUD_LOCATION=tu-region
GEMINI_MODEL=gemini-2.5-flash
```

Para Vertex AI, configura también la autenticación de Google Cloud en el entorno donde ejecutes la aplicación. Consulta la documentación de Google ADK y Vertex AI para los requisitos de acceso.

`GEMINI_MODEL` es opcional; si no se define, el agente usa `gemini-2.5-flash`. La interfaz muestra el backend seleccionado según `GOOGLE_GENAI_USE_VERTEXAI`.

## Ejecución local en Windows

Desde la carpeta raíz del proyecto, en PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
streamlit run app.py
```

Streamlit mostrará en la terminal la dirección local de la aplicación.

## Ejecución con Docker

Después de crear `asistente_viaje/.env` con la configuración correspondiente:

```powershell
docker build -t asistente-viaje .
docker run --rm -p 8080:8080 --env-file asistente_viaje/.env asistente-viaje
```

La aplicación quedará disponible en `http://localhost:8080`. El contenedor escucha en el puerto `8080`; se puede cambiar mediante la variable `PORT`.

## Prueba de las herramientas

`testtools.py` hace una consulta de clima de ejemplo a Open-Meteo y, si obtiene respuesta, genera una recomendación para un paseo:

```powershell
python testtools.py
```

La prueba requiere acceso a Internet, pero no llama al modelo Gemini.

## Estructura

```text
.
├── app.py                    # Interfaz Streamlit y conexión con Google ADK
├── asistente_viaje/
│   ├── agent.py              # Agente, consulta del clima y sugerencias de equipaje
│   └── __init__.py
├── requirements.txt          # Dependencias de Python
├── testtools.py              # Prueba manual de las herramientas
├── Dockerfile                # Imagen para ejecutar la aplicación
└── .streamlit/config.toml    # Tema y ajustes de Streamlit
```

El archivo `asistente_viaje/.env` y otros archivos típicos de credenciales están excluidos por `.gitignore`.
