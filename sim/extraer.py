"""Extrae coeficientes, presión de base y el corte central de cada caso.

Lee forceCoeffs (Cd promediado en las últimas 200 iteraciones) y el
último tiempo reconstruido. La presión de base es la media de p en las
celdas justo detrás de la trasera (0,05–0,35 m aguas abajo, dentro del
rectángulo de la base recortado 0,1 m). Guarda la malla regular del
plano y≈0 (Ux, Uz, |U|, p) en data/<caso>.npz para el render.
Unidades SI: m, m/s, Pa, N.
"""
import json
import math
import os
import re
import sys

import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.expanduser("~/cola-camion/sim"))
from preparar_casos import (AREF_COMPLETA, ANGULO_COLA, LARGO_CAJA,  # noqa: E402
                            LARGO_COLA, RHO, VELOCIDAD, secciones)

BASE = os.path.expanduser("~/cola-camion")


def leer_campo_escalar(ruta):
    """Lee el internalField no uniforme escalar. Devuelve: arreglo."""
    texto = open(ruta).read()
    bloque = re.search(
        r"internalField\s+nonuniform\s+List<scalar>\s+\d+\s*\((.*?)\)\s*;",
        texto, re.S)
    return np.fromstring(bloque.group(1), sep=" ")


def leer_campo_vector(ruta):
    """Lee el internalField no uniforme vectorial. Devuelve: (n, 3)."""
    texto = open(ruta).read()
    bloque = re.search(
        r"internalField\s+nonuniform\s+List<vector>\s+\d+\s*\((.*?)\)\s*;",
        texto, re.S)
    numeros = np.fromstring(
        bloque.group(1).replace("(", " ").replace(")", " "), sep=" ")
    return numeros.reshape(-1, 3)


def leer_fuerzas(caso):
    """Promedia Cd en las últimas 200 iteraciones de forceCoeffs.

    Parámetros: ruta del caso. Devuelve: dict con Cd medio, final,
    desviación, Cl medio, muestras e iteraciones totales.
    """
    ruta = os.path.join(caso, "postProcessing", "fuerzas", "0",
                        "forceCoeffs.dat")
    datos = np.loadtxt(ruta, comments="#")
    tramo = datos[datos[:, 0] >= datos[-1, 0] - 200]
    return {
        "cd_medio": float(tramo[:, 2].mean()),
        "cd_final": float(datos[-1, 2]),
        "cd_desv": float(tramo[:, 2].std()),
        "cl_medio": float(tramo[:, 3].mean()),
        "muestras": int(len(tramo)),
        "iteraciones": int(datos[-1, 0]),
    }


def dentro_camion(gx, gz, caso):
    """Máscara del interior del camión en el plano central y=0.

    Parámetros: mallas gx, gz en metros y caso. Devuelve: booleano
    con el perfil lateral (cabina, caja y cola si la hay) interpolado
    por secciones.
    """
    secs = secciones(caso)
    z_inf = np.full(gx.shape, np.nan)
    z_sup = np.full(gx.shape, np.nan)
    for (x0, _w0, a0, b0), (x1, _w1, a1, b1) in zip(secs, secs[1:]):
        tramo = (gx >= x0) & (gx <= x1)
        f = np.where(tramo, (gx - x0) / max(x1 - x0, 1e-9), 0.0)
        z_inf = np.where(tramo, a0 + f * (a1 - a0), z_inf)
        z_sup = np.where(tramo, b0 + f * (b1 - b0), z_sup)
    return (gz >= z_inf) & (gz <= z_sup)


