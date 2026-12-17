"""Prepara los casos OpenFOAM del camión con y sin cola de barco.

Geometría declarada y simplificada: cabina en cuña + caja de carga de
6,0 m × 2,6 m × 2,5 m, sin ruedas ni espejos, sobre suelo móvil.
Se modela medio camión (plano de simetría y=0). La cola de barco es
una extensión de 1,5 m con paneles a 12 grados en techo, suelo y
laterales. Crucero a 25 m/s (90 km/h). Unidades SI en todo.
"""
import math
import os
import shutil

VELOCIDAD = 25.0          # m/s (90 km/h)
NU = 1.5e-5               # m2/s, aire a ~20 °C
RHO = 1.225               # kg/m3
LARGO_CAJA = 6.0          # m
ALTO_CAJA = 2.6           # m
ANCHO_CAJA = 2.5          # m
Z_SUELO_CAJA = 0.45       # m, altura libre bajo la caja
LARGO_COLA = 1.5          # m
ANGULO_COLA = 12.0        # grados de inclinación de los paneles
AREF_COMPLETA = ANCHO_CAJA * ALTO_CAJA   # 6,5 m2, área frontal de la caja


def secciones(caso):
    """Secciones transversales del medio camión a lo largo de x.

    Parámetros: caso = 'cuadrada' o 'cola'. Devuelve: lista de tuplas
    (x, semiancho, z_inferior, z_superior) en metros. La primera es el
    morro de la cabina, la tercera el frente de la caja y la última la
    trasera (cuadrada o el extremo estrecho de la cola de barco).
    """
    z_sup = Z_SUELO_CAJA + ALTO_CAJA
    lista = [
        (-1.7, 1.05, 0.40, 1.50),    # morro de la cabina
        (-0.9, 1.15, 0.35, 2.25),    # parabrisas inclinado
        (0.0, ANCHO_CAJA / 2, Z_SUELO_CAJA, z_sup),   # frente de la caja
        (LARGO_CAJA, ANCHO_CAJA / 2, Z_SUELO_CAJA, z_sup),  # trasera
    ]
    if caso == "cola":
        recorte = LARGO_COLA * math.tan(math.radians(ANGULO_COLA))
        lista.append((LARGO_CAJA + LARGO_COLA,
                      ANCHO_CAJA / 2 - recorte,
                      Z_SUELO_CAJA + recorte,
                      z_sup - recorte))
    return lista


def esquinas(seccion):
    """Esquinas de una sección rectangular del medio camión.

    Parámetros: tupla (x, semiancho, z_inf, z_sup). Devuelve: lista de
    4 puntos (x, y, z): inferior-centro, inferior-lateral,
    superior-lateral y superior-centro.
    """
    x, w, z0, z1 = seccion
    return [(x, 0.0, z0), (x, w, z0), (x, w, z1), (x, 0.0, z1)]


def normal_triangulo(p1, p2, p3):
    """Normal unitaria de un triángulo. Devuelve: tupla (nx, ny, nz)."""
    ux, uy, uz = (p2[i] - p1[i] for i in range(3))
    vx, vy, vz = (p3[i] - p1[i] for i in range(3))
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    norma = math.sqrt(nx * nx + ny * ny + nz * nz)
    if norma == 0.0:
        return (0.0, 0.0, 1.0)
    return (nx / norma, ny / norma, nz / norma)


