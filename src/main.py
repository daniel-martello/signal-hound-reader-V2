import time
import argparse
from datetime import datetime, timezone
from IO_reader import open_device,close_device,set_configuration,capture_sweep
from src.utils.txt import  save_to_txt
from api import send_to_model

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--interval", type=int, default=10, help="Segundos entre cada sweep")
    parser.add_argument("--modes", nargs="+", default=["FM", "SMA"], help="Lista de modos a usar")
    args = parser.parse_args()

    handle = open_device()
    try:
        while True:
            for mode in args.modes:
                print(f"\n>>> Barrido en modo {mode}")
                set_configuration(handle, mode)
                freqs, powers = capture_sweep(handle)

                time_now = datetime.now(timezone.utc)

                # Mostrar 5 bins
                for f, p in list(zip(freqs, powers))[:5]:
                    print(f"{f/1e6:.3f} MHz -> {p:.2f} dBm")

                # Mandar al modelo
                try:
                    prediction = send_to_model(mode, freqs, powers, time_now)
                    print("Respuesta del modelo:", prediction)
                except Exception as e:
                    print("Error enviando al modelo:", e)

                # Guardar respaldo en TXT
                save_to_txt(mode, freqs, powers)

            print(f"Esperando {args.interval} segundos antes del próximo ciclo...")
            time.sleep(args.interval)

    finally:
        close_device(handle)

if __name__ == "__main__":
    main()
