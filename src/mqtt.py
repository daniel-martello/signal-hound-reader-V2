import json
import time
import paho.mqtt.client as mqtt
from datetime import datetime, timezone
from paho.mqtt.enums import CallbackAPIVersion
from IO_reader import open_device, close_device, set_configuration, capture_sweep
from src.utils.txt import save_to_txt

BROKER = "localhost"  # o IP local si probás
PORT = 1883
CLIENT_ID = "dispositivo123"  # único por PC

# Config por defecto
config = {
    "interval": 30,
    "modes": ["FM", "SMA"]
}

# Handler cuando recibís un mensaje desde la nube
def on_message(client, userdata, msg):
    global config
    payload = json.loads(msg.payload.decode())
    print(f"Config recibida: {payload}")
    config.update(payload)  # actualiza parámetros

client = mqtt.Client(client_id=CLIENT_ID, protocol=mqtt.MQTTv311, transport="tcp", userdata=None, callback_api_version=CallbackAPIVersion.VERSION2)
client.on_message = on_message
client.connect(BROKER, PORT)
client.subscribe(f"enacom/{CLIENT_ID}/config")  # suscripción para comandos

handle = open_device()
try:
    while True:
        for mode in config["modes"]:
            set_configuration(handle, mode)
            freqs, powers = capture_sweep(handle)
            save_to_txt(mode, freqs, powers)
            data = {
                "mode": mode,
                "freqs": freqs.tolist(),
                "powers": powers.tolist(),
                "timestamp": datetime.now(timezone.utc).isoformat()
            }

            print(client.publish(f"enacom/{CLIENT_ID}/spectrum", json.dumps(data)))
            print(f"Publicado: {mode}, {len(freqs)} puntos")

        time.sleep(config["interval"])

finally:
    close_device(handle)
    client.disconnect()
