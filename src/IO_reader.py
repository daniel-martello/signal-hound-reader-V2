import ctypes as C
import time
import sys
import numpy as np
import os, platform
from dotenv import load_dotenv

def resource_path(relative_path):
    """ Devuelve la ruta absoluta al recurso, compatible con PyInstaller """
    try:
        # Folder temporal de PyInstaller
        base_path = sys._MEIPASS
    except AttributeError:
        base_path = os.path.abspath(".")

    return os.path.join(base_path, relative_path)

load_dotenv(resource_path(".env"))
print("Python arch:", platform.architecture())
DLL = resource_path("resources/bb_api.dll")
assert os.path.exists(DLL), f"No existe DLL en {DLL}"
bb = C.WinDLL(DLL)

# ----- Constantes (de bb_api.h) -----
BB_SWEEPING = 0
BB_RBW_SHAPE_FLATTOP = 1
BB_NO_SPUR_REJECT = 0
BB_MIN_AND_MAX = 0    # detector
BB_AVERAGE = 1
BB_LOG_SCALE = 0
BB_POWER = 2

# ----- Firmas para ctypes (crítico) -----
bb.bbOpenDevice.argtypes = [C.POINTER(C.c_int)]
bb.bbOpenDevice.restype  = C.c_int
bb.bbCloseDevice.argtypes = [C.c_int]
bb.bbCloseDevice.restype  = C.c_int
bb.bbConfigureRefLevel.argtypes = [C.c_int, C.c_double]
bb.bbConfigureCenterSpan.argtypes = [C.c_int, C.c_double, C.c_double]
bb.bbConfigureSweepCoupling.argtypes = [C.c_int, C.c_double, C.c_double, C.c_double, C.c_uint, C.c_uint]
bb.bbConfigureAcquisition.argtypes = [C.c_int, C.c_uint, C.c_uint]
bb.bbConfigureProcUnits.argtypes = [C.c_int, C.c_uint]
bb.bbInitiate.argtypes = [C.c_int, C.c_uint, C.c_uint]
bb.bbAbort.argtypes = [C.c_int]
bb.bbQueryTraceInfo.argtypes = [C.c_int, C.POINTER(C.c_uint), C.POINTER(C.c_double), C.POINTER(C.c_double)]
bb.bbQueryTraceInfo.restype  = C.c_int
bb.bbFetchTrace_32f = getattr(bb, "bbFetchTrace_32f")
bb.bbFetchTrace_32f.argtypes = [C.c_int, C.c_int, C.POINTER(C.c_float), C.POINTER(C.c_float)]
bb.bbFetchTrace_32f.restype = C.c_int



def open_device():
    handle = C.c_int(0)
    st = bb.bbOpenDevice(C.byref(handle))
    if st != 0:
        raise RuntimeError(f"bbOpenDevice status {st}")
    return handle

def close_device(handle):
    bb.bbAbort(handle.value)
    bb.bbCloseDevice(handle.value)
    print("Cerrado ✅")


def set_configuration(handle, mode = "FM", referenceLevel = -30.0 ,center = 98.5e6):
    if mode == "FM":
        center = C.c_double(center)  # Ejemplo: emisora FM en 98.3 MHz
        span = C.c_double(500e3)  # 500 kHz (cada canal FM = 200 kHz)
        ref_dbm = C.c_double(referenceLevel)
        rbw = C.c_double(2.0e3)
        vbw = C.c_double(2.0e3)
        sweep_time = C.c_double(0.01)

    elif mode == "SMA":
        center = C.c_double(center)  # Ejemplo: canal aeronáutico 125.3 MHz
        span = C.c_double(20e3)  # 20 kHz de ancho
        ref_dbm = C.c_double(referenceLevel)
        rbw = C.c_double(0.050e3)  # más fino para canales angostos
        vbw = C.c_double(0.050e3)
        sweep_time = C.c_double(0.1)  # más integración para señales débiles

    elif mode == "FM_250_KHz":
        center = C.c_double(center)  # Ejemplo: emisora FM en 98.3 MHz
        span = C.c_double(250e3)  # 500 kHz (cada canal FM = 200 kHz)
        ref_dbm = C.c_double(referenceLevel)
        rbw = C.c_double(1.0e3)
        vbw = C.c_double(1.0e3)
        sweep_time = C.c_double(0.01)

    else:
        raise ValueError("Modo no soportado. Usa 'FM' o 'SMA'.")

    bb.bbConfigureRefLevel(handle.value, ref_dbm)
    bb.bbConfigureCenterSpan(handle.value, center, span)
    bb.bbConfigureSweepCoupling(handle.value, rbw, vbw, sweep_time,
                                    C.c_uint(BB_RBW_SHAPE_FLATTOP),
                                    C.c_uint(BB_NO_SPUR_REJECT))
    # Detector + escala log
    bb.bbConfigureAcquisition(handle.value, C.c_uint(BB_MIN_AND_MAX), C.c_uint(BB_LOG_SCALE))
        # Unidades de potencia
    bb.bbConfigureProcUnits(handle.value, C.c_uint(BB_POWER))

        # ----- Iniciar -----
    st = bb.bbInitiate(handle.value, C.c_uint(BB_SWEEPING), C.c_uint(0))
    if st != 0:
        raise RuntimeError(f"bbInitiate status {st}")
    return mode

        # ----- Consultar info del trazo -----
def capture_sweep(handle,max_retries=100, delay=0.01):
    trace_len = C.c_uint(0)
    bin_size = C.c_double(0)
    start_freq = C.c_double(0)
    st = bb.bbQueryTraceInfo(handle.value, C.byref(trace_len), C.byref(bin_size), C.byref(start_freq))
    if st != 0:
        raise RuntimeError(f"bbQueryTraceInfo status {st}")

    N = trace_len.value
    print(f"Trace: N={N}, start={start_freq.value:.2f} Hz, bin={bin_size.value:.3f} Hz")

        # ----- Buffers -----
    trace_min = (C.c_float * N)()
    trace_max = (C.c_float * N)()

    # ----- Capturar (bloqueante) -----
    for attempt in range(max_retries):
        st = bb.bbFetchTrace_32f(handle.value, N, trace_min, trace_max)
        if st == 0:
            # Datos válidos
            powers = np.frombuffer(trace_max, dtype=np.float32, count=N)
            freqs = start_freq.value + bin_size.value * np.arange(N, dtype=np.float64)
            freqs_int = np.round(freqs).astype(int)
            return freqs_int, powers
        elif st == 2:
            # Datos no listos, esperar
            time.sleep(delay)
        else:
            raise RuntimeError(f"bbFetchTrace_32f status {st}")



def capture_avg_sweep(handle, integration_time=3.0, delay=0.05):
    """
    Captura varias trazas durante integration_time segundos
    y aplica el modo de integración: average, max, o min.
    """
    start_time = time.time()
    all_powers = []
    freqs = None

    while time.time() - start_time < integration_time:
        try:
            freqs, powers = capture_sweep(handle)
            all_powers.append(powers)
        except RuntimeError as e:
            print("Error en sweep:", e)
        time.sleep(delay)

    if not all_powers:
        raise RuntimeError("No se pudieron capturar sweeps válidos")

    all_powers = np.vstack(all_powers)
    combined = np.mean(all_powers, axis=0)
    return freqs, combined
