#!/bin/bash
# Goodness-of-fit toy fits following Jaesung Kim (gundam_configs 435f443):
#   run_configs/250528_BaseConfig/RunGUNDAM.py:  gundamFitter -c <cfg> -o output_Toy_${i_toy}.root -t 8 --pca --toy ${i_toy}
#   run_configs/261012_FixFluxIntegralThrow_AndBB/RunGUNDAM.py, ForSimFitToy = True: the toy settings in the fitter config
#   (RunConfigs/<pair>/RealData_lnN_jsk_toy). No -s: gundamFitter seeds TRandom3(0) (UUID), as in his command.
# Template matrix: SumRegCovMat_Log10Strength<lambda> from lcurve_jsk/ (same lambda as the data fit).
# Job PROCESS runs toys PROCESS*CHUNK ... PROCESS*CHUNK+CHUNK-1.
set -o pipefail

OutputDest=""; gundamTar=""; configTar=""; inputFile=""; Pair=""; Lam=""
NThreads=8; Chunk=10; RC=RealData_lnN_jsk_toy

while [ $# -gt 0 ]; do
  case "$1" in
    --dest )        OutputDest=$2; shift ;;
    --gundamTar )   gundamTar=$2; shift ;;
    --configTar )   configTar=$2; shift ;;
    --inputFile )   inputFile=$2; shift ;;
    --pair )        Pair=$2; shift ;;
    --log10lambda ) Lam=$2; shift ;;
    --threads )     NThreads=$2; shift ;;
    --chunk )       Chunk=$2; shift ;;
    --runconfig )   RC=$2; shift ;;
    * ) echo "Unknown option $1"; exit 1 ;;
  esac
  shift
done
FIRST=$(( PROCESS * Chunk ))
echo "@@ PROCESS=$PROCESS pair=$Pair log10lambda=$Lam toys $FIRST..$((FIRST+Chunk-1))"

gridWD=$(pwd)
. /cvmfs/larsoft.opensciencegrid.org/spack-v0.22.0-fermi/setup-env.sh
spack load /hljl7gy
spack load gcc@12.2.0
spack load /b2vqwgc
spack load xrootd@5.6.9%gcc@12.2.0

export GUNDAM_DIR=$gridWD
export INSTALL_DIR=$GUNDAM_DIR/Install
export GUNDAM_CONFIG_DIR=$GUNDAM_DIR/work
ifdh cp $gundamTar $GUNDAM_DIR/local_gundam.tar || exit 1
mkdir -p $INSTALL_DIR; tar xf local_gundam.tar -C $INSTALL_DIR || exit 1
export CMAKE_PREFIX_PATH=$CMAKE_PREFIX_PATH:$INSTALL_DIR/yaml-cpp/:$INSTALL_DIR/json/
export LD_LIBRARY_PATH=$LD_LIBRARY_PATH:$INSTALL_DIR/yaml-cpp/lib64/
export LIBRARY_PATH=$LIBRARY_PATH:$INSTALL_DIR/yaml-cpp/lib64/
export PATH=$INSTALL_DIR/gundam/bin:$PATH
export LD_LIBRARY_PATH=$INSTALL_DIR/gundam/lib:$LD_LIBRARY_PATH

cd $gridWD
ifdh cp $configTar $GUNDAM_DIR/local_config.tar || exit 1
mkdir -p $GUNDAM_CONFIG_DIR; tar xf local_config.tar -C $GUNDAM_CONFIG_DIR || exit 1

T=$GUNDAM_CONFIG_DIR/Configs_ParameterSet/TemplateParameters
cp -f $T/lcurve_jsk/SumRegCovMat_true_*_lnN.root $T/ || { echo "Missing $T/lcurve_jsk"; exit 1; }
for Y in $T/parameterSet_true_*_sumReg_lnN.yaml; do
  sed -i "s|^covarianceMatrixTMatrixD:.*|covarianceMatrixTMatrixD: \"SumRegCovMat_Log10Strength${Lam}\"|" $Y
done
echo "@@ template matrices:"; grep -H "^covarianceMatrix" $T/parameterSet_true_*_sumReg_lnN.yaml

INPUT_LOCAL=$gridWD/inputs/$(basename $inputFile)
mkdir -p $gridWD/inputs
ifdh cp $inputFile $INPUT_LOCAL || exit 1
EXP_PATH="/exp/icarus/data/users/rvizarr/medulla/icarus_numi_numu_mc_onbeam_offbeam_syst_gundam.root"
for DSL in $GUNDAM_CONFIG_DIR/Configs_DataSetList/*.yaml; do sed -i "s|${EXP_PATH}|${INPUT_LOCAL}|g" $DSL; done

ifdh mkdir_p $OutputDest
for i_toy in $(seq $FIRST $((FIRST+Chunk-1))); do
  Out=output_Toy_${Pair}_${i_toy}.root
  Log=log_Toy_${Pair}_${i_toy}.txt
  gundamFitter -c $GUNDAM_CONFIG_DIR/RunConfigs/$Pair/$RC/config_Fitter_${RC}_${Pair}.yaml \
      -o $gridWD/$Out -t $NThreads --pca --toy $i_toy > $Log 2>&1
  echo "@@ toy $i_toy: gundamFitter exit code $?"
  for f in $Out $Log; do
    [ -f $gridWD/$f ] || { echo "@@ $f not produced"; continue; }
    for trial in $(seq 1 10); do
      if ifdh cp $gridWD/$f $OutputDest/$f; then echo "@@ Copied $f"; break; fi
      echo "@@ Copy of $f failed, trial $trial"; sleep 10
    done
  done
  rm -f $gridWD/$Out
done