def escribir_stl(ruta, caso):
    """Escribe el STL ASCII del medio camión (abierto en y=0, simetría).

    Parámetros: ruta de salida y caso ('cuadrada'/'cola'). Devuelve:
    número de triángulos. Cada cara se orienta hacia afuera usando un
    punto interior de referencia del sólido.
    """
    secs = [esquinas(s) for s in secciones(caso)]
    interior = (2.0, 0.4, 1.7)
    caras = []
    # Tapas: morro (primera sección) y trasera (última).
    caras.append(secs[0][::-1])
    caras.append(secs[-1])
    # Piel entre secciones: suelo, lateral y techo (no la cara y=0).
    for a, b in zip(secs, secs[1:]):
        for i in (0, 1, 2):
            j = i + 1
            caras.append([a[i], b[i], b[j], a[j]])
    triangulos = []
    for cara in caras:
        for tri in ((cara[0], cara[1], cara[2]), (cara[0], cara[2], cara[3])):
            centroide = tuple(sum(p[k] for p in tri) / 3.0 for k in range(3))
            n = normal_triangulo(*tri)
            hacia_fuera = tuple(centroide[k] - interior[k] for k in range(3))
            if sum(n[k] * hacia_fuera[k] for k in range(3)) < 0:
                tri = (tri[0], tri[2], tri[1])
                n = normal_triangulo(*tri)
            triangulos.append((n, tri))
    with open(ruta, "w") as f:
        f.write("solid camion\n")
        for n, tri in triangulos:
            f.write(f" facet normal {n[0]:.6e} {n[1]:.6e} {n[2]:.6e}\n  outer loop\n")
            for p in tri:
                f.write(f"   vertex {p[0]:.6e} {p[1]:.6e} {p[2]:.6e}\n")
            f.write("  endloop\n endfacet\n")
        f.write("endsolid camion\n")
    return len(triangulos)


def escribir(ruta, contenido):
    """Escribe un archivo creando sus carpetas. Devuelve: nada."""
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "w") as f:
        f.write(contenido)


def cabecera(clase, objeto):
    """Cabecera FoamFile estándar. Devuelve: texto del encabezado."""
    return f"""FoamFile
{{
    version     2.0;
    format      ascii;
    class       {clase};
    object      {objeto};
}}
"""


