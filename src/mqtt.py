import json
import time
import threading
import paho.mqtt.client as mqtt
import os
import uuid
from dotenv import load_dotenv
from datetime import datetime, timezone
from paho.mqtt.enums import CallbackAPIVersion
from IO_reader import open_device, close_device, set_configuration, capture_sweep, capture_avg_sweep
from dtos.data_mapper import map_payload_to_config

load_dotenv()

SENSOR_NAME = input("Ingrese el nombre del sensor: ").strip()
if not SENSOR_NAME:
    SENSOR_NAME = "Sensor_Sin_Nombre"


CLIENT_ID = f"{uuid.uuid4().hex[:6]}"

config = {
    "interval": 30,
    "mode": "SMA",
    "referenceLevel": -40.0,
    "centers": []
}
config_lock = threading.Lock()

running = False
sweep_thread = None
handle = None

def sweeper():
    global running, handle
    try:
        while running:
            with config_lock:
                mode = config["mode"]
                interval = config["interval"]
                referenceLevel = config["referenceLevel"]
                centers = config.get("centers", [])

            print(centers)
            for center,noise_threshold in centers:
                print("center", center)
                if not running:
                    break
                if handle is None or not hasattr(handle, "value"):
                    raise RuntimeError("Handle inválido: dispositivo no abierto")
                try:
                    set_configuration(handle, mode, referenceLevel, center)
                    if mode == "FM_250_KHz":
                        freqs, powers = capture_avg_sweep(handle)
                    else:
                        freqs, powers = capture_sweep(handle)
                    data = {
                        "mode": mode,
                        "freqs": freqs.tolist(),
                        "powers": powers.tolist(),
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "center": center/1e6,
                        "noise_threshold": noise_threshold
                    }
                    client.publish(f"enacom/{CLIENT_ID}/spectrum", json.dumps(data))
                    print(f"[{mode}] publicado {len(freqs)} puntos @ {center/1e6:.1f} MHz")
                except Exception as e:
                    print(f"Error capturando sweep en center {center / 1e6:.1f} MHz: {e}")

            time.sleep(interval)
    except Exception as e:
        print(f"Error en sweeper: {e}")

def on_message(client, userdata, msg):
    global running, sweep_thread, handle
    payload = json.loads(msg.payload.decode())
    print(f"Mensaje recibido en {msg.topic}: {payload}")

    if "action" in payload:
        if payload["action"] == "request_info":
            client.publish(f"enacom/{CLIENT_ID}/status", json.dumps({
                "status": "connected",
                "id": f"{CLIENT_ID}",
                "name": f"{SENSOR_NAME}_{CLIENT_ID}"
            }), qos=1, retain=False)
            print(f"[{CLIENT_ID}] 🟢 Status ONLINE publicado")
        if payload["action"] == "start" and not running:
            print(">> START recibido")
            if handle is None:
                try:
                    handle = open_device()
                except Exception as e:
                    print(f"Error:El dispositivo no se encuentra conectado: {e}")
                    handle = None
                    return
            running = True
            sweep_thread = threading.Thread(target=sweeper, daemon=True)
            sweep_thread.start()
        elif payload["action"] == "stop" and running:
            print(">> STOP recibido")
            running = False
            if sweep_thread:
                sweep_thread.join()
                sweep_thread = None
    else:
        # Es config
        mapped = map_payload_to_config(payload)
        with config_lock:
            config.update(mapped)

import atexit
def cleanup():
    global handle,running, sweep_thread
    running = False
    if sweep_thread:
        sweep_thread.join()
        sweep_thread = None
    if handle:
        close_device(handle)
        handle = None
    try:
        client.publish(f"enacom/{CLIENT_ID}/status", json.dumps({
            "status": "disconnected",
            "id": f"{CLIENT_ID}",
            "name": f"{SENSOR_NAME}_{CLIENT_ID}"
        }), qos=1, retain=False)
        print(f"[{CLIENT_ID}] 🔴 Status OFFLINE publicado")
    except Exception as e:
        print("Error enviando status offline:", e)
atexit.register(cleanup)

client = mqtt.Client(
    client_id=CLIENT_ID,
    protocol=mqtt.MQTTv311,
    transport="tcp",
    userdata=None,
    callback_api_version=CallbackAPIVersion.VERSION2
)
client.username_pw_set(os.getenv("CLIENT_USERNAME"), os.getenv("CLIENT_PASSWORD"))
client.tls_set()

client.will_set(
    f"enacom/{CLIENT_ID}/status",
    json.dumps({
        "status": "disconnected",
        "id": f"{CLIENT_ID}",
        "name": f"{SENSOR_NAME}_{CLIENT_ID}"
    }),
    qos=1,
    retain=False
)

client.on_message = on_message
client.connect(os.getenv("BROKER_HOST"), int(os.getenv("BROKER_PORT", 8883)))

client.publish(f"enacom/{CLIENT_ID}/status", json.dumps({
    "status": "connected",
    "id": f"{CLIENT_ID}",
    "name": f"{SENSOR_NAME}_{CLIENT_ID}"
}), qos=1, retain=False)
print(f"[{CLIENT_ID}] 🟢 Status ONLINE publicado")


client.subscribe(f"enacom/{CLIENT_ID}/config")
client.subscribe(f"enacom/{CLIENT_ID}/control")
client.subscribe(f"enacom/control")
client.loop_forever()
