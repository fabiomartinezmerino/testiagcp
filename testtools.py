from asistente_viaje.agent import consultar_clima, sugerir_equipaje

clima = consultar_clima("Madrid")
print("Clima:", clima)

if clima.get("status") == "ok":
    consejo = sugerir_equipaje(clima["temperatura_c"], clima["codigo_wmo"], "paseo")
    print("Equipaje:", consejo)