def preparar_caso(base, caso):
    """Crea el caso OpenFOAM completo de una trasera.

    Parámetros: base = raíz del proyecto, caso = 'cuadrada' o 'cola'.
    Devuelve: ruta del caso. Dominio x en [-10, 24] m, y en [0, 8] m
    con simetría en y=0, z en [0, 10] m con suelo móvil a 25 m/s.
    Aref en forceCoeffs es la mitad (3,25 m2) porque se modela medio
    camión: así el Cd leído ya es el del camión completo.
    """
    ruta_caso = os.path.join(base, "casos", caso)
    if os.path.exists(ruta_caso):
        shutil.rmtree(ruta_caso)
    os.makedirs(os.path.join(ruta_caso, "constant", "triSurface"))
    n_tri = escribir_stl(
        os.path.join(ruta_caso, "constant", "triSurface", "camion.stl"), caso)
    k_in = 1.5 * (VELOCIDAD * 0.005) ** 2          # intensidad 0,5 %
    omega_in = math.sqrt(k_in) / (0.09 ** 0.25 * 0.1)

    escribir(f"{ruta_caso}/system/blockMeshDict",
             cabecera("dictionary", "blockMeshDict") + """
convertToMeters 1;
vertices
(
    (-10 0 0) (24 0 0) (24 8 0) (-10 8 0)
    (-10 0 10) (24 0 10) (24 8 10) (-10 8 10)
);
blocks ( hex (0 1 2 3 4 5 6 7) (68 16 20) simpleGrading (1 1 1) );
edges ();
boundary
(
    inlet    { type patch; faces ( (0 4 7 3) ); }
    outlet   { type patch; faces ( (1 2 6 5) ); }
    simetria { type symmetryPlane; faces ( (0 1 5 4) ); }
    suelo    { type wall; faces ( (0 3 2 1) ); }
    lejos    { type patch; faces ( (3 7 6 2) (4 5 6 7) ); }
);
mergePatchPairs ();
""")

    escribir(f"{ruta_caso}/system/snappyHexMeshDict",
             cabecera("dictionary", "snappyHexMeshDict") + """
castellatedMesh true;
snap            true;
addLayers       true;
geometry
{
    camion { type triSurfaceMesh; file "camion.stl"; name camion; }
    cerca
    {
        type searchableBox;
        min (-3.5 0 0);
        max ( 9.5 2.6 4.6);
    }
    estela
    {
        type searchableBox;
        min ( 4.0 0 0);
        max ( 19.0 2.4 4.4);
    }
}
castellatedMeshControls
{
    maxLocalCells 500000;
    maxGlobalCells 2000000;
    minRefinementCells 10;
    maxLoadUnbalance 0.10;
    nCellsBetweenLevels 3;
    features ();
    refinementSurfaces
    {
        camion { level (3 4); patchInfo { type wall; } }
    }
    resolveFeatureAngle 30;
    refinementRegions
    {
        cerca { mode inside; level 2; }
        estela { mode inside; level 2; }
    }
    locationInMesh (-9 4 5);
    allowFreeStandingZoneFaces true;
}
snapControls
{
    nSmoothPatch 3;
    tolerance 2.0;
    nSolveIter 100;
    nRelaxIter 5;
    nFeatureSnapIter 10;
    implicitFeatureSnap false;
    explicitFeatureSnap false;
    multiRegionFeatureSnap false;
}
addLayersControls
{
    relativeSizes true;
    layers { camion { nSurfaceLayers 3; } }
    expansionRatio 1.25;
    finalLayerThickness 0.35;
    minThickness 0.1;
    nGrow 0;
    featureAngle 60;
    slipFeatureAngle 30;
    nRelaxIter 3;
    nSmoothSurfaceNormals 1;
    nSmoothNormals 3;
    nSmoothThickness 10;
    maxFaceThicknessRatio 0.5;
    maxThicknessToMedialRatio 0.3;
    minMedialAxisAngle 90;
    nBufferCellsNoExtrude 0;
    nLayerIter 50;
    nRelaxedIter 20;
}
meshQualityControls
{
    maxNonOrtho 65;
    maxBoundarySkewness 20;
    maxInternalSkewness 4;
    maxConcave 80;
    minVol 1e-13;
    minTetQuality 1e-15;
    minArea -1;
    minTwist 0.02;
    minDeterminant 0.001;
    minFaceWeight 0.05;
    minVolRatio 0.01;
    minTriangleTwist -1;
    nSmoothScale 4;
    errorReduction 0.75;
    relaxed
    {
        maxNonOrtho 75;
        minVol 1e-13;
        minTetQuality 1e-15;
        minTwist 0.02;
        minDeterminant 0.001;
        minFaceWeight 0.05;
        minVolRatio 0.01;
        minTriangleTwist -1;
    }
}
mergeTolerance 1e-6;
""")

    escribir(f"{ruta_caso}/system/controlDict",
             cabecera("dictionary", "controlDict") + f"""
application     simpleFoam;
startFrom       startTime;
startTime       0;
stopAt          endTime;
endTime         700;
deltaT          1;
writeControl    timeStep;
writeInterval   700;
purgeWrite      0;
writeFormat     ascii;
writePrecision  8;
writeCompression off;
timeFormat      general;
timePrecision   6;
runTimeModifiable true;
functions
{{
    fuerzas
    {{
        type            forceCoeffs;
        libs            ("libforces.so");
        writeControl    timeStep;
        writeInterval   5;
        patches         (camion);
        rho             rhoInf;
        rhoInf          {RHO};
        liftDir         (0 0 1);
        dragDir         (1 0 0);
        CofR            (3 0 1.75);
        pitchAxis       (0 1 0);
        magUInf         {VELOCIDAD};
        lRef            {LARGO_CAJA};
        Aref            {AREF_COMPLETA / 2:.4f};
    }}
    centros
    {{
        type            writeCellCentres;
        libs            ("libfieldFunctionObjects.so");
        writeControl   writeTime;
    }}
}}
""")

    escribir(f"{ruta_caso}/system/fvSchemes",
             cabecera("dictionary", "fvSchemes") + """
ddtSchemes { default steadyState; }
gradSchemes { default Gauss linear; }
divSchemes
{
    default none;
    div(phi,U) bounded Gauss linearUpwind grad(U);
    div(phi,k) bounded Gauss upwind;
    div(phi,omega) bounded Gauss upwind;
    div((nuEff*dev2(T(grad(U))))) Gauss linear;
}
laplacianSchemes { default Gauss linear corrected; }
interpolationSchemes { default linear; }
snGradSchemes { default corrected; }
wallDist { method meshWave; }
""")

    escribir(f"{ruta_caso}/system/fvSolution",
             cabecera("dictionary", "fvSolution") + """
solvers
{
    p { solver GAMG; tolerance 1e-7; relTol 0.01; smoother GaussSeidel; }
    "(U|k|omega)"
    {
        solver smoothSolver;
        smoother symGaussSeidel;
        tolerance 1e-8;
        relTol 0.1;
    }
}
SIMPLE
{
    nNonOrthogonalCorrectors 1;
    consistent yes;
    residualControl { p 1e-6; U 1e-6; k 1e-6; omega 1e-6; }
}
relaxationFactors
{
    equations { U 0.7; k 0.7; omega 0.7; }
}
""")

    escribir(f"{ruta_caso}/system/decomposeParDict",
             cabecera("dictionary", "decomposeParDict") + """
numberOfSubdomains 6;
method scotch;
""")

    escribir(f"{ruta_caso}/constant/physicalProperties",
             cabecera("dictionary", "physicalProperties") + f"""
viscosityModel  constant;
nu              {NU};
""")

    escribir(f"{ruta_caso}/constant/momentumTransport",
             cabecera("dictionary", "momentumTransport") + """
simulationType RAS;
RAS
{
    model           kOmegaSST;
    turbulence      on;
}
""")

    campos = {
        "U": ("volVectorField", f"uniform ({VELOCIDAD} 0 0)", {
            "inlet": "type fixedValue; value $internalField;",
            "outlet": "type inletOutlet; inletValue uniform (0 0 0); value $internalField;",
            "simetria": "type symmetryPlane;",
            "suelo": f"type fixedValue; value uniform ({VELOCIDAD} 0 0);",
            "lejos": "type slip;",
            "camion": "type noSlip;"}),
        "p": ("volScalarField", "uniform 0", {
            "inlet": "type zeroGradient;",
            "outlet": "type fixedValue; value uniform 0;",
            "simetria": "type symmetryPlane;",
            "suelo": "type zeroGradient;",
            "lejos": "type slip;",
            "camion": "type zeroGradient;"}),
        "k": ("volScalarField", f"uniform {k_in:.6f}", {
            "inlet": "type fixedValue; value $internalField;",
            "outlet": "type inletOutlet; inletValue $internalField; value $internalField;",
            "simetria": "type symmetryPlane;",
            "suelo": "type kqRWallFunction; value $internalField;",
            "lejos": "type slip;",
            "camion": "type kqRWallFunction; value $internalField;"}),
        "omega": ("volScalarField", f"uniform {omega_in:.4f}", {
            "inlet": "type fixedValue; value $internalField;",
            "outlet": "type inletOutlet; inletValue $internalField; value $internalField;",
            "simetria": "type symmetryPlane;",
            "suelo": "type omegaWallFunction; value $internalField;",
            "lejos": "type slip;",
            "camion": "type omegaWallFunction; value $internalField;"}),
        "nut": ("volScalarField", "uniform 0", {
            "inlet": "type calculated; value uniform 0;",
            "outlet": "type calculated; value uniform 0;",
            "simetria": "type symmetryPlane;",
            "suelo": "type nutkWallFunction; value uniform 0;",
            "lejos": "type calculated; value uniform 0;",
            "camion": "type nutkWallFunction; value uniform 0;"}),
    }
    dimensiones = {"U": "[0 1 -1 0 0 0 0]", "p": "[0 2 -2 0 0 0 0]",
                   "k": "[0 2 -2 0 0 0 0]", "omega": "[0 0 -1 0 0 0 0]",
                   "nut": "[0 2 -1 0 0 0 0]"}
    for nombre, (clase, interno, fronteras) in campos.items():
        texto = cabecera(clase, nombre)
        texto += f"\ndimensions {dimensiones[nombre]};\n"
        texto += f"internalField {interno};\nboundaryField\n{{\n"
        for parche, definicion in fronteras.items():
            texto += f"    {parche} {{ {definicion} }}\n"
        texto += "}\n"
        escribir(f"{ruta_caso}/0/{nombre}", texto)

    print(f"{caso}: {n_tri} triangulos, Aref mitad={AREF_COMPLETA/2} m2, "
          f"k={k_in:.4f}, omega={omega_in:.2f} -> {ruta_caso}")
    return ruta_caso


def main():
    """Prepara ambos casos bajo ~/cola-camion. Devuelve: nada."""
    base = os.path.expanduser("~/cola-camion")
    for caso in ("cuadrada", "cola"):
        preparar_caso(base, caso)


if __name__ == "__main__":
    main()
