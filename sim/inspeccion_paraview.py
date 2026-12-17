"""Inspección ParaView de cada caso: corte central coloreado por |U|.

Se ejecuta en HAL con Xvfb propio y el python3 del sistema (receta
parafoam-flujo-cfd.md): DISPLAY=:99 LIBGL_ALWAYS_SOFTWARE=1 python3 ...
Guarda data/paraview-<caso>.png y la toma «solver por dentro»
data/solver-dentro-<caso>.png con escala común 0–32 m/s.
"""
import os

from paraview.simple import (ColorBy, GetActiveViewOrCreate,
                             GetColorTransferFunction, GetScalarBar,
                             OpenFOAMReader, Render, SaveScreenshot, Show,
                             Slice)

BASE = os.path.expanduser("~/cola-camion")


def generar_corte(nombre, salida, ancho=1080, alto=760):
    """Lee el caso, corta por y=0,02 y guarda PNG con |U| en escala común.

    Parámetros: nombre del caso, ruta PNG y tamaño. Devuelve: nada;
    imprime el rango de componentes de U para cazar campos corruptos.
    El corte va a y=0,02 m porque y=0 es el plano de simetría.
    """
    caso = os.path.join(BASE, "casos", nombre)
    with open(os.path.join(caso, "camion.foam"), "w"):
        pass
    lector = OpenFOAMReader(FileName=os.path.join(caso, "camion.foam"))
    lector.MeshRegions = ["internalMesh"]
    lector.CellArrays = ["U", "p"]
    lector.SkipZeroTime = 1
    lector.UpdatePipeline()
    corte = Slice(Input=lector)
    corte.SliceType = "Plane"
    corte.SliceType.Origin = [0, 0.02, 0]
    corte.SliceType.Normal = [0, 1, 0]
    corte.UpdatePipeline()
    vista = GetActiveViewOrCreate("RenderView")
    vista.ViewSize = [ancho, alto]
    vista.BackgroundColorMode = "Single Color"
    vista.Background = [0.075, 0.075, 0.082]
    vista.OrientationAxesVisibility = 0
    pantalla = Show(corte, vista)
    ColorBy(pantalla, ("CELLS", "U", "Magnitude"))
    funcion = GetColorTransferFunction("U")
    funcion.RescaleTransferFunction(0.0, 32.0)
    barra = GetScalarBar(funcion, vista)
    barra.Title = "|U| [m/s]"
    barra.ComponentTitle = ""
    barra.Visibility = 1
    # Cámara fija idéntica en ambos casos (sin ResetCamera, que cambia
    # la escala entre la primera y la segunda captura).
    camara = vista.GetActiveCamera()
    camara.SetPosition(4.0, -20.0, 2.3)
    camara.SetFocalPoint(4.0, 0, 2.3)
    camara.SetViewUp(0, 0, 1)
    camara.SetParallelScale(3.4)
    Render()
    SaveScreenshot(salida, vista, ImageResolution=[ancho, alto])
    info = corte.GetCellDataInformation().GetArray("U")
    print(nombre, "rango U componentes:", info.GetRange(-1))


def main():
    """Genera inspección y toma del solver de ambos casos. Devuelve: nada."""
    os.makedirs(os.path.join(BASE, "data"), exist_ok=True)
    for nombre in ("cuadrada", "cola"):
        generar_corte(nombre,
                      os.path.join(BASE, "data", f"paraview-{nombre}.png"))
        generar_corte(nombre,
                      os.path.join(BASE, "data",
                                   f"solver-dentro-{nombre}.png"),
                      ancho=1000, alto=760)


if __name__ == "__main__":
    main()
