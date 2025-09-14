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

    return mapped