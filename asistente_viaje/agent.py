import os
from pathlib import Path

import requests
from dotenv import load_dotenv
from google.adk.agents import Agent

# Carga asistente_viaje/.env tanto si se ejecuta con ADK como desde test_tools.py
load_dotenv(Path(__file__).resolve().parent / ".env")

WEATHER_CODES = {
    0: "Despejado", 1: "Mayormente despejado", 2: "Parcialmente nublado", 3: "Nublado",
    45: "Niebla", 48: "Niebla helada", 51: "Llovizna ligera", 53: "Llovizna moderada",
    61: "Lluvia ligera", 63: "Lluvia moderada", 65: "Lluvia fuerte",
    71: "Nieve ligera", 73: "Nieve moderada", 75: "Nieve fuerte",
    80: "Chubascos ligeros", 81: "Chubascos moderados", 95: "Tormenta eléctrica",
}


def consultar_clima(ciudad: str) -> dict:
    """Obtiene el clima actual de una ciudad usando Open-Meteo (sin clave API).

    Args:
        ciudad: Nombre de la ciudad a consultar (por ejemplo, 'Madrid' o 'Bilbao').

    Returns:
        Diccionario con temperatura_c, humedad_pct, viento_kmh, codigo_wmo y
        condicion, o un mensaje de error.
    """
    ciudad = ciudad.strip()
    if not ciudad:
        return {"status": "error", "error": "No se indicó ninguna ciudad."}

    try:
        geo_resp = requests.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": ciudad, "count": 1, "language": "es", "format": "json"},
            timeout=8,
        )
        geo_resp.raise_for_status()
        geo_data = geo_resp.json()

        if not geo_data.get("results"):
            return {"status": "error", "error": f"No se encontró la ciudad '{ciudad}'."}

        lugar = geo_data["results"][0]
        w_resp = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": lugar["latitude"],
                "longitude": lugar["longitude"],
                "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,weather_code",
            },
            timeout=8,
        )
        w_resp.raise_for_status()
        actual = w_resp.json()["current"]
        codigo = int(actual.get("weather_code", -1))

        return {
            "status": "ok",
            "ciudad": lugar["name"],
            "pais": lugar.get("country", ""),
            "temperatura_c": actual["temperature_2m"],
            "humedad_pct": actual["relative_humidity_2m"],
            "viento_kmh": actual["wind_speed_10m"],
            "codigo_wmo": codigo,
            "condicion": WEATHER_CODES.get(codigo, f"Código WMO {codigo}"),
        }
    except Exception as exc:
        return {"status": "error", "error": f"Error consultando Open-Meteo: {exc}"}


def sugerir_equipaje(temperatura_c: float, codigo_wmo: int, tipo_actividad: str) -> dict:
    """Sugiere ropa y accesorios según temperatura, código meteorológico y plan.

    Args:
        temperatura_c: Temperatura actual en grados Celsius.
        codigo_wmo: Código meteorológico WMO devuelto por consultar_clima.
        tipo_actividad: Plan breve del usuario (ej. 'reunión', 'paseo', 'turismo').

    Returns:
        Diccionario con una lista de recomendaciones prácticas.
    """
    items: list[str] = []

    if temperatura_c < 8:
        items.extend(["Abrigo grueso", "Bufanda y guantes", "Capas térmicas"])
    elif temperatura_c < 18:
        items.extend(["Chaqueta ligera o entretiempo", "Pantalón largo"])
    elif temperatura_c < 26:
        items.extend(["Ropa cómoda y transpirable", "Capa ligera por si refresca"])
    else:
        items.extend(["Ropa muy ligera", "Gafas de sol", "Botella de agua"])

    if codigo_wmo in {51, 53, 61, 63, 65, 80, 81, 95}:
        items.extend(["Paraguas plegable o impermeable", "Calzado resistente al agua"])
    elif codigo_wmo in {71, 73, 75}:
        items.extend(["Botas de nieve o suela antideslizante"])

    actividad = tipo_actividad.lower()
    if "reun" in actividad or "oficina" in actividad or "trabajo" in actividad:
        items.append("Prenda formal o americana acorde al clima")
    elif "paseo" in actividad or "turismo" in actividad or "camin" in actividad:
        items.append("Calzado cómodo para caminar")

    return {"status": "ok", "recomendaciones": items}


root_agent = Agent(
    name="asistente_viaje",
    model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
    description="Asistente agéntico que consulta el clima real y recomienda qué llevar.",
    instruction=(
        "Eres un asistente práctico de viaje en español. "
        "Cuando el usuario pregunte por el tiempo o qué ropa llevar a una ciudad: "
        "1) Llama siempre primero a 'consultar_clima' con el nombre de la ciudad. "
        "2) Si la consulta tiene éxito y el usuario pide consejos de ropa o plan, "
        "llama a 'sugerir_equipaje' usando temperatura_c y codigo_wmo obtenidos. "
        "3) Responde de forma concisa combinando los datos reales y las recomendaciones. "
        "Si falta la ciudad o alguna herramienta devuelve error, indícalo sin inventar datos."
    ),
    tools=[consultar_clima, sugerir_equipaje],
)