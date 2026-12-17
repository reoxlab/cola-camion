"""Renderiza el vídeo Reox Lab «cola-camion» (45,0 s, 1080×1920, 30 fps).

Usa los campos OpenFOAM extraídos (data/*.npz) con partículas
advectadas sobre el campo medio RANS (flujo en movimiento, cámara
lenta), perfiles de velocidad en la estela, logo v2 en cabecera,
pastilla «Modelado con OpenFOAM», fragmento de código fijo en el
núcleo técnico y tarjeta final. Música: tema propio CC0 variante
épica (hash md5 del slug módulo 3 = 0). Español y unidades SI.
"""
import json
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.expanduser("~/cola-camion/sim"))
from preparar_casos import secciones  # noqa: E402

BASE = os.path.expanduser("~/cola-camion")
ANCHO, ALTO, FPS, DURACION = 1080, 1920, 30, 45.0
VINO = (128, 0, 30)
DORADO = (204, 167, 87)
CARBON = (19, 19, 21)
BLANCO = (245, 242, 235)
GRIS = (170, 168, 160)
PANEL = (40, 290, 1040, 870)          # panel de simulación (1000×580)
X_MIN, X_MAX = -2.6, 10.6             # ventana del campo en metros
Z_MIN, Z_MAX = -0.15, 4.65
V_MAX_ESCALA = 32.0                   # m/s, escala común de color
rng = np.random.default_rng(20270602)


def fuente(tamano, negrita=False):
    """Carga Montserrat en el tamaño pedido. Devuelve: ImageFont."""
    ruta = os.path.expanduser("~/.fonts/Montserrat-Variable.ttf")
    f = ImageFont.truetype(ruta, tamano)
    try:
        f.set_variation_by_name("ExtraBold" if negrita else "Medium")
    except Exception:
        pass
    return f


def numero(valor, decimales=2):
    """Formatea un número con coma decimal en español. Devuelve: texto."""
    return f"{valor:.{decimales}f}".replace(".", ",")


def tabla_color():
    """Tabla de color velocidad 0–32 m/s: vino-naranja-dorado-blanco.

    Devuelve: arreglo (256, 3) uint8.
    """
    paradas = [(0.0, (30, 8, 40)), (0.25, (128, 0, 30)),
               (0.5, (205, 80, 20)), (0.75, (240, 180, 60)),
               (1.0, (252, 250, 240))]
    tabla = np.zeros((256, 3))
    for i in range(256):
        t = i / 255.0
        for (t1, c1), (t2, c2) in zip(paradas, paradas[1:]):
            if t1 <= t <= t2:
                f = (t - t1) / max(t2 - t1, 1e-9)
                tabla[i] = [c1[k] + f * (c2[k] - c1[k]) for k in range(3)]
                break
    return tabla.astype(np.uint8)


TABLA = tabla_color()


def imagen_campo(datos):
    """Convierte el campo |U| del corte a imagen RGB del panel.

    Parámetros: dict del .npz. Devuelve: Image del tamaño del panel
    con escala común 0–32 m/s; el interior del camión va en vino.
    """
    xs, zs = datos["x"], datos["z"]
    ix = (xs >= X_MIN) & (xs <= X_MAX)
    iz = (zs >= Z_MIN) & (zs <= Z_MAX)
    vel = datos["velocidad"][np.ix_(iz, ix)]
    dentro = datos["dentro"][np.ix_(iz, ix)]
    idx = np.clip(vel / V_MAX_ESCALA, 0, 1)
    rgb = TABLA[(idx * 255).astype(np.uint8)]
    rgb[dentro] = (70, 10, 26)
    img = Image.fromarray(np.flipud(rgb))
    return img.resize((PANEL[2] - PANEL[0], PANEL[3] - PANEL[1]),
                      Image.BILINEAR)