def extraer_corte(caso, nombre):
    """Interpola el plano y≈0 y mide la presión de base.

    Parámetros: ruta del caso y nombre ('cuadrada'/'cola'). Devuelve:
    dict con tiempo, celdas, extremos de |U| y p, y presión de base
    media en Pa con su Cp. Guarda data/<nombre>.npz.
    """
    tiempos = sorted(int(d) for d in os.listdir(caso)
                     if d.isdigit() and int(d) > 0)
    t = str(tiempos[-1])
    centros = np.column_stack([
        leer_campo_escalar(os.path.join(caso, t, eje))
        for eje in ("Ccx", "Ccy", "Ccz")])
    u = leer_campo_vector(os.path.join(caso, t, "U"))
    p = leer_campo_escalar(os.path.join(caso, t, "p")) * RHO

    # Presión de base: celdas justo detrás de la trasera.
    x_base, w_base, z0_base, z1_base = secciones(nombre)[-1]
    zona = ((centros[:, 0] > x_base + 0.05) & (centros[:, 0] < x_base + 0.35)
            & (centros[:, 1] < w_base - 0.1)
            & (centros[:, 2] > z0_base + 0.1)
            & (centros[:, 2] < z1_base - 0.1))
    p_base = float(p[zona].mean())
    q = 0.5 * RHO * VELOCIDAD ** 2

    # Vecino más cercano en 3D desde y=0,05 m: con solo las celdas de
    # y<0,04 el corte sale a rayas porque son muy pocas.
    cerca = centros[:, 1] < 0.4
    arbol = cKDTree(centros[cerca])
    xs = np.arange(-3.0, 16.01, 0.04)
    zs = np.arange(0.0, 5.01, 0.04)
    gx, gz = np.meshgrid(xs, zs)
    _, idx = arbol.query(np.column_stack(
        [gx.ravel(), np.full(gx.size, 0.05), gz.ravel()]))
    sel = np.where(cerca)[0][idx]
    ux = u[sel, 0].reshape(gx.shape)
    uz = u[sel, 2].reshape(gx.shape)
    presion = p[sel].reshape(gx.shape)
    dentro = dentro_camion(gx, gz, nombre)
    ux[dentro] = 0.0
    uz[dentro] = 0.0
    velocidad = np.hypot(ux, uz)

    os.makedirs(os.path.join(BASE, "data"), exist_ok=True)
    np.savez_compressed(
        os.path.join(BASE, "data", f"{nombre}.npz"),
        x=xs, z=zs, ux=ux, uz=uz, velocidad=velocidad,
        presion=presion, dentro=dentro)
    return {"tiempo": int(t), "celdas_corte": int(cerca.sum()),
            "celdas_totales": int(len(centros)),
            "umax": float(velocidad.max()), "pmin": float(presion.min()),
            "pmax": float(presion.max()),
            "p_base_pa": p_base, "cp_base": p_base / q,
            "celdas_base": int(zona.sum())}


def main():
    """Extrae ambos casos y escribe data/resultados.json. Devuelve: nada."""
    resultados = {}
    for nombre in ("cuadrada", "cola"):
        caso = os.path.join(BASE, "casos", nombre)
        fuerzas = leer_fuerzas(caso)
        corte = extraer_corte(caso, nombre)
        fuerza = (fuerzas["cd_medio"] * 0.5 * RHO * VELOCIDAD ** 2
                  * AREF_COMPLETA)
        resultados[nombre] = {**fuerzas, **corte,
                              "aref_m2": AREF_COMPLETA, "fuerza_n": fuerza}
        print(nombre, json.dumps(resultados[nombre], indent=1))
    cd_c = resultados["cuadrada"]["cd_medio"]
    cd_t = resultados["cola"]["cd_medio"]
    resultados["reduccion_cd_pct"] = 100.0 * (cd_c - cd_t) / cd_c
    resultados["ahorro_fuerza_n"] = (resultados["cuadrada"]["fuerza_n"]
                                     - resultados["cola"]["fuerza_n"])
    resultados["condiciones"] = {
        "caja_m": [6.0, 2.6, 2.5], "cola_m": LARGO_COLA,
        "angulo_cola_grados": ANGULO_COLA, "velocidad_ms": VELOCIDAD,
        "velocidad_kmh": VELOCIDAD * 3.6, "rho_kgm3": RHO,
        "nu_m2s": 1.5e-5,
        "re_alto": VELOCIDAD * 2.6 / 1.5e-5,
        "modelo": "simpleFoam RANS k-omega SST, medio camion con simetria, "
                  "suelo movil, sin ruedas ni espejos"}
    with open(os.path.join(BASE, "data", "resultados.json"), "w") as f:
        json.dump(resultados, f, indent=1)
    print("reduccion Cd %", resultados["reduccion_cd_pct"],
          "ahorro N", resultados["ahorro_fuerza_n"],
          "largo caja", LARGO_CAJA, "q Pa", 0.5 * RHO * VELOCIDAD ** 2,
          "pi", math.pi)


if __name__ == "__main__":
    main()
