#!/bin/bash
# Corre un caso: malla, descompone, simpleFoam paralelo y reconstruye.
# Parametro: nombre del caso. Devuelve: codigo del ultimo paso.
source /opt/openfoam14/etc/bashrc
cd ~/cola-camion/casos/$1 || exit 1
blockMesh > log.blockMesh 2>&1
snappyHexMesh -overwrite > log.snappy 2>&1
checkMesh > log.checkMesh 2>&1
decomposePar > log.decompose 2>&1
mpirun -np 6 simpleFoam -parallel > log.simpleFoam 2>&1
reconstructPar -latestTime > log.reconstruct 2>&1
echo "FIN $1 $(date +%T)"
