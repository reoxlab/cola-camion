# cola-camion — Reox Lab

Vídeo corto (45,0 s, 1080×1920, 30 fps): el mismo camión con la
trasera cuadrada y con cola de barco a 90 km/h. ¿Cuánto arrastre
ahorra la cola? Modelado con OpenFOAM 14 en HAL.

Publicación prevista: miércoles 2 de junio de 2027, 19:00 CST, 5
redes + TikTok en tanda posterior. Textos en
`cola-camion-texto-publicacion.md` (en el workspace de Reox Lab),
pendientes de aprobación de Francisco. No programar nada sin su sí.

## Condiciones declaradas

- Camión simplificado: cabina en cuña + caja de carga de
  6,0 m × 2,6 m × 2,5 m, sin ruedas ni espejos, suelo móvil.
- Cola de barco: extensión de 1,5 m con paneles a 12° en techo,
  suelo y laterales.
- Aire: rho = 1,225 kg/m3, nu = 1,5e-5 m2/s. Crucero 25 m/s
  (90 km/h). Re basado en el alto de la caja: 4,3e6.
- simpleFoam RANS k-omega SST, medio camión con plano de simetría,
  mallas snappyHexMesh de 257 319 celdas (cuadrada) y 267 893
  (cola), checkMesh OK en ambas, 3 capas prismáticas.
- 700 iteraciones por caso; Cd promediado en las últimas 200
  (forceCoeffs). Área de referencia: frontal de la caja, 6,5 m2.
- Presión de base: media de p en las celdas 0,05–0,35 m detrás de
  la trasera, dentro del rectángulo de la base recortado 0,1 m.
- Inspección previa con ParaView (corte central, escala común
  0–32 m/s); la toma «el solver por dentro» es ese corte del caso
  cuadrado.
- Las partículas del vídeo se advectan sobre el campo medio RANS en
  cámara lenta; no es una simulación transitoria.

## Cifras medidas

| Trasera | Cd (media ± desv.) | Arrastre a 90 km/h | Presión de base |
|---|---|---|---|
| Cuadrada | 0,50 (0,498 ± 0,004) | 1 239 N | −88 Pa |
| Cola de barco | 0,41 (0,410 ± 0,005) | 1 019 N | −38 Pa |

- Reducción de Cd y de arrastre: 17,8 % (220 N menos a 90 km/h).
- La cola recupera presión en la base: de −88 Pa a −38 Pa
  (Cp de −0,23 a −0,10).

## Estructura

- `sim/preparar_casos.py` — genera STL y diccionarios de ambos casos.
- `sim/extraer.py` — Cd, fuerzas, presión de base y corte central.
- `sim/inspeccion_paraview.py` — cortes ParaView de inspección.
- `render/render.py` — render 9:16 con logo v2, pastilla OpenFOAM,
  perfiles de estela y tarjeta final. Música propia CC0 1.0, variante
  épica (hash md5 del slug módulo 3 = 0).
- `tests/test_cola_camion.py` — 6 pruebas (geometría, formato,
  resultados).
- `casos/cuadrada`, `casos/cola` — diccionarios y último tiempo
  conservado (700); la malla y los procesadores no van a git.

## Verificación v1.0.0 (2026-12-16)

- ffprobe: 1080×1920, 30 fps, 45,000 s, H.264 + AAC.
- Audio real: media −16,3 dB, máximo −0,9 dB (tema épica CC0).
- Fotogramas leídos: t=1, 8, 15, 22, 25, 30, 34, 39 y 43,5 s.
- Tests: 6/6 en verde en HAL.
- MD5 del máster: `b9e17572adc3d0cf25668afb69a7c28c`
  (`cola-camion-9x16-v100.mp4`, 18 879 534 bytes).
