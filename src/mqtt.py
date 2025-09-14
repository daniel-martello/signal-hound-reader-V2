import json
import time
import threading
import paho.mqtt.client as mqtt
from datetime import datetime, timezone
from paho.mqtt.enums import CallbackAPIVersion
from IO_reader import open_device, close_device, set_configuration, capture_sweep, wait_for_sweep_complete
from src.utils.txt import save_to_txt
from dtos.data_mapper import map_payload_to_config

BROKER = "localhost"
PORT = 1883
CLIENT_ID = "dispositivo123"

config = {
    "interval": 30,
    "mode": "SMA",
    "referenceLevel": -40.0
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

            if mode == "FM":
                centers = [88.1e6, 92.1e6, 96.1e6, 100.1e6, 104.1e6, 108.1e6]
            elif mode == "SMA":
                centers = [118.3e6, 125.3e6, 132.3e6, 137.3e6]
            else:
                centers = []

            for center in centers:
                if not running:
                    break
                set_configuration(handle, mode, referenceLevel, center)
                wait_for_sweep_complete(handle)
                freqs, powers = capture_sweep(handle)
                save_to_txt(mode, freqs, powers)
                data = {
                    "mode": mode,
                    "freqs": freqs.tolist(),
                    "powers": powers.tolist(),
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "center": int(center/1e6),
                }
                client.publish(f"enacom/{CLIENT_ID}/spectrum", json.dumps(data))
                print(f"[{mode}] publicado {len(freqs)} puntos @ {center/1e6:.1f} MHz")

            time.sleep(interval)
    except Exception as e:
        print(f"Error en sweeper: {e}")

def on_message(client, userdata, msg):
    global running, sweep_thread, handle
    payload = json.loads(msg.payload.decode())
    print(f"Mensaje recibido en {msg.topic}: {payload}")

    if "action" in payload:
        if payload["action"] == "start" and not running:
            print(">> START recibido")
            if handle is None:
                handle = open_device()
            running = True
            sweep_thread = threading.Thread(target=sweeper)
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
    global handle
    if handle:
        close_device(handle)
        handle = None
atexit.register(cleanup)

client = mqtt.Client(
    client_id=CLIENT_ID,
    protocol=mqtt.MQTTv311,
    transport="tcp",
    userdata=None,
    callback_api_version=CallbackAPIVersion.VERSION2
)
client.on_message = on_message
client.connect(BROKER, PORT)

client.subscribe(f"antenna/config")
client.subscribe("antenna/control")
client.loop_forever()
