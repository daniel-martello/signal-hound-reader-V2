import numpy as np
import requests

def send_to_model(mode,freqs,powers,timestamp):
    freqs_py = np.asarray(freqs, dtype=np.int64).tolist()
    powers_py = np.asarray(powers, dtype=np.float64).tolist()

    if len(freqs_py) != len(powers_py):
        raise ValueError(f"freqs ({len(freqs_py)}) y powers ({len(powers_py)}) deben tener la misma longitud")

    data = {
        "mode": mode,
        "freqs": freqs_py,
        "powers": powers_py,
        "timestamp": timestamp.isoformat()
    }
    resp = requests.post("http://127.0.0.1:8080/predict", json=data)
    resp.raise_for_status()  # si hay 4xx/5xx levanta excepción legible
    return resp.json()