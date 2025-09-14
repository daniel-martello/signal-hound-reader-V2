import time
import numpy as np


def save_to_txt(mode, freqs_int, pwr):
    sweep_time = time.strftime("%d-%m-%Y-%H-%M-%S", time.localtime())
    fname = f"../sweeps/{mode}/sweep_{mode}_{sweep_time}.txt"
    np.savetxt(fname, np.column_stack((freqs_int, pwr)),
               header="Frecuencia\tNivel", fmt="%d\t%.6f")
    print(f"Datos guardados en {fname} ✅")
