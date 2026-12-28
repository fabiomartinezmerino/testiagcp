import asyncio
import os
import threading
import uuid

import streamlit as st
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

# Importa tu agente existente (esto también carga asistente_viaje/.env en local)
from asistente_viaje.agent import root_agent

st.set_page_config(
    page_title="Asistente de Viaje",
    page_icon="🧭",
    layout="centered",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
        .block-container {
            padding-top: 2rem;
            padding-bottom: 5rem;
            max-width: 780px;
        }
        .hero-card {
            background: linear-gradient(135deg, rgba(14, 165, 233, 0.18), rgba(30, 41, 59, 0.65));
            border: 1px solid rgba(56, 189, 248, 0.30);
            border-radius: 16px;
            padding: 1.4rem 1.6rem;
            margin-bottom: 1.25rem;
        }
        .hero-badge {
            display: inline-block;
            font-size: 0.72rem;
            letter-spacing: 0.04em;
            text-transform: uppercase;
            color: #7dd3fc;
            background: rgba(56, 189, 248, 0.14);
            border: 1px solid rgba(56, 189, 248, 0.30);
            border-radius: 999px;
            padding: 0.2rem 0.65rem;
            margin-bottom: 0.55rem;
        }
        .hero-title {
            font-size: 1.75rem;
            font-weight: 700;
            margin: 0;
            color: #f8fafc;
        }
        .hero-sub {
            margin: 0.35rem 0 0 0;
            color: #cbd5e1;
            font-size: 0.96rem;
        }
        div[data-testid="stMetric"] {
            background: rgba(15, 23, 42, 0.65);
            border: 1px solid rgba(148, 163, 184, 0.18);
            border-radius: 12px;
            padding: 0.65rem 0.85rem;
        }
        div[data-testid="stMetricValue"] {
            font-size: 1.35rem;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


class AdkBridge:
    """Ejecuta google-adk en un único event loop persistente compatible con Streamlit."""

    def __init__(self, agent) -> None:
        self._app_name = "asistente_viaje"
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        self._session_service = InMemorySessionService()
        self._runner = Runner(
            agent=agent,
            app_name=self._app_name,
            session_service=self._session_service,
        )

    def _run_loop(self) -> None:
        asyncio.set_event_loop(self._loop)
        self._loop.run_forever()

    async def _ensure_session(self, user_id: str, session_id: str) -> None:
        session = await self._session_service.get_session(
            app_name=self._app_name,
            user_id=user_id,
            session_id=session_id,
        )
        if session is None:
            await self._session_service.create_session(
                app_name=self._app_name,
                user_id=user_id,
                session_id=session_id,
            )

    async def _ask_async(self, user_id: str, session_id: str, prompt: str) -> dict:
        await self._ensure_session(user_id, session_id)
        message = types.Content(role="user", parts=[types.Part(text=prompt)])

        trazas: list[dict] = []
        clima_data: dict | None = None
        final_text = ""

        async for event in self._runner.run_async(
            user_id=user_id,
            session_id=session_id,
            new_message=message,
        ):
            if hasattr(event, "get_function_calls"):
                for call in event.get_function_calls() or []:
                    trazas.append(
                        {
                            "tipo": "llamada",
                            "herramienta": call.name,
                            "datos": dict(call.args) if call.args else {},
                        }
                    )

            if hasattr(event, "get_function_responses"):
                for resp in event.get_function_responses() or []:
                    payload = (
                        dict(resp.response)
                        if isinstance(resp.response, dict)
                        else {"resultado": str(resp.response)}
                    )
                    trazas.append(
                        {
                            "tipo": "respuesta",
                            "herramienta": resp.name,
                            "datos": payload,
                        }
                    )
                    if resp.name == "consultar_clima" and payload.get("status") == "ok":
                        clima_data = payload

            if event.is_final_response() and event.content and event.content.parts:
                partes = [
                    part.text
                    for part in event.content.parts
                    if getattr(part, "text", None) and not getattr(part, "thought", False)
                ]
                if partes:
                    final_text = "\n".join(partes).strip()

        return {
            "texto": final_text or "No se recibió texto en la respuesta del agente.",
            "clima": clima_data,
            "trazas": trazas,
        }

    def preguntar(self, user_id: str, session_id: str, prompt: str, timeout: int = 90) -> dict:
        future = asyncio.run_coroutine_threadsafe(
            self._ask_async(user_id, session_id, prompt),
            self._loop,
        )
        return future.result(timeout=timeout)


@st.cache_resource
def get_bridge() -> AdkBridge:
    return AdkBridge(root_agent)


def render_clima(clima: dict) -> None:
    pais = f", {clima['pais']}" if clima.get("pais") else ""
    with st.container(border=True):
        st.markdown(f"**📍 {clima['ciudad']}{pais}** · {clima['condicion']}")
        c1, c2, c3 = st.columns(3)
        c1.metric("Temperatura", f"{clima['temperatura_c']} °C")
        c2.metric("Humedad", f"{clima['humedad_pct']}%")
        c3.metric("Viento", f"{clima['viento_kmh']} km/h")


def render_trazas(trazas: list[dict]) -> None:
    if not trazas:
        return
    with st.expander("🔍 Ver pasos del agente", expanded=False):
        for paso in trazas:
            etiqueta = "🛠️ Llamada" if paso["tipo"] == "llamada" else "📦 Respuesta"
            st.caption(f"{etiqueta} · `{paso['herramienta']}`")
            st.json(paso["datos"])


# Estado de la sesión
st.session_state.setdefault("user_id", "usuario_web")
st.session_state.setdefault("session_id", str(uuid.uuid4()))
st.session_state.setdefault("messages", [])
st.session_state.setdefault("pending_prompt", None)

modelo_activo = os.getenv("GEMINI_MODEL", str(root_agent.model))
usa_vertex = os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "FALSE").strip().upper() == "TRUE"
backend_label = "Vertex AI (GCP)" if usa_vertex else "Gemini API (AI Studio)"

SUGERENCIAS = [
    ("🏰 Burgos (turismo)", "Voy a Burgos de turismo, ¿qué tiempo hace y qué llevo?"),
    ("💼 Bilbao (reunión)", "Tengo una reunión de trabajo en Bilbao hoy, ¿qué ropa me recomiendas?"),
    ("☀️ Sevilla (paseo)", "Quiero dar un paseo por Sevilla esta tarde, ¿qué meto en la mochila?"),
]

# Barra lateral
with st.sidebar:
    st.markdown("### 🧭 Configuración")
    st.caption(f"**Modelo:** `{modelo_activo}`")
    st.caption(f"**Backend:** {backend_label}")
    st.divider()

    mostrar_trazas = st.toggle("Mostrar pasos del agente", value=True)

    st.markdown("#### Pruebas rápidas")
    for idx, (label, texto) in enumerate(SUGERENCIAS):
        if st.button(label, key=f"side_{idx}", use_container_width=True):
            st.session_state.pending_prompt = texto
            st.rerun()

    st.divider()
    if st.button("🧹 Nueva conversación", use_container_width=True):
        st.session_state.session_id = str(uuid.uuid4())
        st.session_state.messages = []
        st.session_state.pending_prompt = None
        st.rerun()

    st.caption("Clima real vía Open-Meteo (sin clave API).")

# Cabecera principal
st.markdown(
    """
    <div class="hero-card">
        <div class="hero-badge">Agente Python · Google ADK</div>
        <h1 class="hero-title">Asistente de Viaje</h1>
        <p class="hero-sub">
            Dime qué ciudad visitas y cuál es tu plan: consulto el clima real y te sugiero qué meter en la mochila.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

# Pantalla inicial cuando aún no hay mensajes
if not st.session_state.messages and not st.session_state.pending_prompt:
    st.caption("Prueba con una de estas consultas o escribe la tuya abajo:")
    cols = st.columns(len(SUGERENCIAS))
    for idx, (label, texto) in enumerate(SUGERENCIAS):
        if cols[idx].button(label, key=f"welcome_{idx}", use_container_width=True):
            st.session_state.pending_prompt = texto
            st.rerun()

# Historial del chat
for msg in st.session_state.messages:
    avatar = "🧑" if msg["role"] == "user" else "🧭"
    with st.chat_message(msg["role"], avatar=avatar):
        if msg.get("clima"):
            render_clima(msg["clima"])
        st.markdown(msg["content"])
        if msg["role"] == "assistant" and mostrar_trazas:
            render_trazas(msg.get("trazas", []))

# Entrada del usuario o botón rápido
user_input = st.chat_input("Ejemplo: Voy a Madrid este finde de paseo y reunión...")
prompt = user_input or st.session_state.pop("pending_prompt", None)

if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user", avatar="🧑"):
        st.markdown(prompt)

    bridge = get_bridge()
    with st.chat_message("assistant", avatar="🧭"):
        with st.status("Consultando al agente...", expanded=False) as status:
            try:
                resultado = bridge.preguntar(
                    user_id=st.session_state.user_id,
                    session_id=st.session_state.session_id,
                    prompt=prompt,
                )
            except Exception as exc:
                status.update(label="No se pudo completar la consulta", state="error")
                detalle = str(exc)
                if "429" in detalle:
                    st.warning("Límite temporal de la capa gratuita alcanzado (429). Espera unos segundos e inténtalo de nuevo.")
                else:
                    st.error(f"Error ejecutando el agente: {detalle}")
            else:
                n_tools = sum(1 for t in resultado["trazas"] if t["tipo"] == "llamada")
                if n_tools == 1:
                    status.update(label="Listo · 1 herramienta consultada", state="complete")
                elif n_tools > 1:
                    status.update(label=f"Listo · {n_tools} herramientas consultadas", state="complete")
                else:
                    status.update(label="Listo", state="complete")

                if resultado["clima"]:
                    render_clima(resultado["clima"])
                st.markdown(resultado["texto"])
                if mostrar_trazas:
                    render_trazas(resultado["trazas"])

                st.session_state.messages.append(
                    {
                        "role": "assistant",
                        "content": resultado["texto"],
                        "clima": resultado["clima"],
                        "trazas": resultado["trazas"],
                    }
                )