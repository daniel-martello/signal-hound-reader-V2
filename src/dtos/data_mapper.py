def map_payload_to_config(payload: dict) -> dict:
    mapped = {}
    if "mode" in payload:
        # convertir "mode" único a lista interna
        mapped["mode"] = payload["mode"]

    if "interval" in payload:
        # mapear refreshRate -> interval
        mapped["interval"] = payload["interval"]

    if "referenceLevel" in payload:
        mapped["referenceLevel"] = payload["referenceLevel"]

    if "selectedCenters" in payload:
        centers_hz = []
        for c,nt in payload["selectedCenters"]:
            try:
                # ejemplo: "88 MHz" -> ["88", "MHz"]
                value, unit = c.split()
                value = float(value)
                value *= 1e6
                centers_hz.append((value,nt))
            except Exception as e:
                print(f"Error parseando center {c}: {e}")
        mapped["centers"] = centers_hz
    return mapped