def muestrear(datos, px, pz):
    """Interpola (ux, uz) del campo en puntos (px, pz) en metros.

    Devuelve: tupla de arreglos (ux, uz) en m/s, bilineal.
    """
    xs, zs = datos["x"], datos["z"]
    fx = np.clip((px - xs[0]) / (xs[1] - xs[0]), 0, len(xs) - 1.001)
    fz = np.clip((pz - zs[0]) / (zs[1] - zs[0]), 0, len(zs) - 1.001)
    ix, iz = fx.astype(int), fz.astype(int)
    tx, tz = fx - ix, fz - iz

    def interp(campo):
        """Bilineal de un campo 2D en los índices ya calculados."""
        return ((campo[iz, ix] * (1 - tx) + campo[iz, ix + 1] * tx) * (1 - tz)
                + (campo[iz + 1, ix] * (1 - tx)
                   + campo[iz + 1, ix + 1] * tx) * tz)

    return interp(datos["ux"]), interp(datos["uz"])


class Particulas:
    """Partículas trazadoras advectadas sobre el campo medio RANS."""

    def __init__(self, datos, n=1500):
        """Siembra n partículas al azar en la ventana visible."""
        self.datos = datos
        self.x = rng.uniform(X_MIN, X_MAX, n)
        self.z = rng.uniform(0.05, Z_MAX, n)
        self.edad = rng.uniform(0, 10, n)

    def avanzar(self, dt_video):
        """Avanza las partículas un fotograma en cámara lenta.

        Parámetros: dt del vídeo en s. El factor 0,09 declara la
        cámara lenta (el cruce real dura ~0,5 s). Las que salen o
        envejecen renacen en la entrada. Devuelve: nada.
        """
        dt = dt_video * 0.09
        ux, uz = muestrear(self.datos, self.x, self.z)
        self.x = self.x + ux * dt
        self.z = np.clip(self.z + uz * dt, 0.02, Z_MAX)
        self.edad += dt_video
        renacer = (self.x > X_MAX) | (self.edad > 14.0)
        n = int(renacer.sum())
        if n:
            self.x[renacer] = rng.uniform(X_MIN, X_MIN + 0.4, n)
            self.z[renacer] = rng.uniform(0.05, Z_MAX, n)
            self.edad[renacer] = 0.0

    def dibujar(self, dibujo):
        """Dibuja las partículas como puntos blancos sobre el panel."""
        px = PANEL[0] + (self.x - X_MIN) / (X_MAX - X_MIN) * (PANEL[2] - PANEL[0])
        pz = PANEL[3] - (self.z - Z_MIN) / (Z_MAX - Z_MIN) * (PANEL[3] - PANEL[1])
        for x, y in zip(px, pz):
            dibujo.ellipse([x - 2.2, y - 2.2, x + 2.2, y + 2.2],
                           fill=(255, 255, 255))


def a_panel(x_m, z_m):
    """Convierte metros del campo a píxeles del panel. Devuelve: (px, py)."""
    px = PANEL[0] + (x_m - X_MIN) / (X_MAX - X_MIN) * (PANEL[2] - PANEL[0])
    py = PANEL[3] - (z_m - Z_MIN) / (Z_MAX - Z_MIN) * (PANEL[3] - PANEL[1])
    return px, py


def dibujar_camion(dibujo, caso):
    """Dibuja el perfil lateral del camión y la línea del suelo.

    Parámetros: dibujo y caso ('cuadrada'/'cola'). Devuelve: nada.
    El perfil sale de las mismas secciones del STL simulado.
    """
    secs = secciones(caso)
    puntos = [a_panel(s[0], s[3]) for s in secs]
    puntos += [a_panel(s[0], s[2]) for s in secs[::-1]]
    dibujo.polygon(puntos, fill=(70, 10, 26), outline=DORADO, width=5)
    # Ventana de la cabina.
    dibujo.polygon([a_panel(-1.35, 1.45), a_panel(-0.95, 2.1),
                    a_panel(-0.25, 2.1), a_panel(-0.25, 1.45)],
                   outline=(240, 220, 180), width=3)
    # Suelo.
    _x, y_suelo = a_panel(0, 0.0)
    dibujo.line([PANEL[0], y_suelo, PANEL[2], y_suelo],
                fill=(220, 220, 215), width=4)


