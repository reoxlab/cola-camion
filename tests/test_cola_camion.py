"""Pruebas de cola-camion: geometría, formato y resultados físicos.

Se ejecutan con pytest en HAL tras la simulación y la extracción.
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.expanduser("~/cola-camion/sim"))
sys.path.insert(0, os.path.expanduser("~/cola-camion/render"))

from preparar_casos import (AREF_COMPLETA, LARGO_COLA, secciones)  # noqa: E402
from render import numero, tabla_color  # noqa: E402

BASE = os.path.expanduser("~/cola-camion")


def test_area_frontal():
    """El área frontal de la caja es 2,5 × 2,6 = 6,5 m2."""
    assert abs(AREF_COMPLETA - 6.5) < 1e-12


def test_cola_estrecha_a_12_grados():
    """La cola recorta cada lado 1,5·tan(12°) y alarga 1,5 m."""
    recorte = LARGO_COLA * math.tan(math.radians(12.0))
    ultima = secciones("cola")[-1]
    assert abs(ultima[0] - 7.5) < 1e-12
    assert abs(ultima[1] - (1.25 - recorte)) < 1e-12
    assert abs((ultima[3] - ultima[2]) - (2.6 - 2 * recorte)) < 1e-12


def test_trasera_cuadrada_sin_cola():
    """Sin cola la trasera conserva el ancho y alto completos."""
    ultima = secciones("cuadrada")[-1]
    assert ultima[0] == 6.0 and ultima[1] == 1.25
    assert abs((ultima[3] - ultima[2]) - 2.6) < 1e-12


def test_numero_coma_decimal():
    """El formato español usa coma decimal."""
    assert numero(0.62) == "0,62"
    assert numero(1234.5, 1) == "1234,5"


def test_tabla_color():
    """La tabla de color tiene 256 entradas y aclara con la velocidad."""
    tabla = tabla_color()
    assert tabla.shape == (256, 3)
    assert tabla[-1].sum() > tabla[0].sum()


def test_resultados_fisicos():
    """Cd en rangos físicos, la cola reduce y la fuerza es coherente."""
    ruta = os.path.join(BASE, "data", "resultados.json")
    if not os.path.exists(ruta):
        return
    r = json.load(open(ruta))
    assert 0.3 < r["cuadrada"]["cd_medio"] < 1.2
    assert 0.2 < r["cola"]["cd_medio"] < 1.1
    assert r["cola"]["cd_medio"] < r["cuadrada"]["cd_medio"]
    assert 0.0 < r["reduccion_cd_pct"] < 40.0
    # La presión de base es negativa (succión) en ambos casos.
    assert r["cuadrada"]["p_base_pa"] < 0
    assert r["cola"]["p_base_pa"] < 0
    # Fuerza coherente con Cd, rho, velocidad y área declaradas.
    for caso in ("cuadrada", "cola"):
        esperado = r[caso]["cd_medio"] * 0.5 * 1.225 * 25.0 ** 2 * 6.5
        assert abs(r[caso]["fuerza_n"] - esperado) < 1e-9