def texto_centrado(dibujo, y, texto, fnt, color=BLANCO):
    """Escribe una línea centrada a la altura y. Devuelve: nada."""
    ancho = dibujo.textlength(texto, font=fnt)
    dibujo.text(((ANCHO - ancho) / 2, y), texto, font=fnt, fill=color)


def cabecera(img, logo):
    """Dibuja logo v2, REOX LAB y pastilla de herramienta. Devuelve: nada."""
    dibujo = ImageDraw.Draw(img)
    img.paste(logo, (36, 24), logo)
    dibujo.text((152, 38), "REOX LAB", font=fuente(56, True), fill=BLANCO)
    dibujo.rounded_rectangle([152, 108, 632, 156], 24, fill=VINO)
    dibujo.text((176, 118), "Modelado con OpenFOAM",
                font=fuente(30, True), fill=(255, 235, 200))


def escala_color(dibujo, x=40, y=890):
    """Dibuja la barra de escala común |U| 0–32 m/s. Devuelve: nada."""
    for i in range(300):
        color = tuple(TABLA[int(i / 300 * 255)])
        dibujo.line([x + i, y, x + i, y + 22], fill=color, width=1)
    dibujo.text((x, y + 28), "0", font=fuente(28), fill=GRIS)
    dibujo.text((x + 110, y + 28), "|U| (m/s)", font=fuente(28), fill=GRIS)
    dibujo.text((x + 262, y + 28), "32", font=fuente(28), fill=GRIS)


def perfil_estela(datos, x_m=9.0):
    """Perfil u(z) en la estela a x = 9,0 m. Devuelve: (z, u) en SI."""
    ix = int(np.argmin(np.abs(datos["x"] - x_m)))
    return datos["z"], datos["ux"][:, ix]


def dibujar_perfiles(dibujo, series, caja=(40, 980, 1040, 1290)):
    """Grafica perfiles de velocidad en la estela (x = 9,0 m).

    Parámetros: series = lista de (z, u, color, etiqueta), una sola
    escala. Devuelve: nada.
    """
    x0, y0, x1, y1 = caja
    dibujo.rounded_rectangle(caja, 18, fill=(28, 28, 32), outline=(70, 70, 76))
    dibujo.text((x0 + 24, y0 + 16),
                "Perfil de velocidad en la estela (x = 9,0 m)",
                font=fuente(32, True), fill=BLANCO)
    gx0, gy0, gx1, gy1 = x0 + 90, y0 + 150, x1 - 40, y1 - 56
    for u_ref in (0, 10, 20, 30):
        gx = gx0 + u_ref / 32.0 * (gx1 - gx0)
        dibujo.line([gx, gy0, gx, gy1], fill=(60, 60, 66), width=1)
        dibujo.text((gx - 14, gy1 + 8), str(u_ref), font=fuente(26), fill=GRIS)
    dibujo.text((gx1 - 110, y0 + 16), "u (m/s)", font=fuente(26), fill=GRIS)
    for z, u, color, _etiqueta in series:
        puntos = []
        for zz, uu in zip(z, u):
            if 0.0 <= zz <= 4.5:
                puntos.append((gx0 + np.clip(uu, 0, 32) / 32.0 * (gx1 - gx0),
                               gy0 + (4.5 - zz) / 4.5 * (gy1 - gy0)))
        dibujo.line(puntos, fill=color, width=5)
    ly = y0 + 56
    for _z, _u, color, etiqueta in series:
        dibujo.line([x0 + 24, ly + 14, x0 + 74, ly + 14], fill=color, width=6)
        dibujo.text((x0 + 86, ly), etiqueta, font=fuente(30, True), fill=color)
        ly += 42


def tarjeta_final(img, logo_grande):
    """Tarjeta de suscripción de los últimos 3 s. Devuelve: nada."""
    dibujo = ImageDraw.Draw(img)
    dibujo.rectangle([0, 0, ANCHO, ALTO], fill=VINO)
    img.paste(logo_grande, ((ANCHO - 300) // 2, 520), logo_grande)
    texto_centrado(dibujo, 880, "¡Suscríbete!", fuente(96, True), DORADO)
    texto_centrado(dibujo, 1020, "Ciencia y tecnología sin humo",
                   fuente(46, True), BLANCO)
    texto_centrado(dibujo, 1100, "@reoxlab", fuente(54, True), DORADO)
    texto_centrado(dibujo, 1220, "Comenta COLA y te paso el recurso",
                   fuente(36), (240, 220, 200))


def cargar_logo(tamano):
    """Carga el logo v2 dorado con máscara circular. Devuelve: Image."""
    logo = Image.open(os.path.join(BASE, "assets", "avatar-v2-dorado.png"))
    logo = logo.convert("RGBA").resize((tamano, tamano))
    mascara = Image.new("L", (tamano, tamano), 0)
    ImageDraw.Draw(mascara).ellipse([0, 0, tamano, tamano], fill=255)
    logo.putalpha(mascara)
    return logo


def main():
    """Renderiza los 1350 fotogramas y muxa la música. Devuelve: nada."""
    resultados = json.load(open(os.path.join(BASE, "data", "resultados.json")))
    datos = {c: dict(np.load(os.path.join(BASE, "data", f"{c}.npz")))
             for c in ("cuadrada", "cola")}
    campos = {c: imagen_campo(datos[c]) for c in datos}
    particulas = {c: Particulas(datos[c]) for c in datos}
    logo = cargar_logo(104)
    logo_grande = cargar_logo(300)
    solver = {}
    for c in ("cuadrada", "cola"):
        ruta = os.path.join(BASE, "data", f"solver-dentro-{c}.png")
        if os.path.exists(ruta):
            cruda = Image.open(ruta).convert("RGB")
            # Recorta las franjas grises superior/inferior de ParaView.
            solver[c] = (cruda.crop((0, 0, int(cruda.width * 0.88),
                                     int(cruda.height * 0.76)))
                         .resize((PANEL[2] - PANEL[0], PANEL[3] - PANEL[1])))

    cd_c = resultados["cuadrada"]["cd_medio"]
    cd_t = resultados["cola"]["cd_medio"]
    f_c = resultados["cuadrada"]["fuerza_n"]
    f_t = resultados["cola"]["fuerza_n"]
    reduccion = resultados["reduccion_cd_pct"]
    ahorro = resultados["ahorro_fuerza_n"]
    p_c = resultados["cuadrada"]["p_base_pa"]
    p_t = resultados["cola"]["p_base_pa"]
    celdas = resultados["cola"]["celdas_totales"]

    salida = os.path.join(BASE, "cola-camion-9x16-v100.mp4")
    musica = os.path.join(BASE, "assets", "reoxlab-tema-epica-45s-norm.wav")
    proceso = subprocess.Popen(
        ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{ANCHO}x{ALTO}", "-r", str(FPS), "-i", "-",
         "-i", musica, "-t", str(DURACION),
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
         "-preset", "medium", "-c:a", "aac", "-b:a", "192k",
         "-shortest", salida],
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL)

    total = int(FPS * DURACION)
    for fotograma in range(total):
        t = fotograma / FPS
        for p in particulas.values():
            p.avanzar(1.0 / FPS)
        img = Image.new("RGB", (ANCHO, ALTO), CARBON)
        dibujo = ImageDraw.Draw(img)

        if t >= 42.0:
            tarjeta_final(img, logo_grande)
            proceso.stdin.write(img.tobytes())
            continue

        cabecera(img, logo)
        dibujo = ImageDraw.Draw(img)

        # Caso principal según el tramo del esqueleto maestro.
        if t < 10.0:
            principal, mezcla = "cuadrada", 0.0
        elif t < 12.0:
            mezcla = (t - 10.0) / 2.0
            principal = "cola" if mezcla > 0.5 else "cuadrada"
        elif t < 26.0:
            principal, mezcla = "cola", 1.0
        elif t < 36.0:
            # Contraste: alterna cada 2,5 s con la misma escala.
            principal = ("cuadrada" if int((t - 26.0) // 2.5) % 2 == 0
                         else "cola")
            mezcla = 0.0 if principal == "cuadrada" else 1.0
        else:
            principal, mezcla = "cola", 1.0

        # Panel de simulación (o toma del solver en el núcleo técnico).
        # Toma del solver con el caso cuadrado: en el corte de la cola
        # ParaView tiñe el interior hueco por las celdas vecinas al
        # plano de simetría y se lee como caja abierta.
        if 20.0 <= t < 24.0 and "cuadrada" in solver:
            img.paste(solver["cuadrada"], (PANEL[0], PANEL[1]))
            dibujo = ImageDraw.Draw(img)
            dibujo.rounded_rectangle([PANEL[0] + 20, PANEL[1] + 18,
                                      PANEL[0] + 470, PANEL[1] + 78],
                                     16, fill=(0, 0, 0))
            dibujo.text((PANEL[0] + 40, PANEL[1] + 30), "El solver por dentro",
                        font=fuente(36, True), fill=DORADO)
        else:
            if 10.0 <= t < 12.0:
                campo = Image.blend(campos["cuadrada"], campos["cola"], mezcla)
            else:
                campo = campos[principal]
            img.paste(campo, (PANEL[0], PANEL[1]))
            dibujo = ImageDraw.Draw(img)
            particulas[principal].dibujar(dibujo)
            dibujar_camion(dibujo, principal)
            etiqueta = ("TRASERA CUADRADA" if principal == "cuadrada"
                        else "CON COLA DE BARCO")
            ancho_et = dibujo.textlength(etiqueta, font=fuente(36, True))
            dibujo.rounded_rectangle([PANEL[0] + 20, PANEL[1] + 18,
                                      PANEL[0] + 60 + ancho_et,
                                      PANEL[1] + 78], 16, fill=(0, 0, 0))
            dibujo.text((PANEL[0] + 40, PANEL[1] + 30), etiqueta,
                        font=fuente(36, True), fill=DORADO)
            # Flecha de viento.
            dibujo.line([PANEL[0] + 30, PANEL[3] - 46, PANEL[0] + 170,
                         PANEL[3] - 46], fill=BLANCO, width=5)
            dibujo.polygon([(PANEL[0] + 170, PANEL[3] - 58),
                            (PANEL[0] + 170, PANEL[3] - 34),
                            (PANEL[0] + 196, PANEL[3] - 46)], fill=BLANCO)
            dibujo.text((PANEL[0] + 30, PANEL[3] - 104), "90 km/h",
                        font=fuente(34, True), fill=BLANCO)
        escala_color(dibujo)

        # Textos por tramo: una cifra por plano.
        if t < 3.0:
            texto_centrado(dibujo, 196, "¿La cola ahorra arrastre?",
                           fuente(62, True))
            texto_centrado(dibujo, 1360, "El mismo camión, la misma carretera.",
                           fuente(44, True))
            texto_centrado(dibujo, 1430,
                           "Al final: el % exacto que se ahorra.",
                           fuente(44, True), DORADO)
        elif t < 10.0:
            texto_centrado(dibujo, 196, "Trasera cuadrada: la estela manda",
                           fuente(54, True))
            if t < 6.5:
                texto_centrado(dibujo, 1360,
                               "Caja de 6,0 × 2,6 × 2,5 m a 90 km/h",
                               fuente(44, True))
                texto_centrado(dibujo, 1430,
                               "Detrás queda una zona de baja presión",
                               fuente(44, True), DORADO)
            else:
                texto_centrado(dibujo, 1350,
                               f"Cd sin cola = {numero(cd_c)}",
                               fuente(64, True), DORADO)
                texto_centrado(dibujo, 1440,
                               f"Presión en la base: {numero(p_c, 0)} Pa",
                               fuente(42))
        elif t < 20.0:
            texto_centrado(dibujo, 196, "Cola de barco: 1,5 m a 12°",
                           fuente(58, True))
            zc, uc = perfil_estela(datos["cuadrada"])
            zt, ut = perfil_estela(datos["cola"])
            dibujar_perfiles(dibujo, [(zc, uc, (255, 150, 80), "cuadrada"),
                                      (zt, ut, (120, 200, 255), "con cola")])
            if t >= 16.0:
                texto_centrado(dibujo, 1360,
                               "La estela se estrecha detrás de la cola",
                               fuente(42, True), DORADO)
        elif t < 24.0:
            texto_centrado(dibujo, 196, "Así se midió", fuente(58, True))
            codigo = [
                "application     simpleFoam;",
                "RAS { model kOmegaSST; }",
                "nu              1.5e-5;  // aire",
                "inlet  U = (25 0 0) m/s",
                f"// malla: {celdas // 1000} mil celdas/caso",
            ]
            dibujo.rounded_rectangle([40, 980, 1040, 1290], 18,
                                     fill=(24, 24, 28), outline=(70, 70, 76))
            y = 1010
            for linea in codigo:
                dibujo.text((76, y), linea, font=fuente(36, True),
                            fill=(190, 230, 190))
                y += 50
            texto_centrado(dibujo, 1360,
                           "Medio camión con simetría · suelo móvil",
                           fuente(42, True), DORADO)
        elif t < 36.0:
            if t < 26.0:
                texto_centrado(dibujo, 196, "Y eso no es lo peor…",
                               fuente(62, True), DORADO)
                texto_centrado(dibujo, 1360,
                               "Mira la presión que chupa la trasera",
                               fuente(46, True))
            else:
                texto_centrado(dibujo, 196, "Misma escala, dos estelas",
                               fuente(58, True))
                zc, uc = perfil_estela(datos["cuadrada"])
                zt, ut = perfil_estela(datos["cola"])
                dibujar_perfiles(dibujo,
                                 [(zc, uc, (255, 150, 80), "cuadrada"),
                                  (zt, ut, (120, 200, 255), "con cola")])
                if t >= 33.0:
                    texto_centrado(
                        dibujo, 1360,
                        f"Base: {numero(p_c, 0)} Pa → {numero(p_t, 0)} Pa",
                        fuente(52, True), DORADO)
        else:
            texto_centrado(dibujo, 196, "Veredicto", fuente(62, True))
            texto_centrado(dibujo, 1010,
                           f"Sin cola: Cd = {numero(cd_c)} · "
                           f"{numero(f_c, 0)} N",
                           fuente(48, True), (255, 150, 80))
            texto_centrado(dibujo, 1082,
                           f"Con cola: Cd = {numero(cd_t)} · "
                           f"{numero(f_t, 0)} N",
                           fuente(48, True), (120, 200, 255))
            texto_centrado(dibujo, 1170,
                           f"−{numero(reduccion, 1)} % de arrastre",
                           fuente(88, True), DORADO)
            texto_centrado(dibujo, 1272,
                           f"{numero(ahorro, 0)} N menos a 90 km/h",
                           fuente(46, True))
            texto_centrado(dibujo, 1332,
                           "Cd medido con OpenFOAM, no copiado",
                           fuente(38), GRIS)

        texto_centrado(dibujo, 1492, "Música propia CC0 1.0",
                       fuente(30), GRIS)
        proceso.stdin.write(img.tobytes())
        if fotograma % 150 == 0:
            print(f"fotograma {fotograma}/{total}", flush=True)

    proceso.stdin.close()
    proceso.wait()
    print("salida:", salida, "codigo", proceso.returncode)


if __name__ == "__main__":
    main()
