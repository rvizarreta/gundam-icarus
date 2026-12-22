#!/bin/bash
# N-minus-X fit + cross-section extraction (Asimov at data POT), following Jaesung Kim's RunGUNDAM_NminusOne.py
# (gundam_configs 435f443, run_configs/261012_FixFluxIntegralThrow_AndBB, DoSimFit section):
#   gundamFitter   -c <fitter cfg>   -o <fit>  -t 8 --pca --use-data-entry Asimov
#   gundamCalcXsec -c <calcxsec cfg> -f <fit> -o <xsec> -s 1 -t 8 --use-data-entry Asimov --SaveParThrows -n 10000 --use-bf-as-xsec
# (no --TurnRecoOnlyOff: our decision of 21 Dec). Configs: make_nminusx_jsk_configs.py. Template matrix: SumRegCovMat_Log10Strength<lambda> from lcurve_jsk/.
set -o pipefail

OutputDest=""; gundamTar=""; configTar=""; inputFile=""; Pair=""; Lam=""
NThreads=8; NToys=10000; Seed=1; RC=Asimov_dataPOT_NminusX_jsk; Tag=""

while [ $# -gt 0 ]; do
  case "$1" in
    --dest )       OutputDest=$2; shift ;;
    --gundamTar )  gundamTar=$2; shift ;;
    --configTar )  configTar=$2; shift ;;
    --inputFile )  inputFile=$2; shift ;;
    --pair )       Pair=$2; shift ;;
    --log10lambda ) Lam=$2; shift ;;
    --threads )    NThreads=$2; shift ;;
    --ntoys )      NToys=$2; shift ;;
    --seed )       Seed=$2; shift ;;
    --runconfig )  RC=$2; shift ;;
    --tag )        Tag=$2; shift ;;
    * ) echo "Unknown option $1"; exit 1 ;;
  esac
  shift
done
TAG=L$(echo $Lam | sed -e 's/-/m/' -e 's/\./p/')
echo "@@ pair=$Pair log10lambda=$Lam ($TAG) threads=$NThreads toys=$NToys seed=$Seed runconfig=$RC tag=$Tag"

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

Fit=${RC}_${Tag}_${Pair}_${TAG}.root
XS=${RC}_XSec_${Tag}_${Pair}_${TAG}.root
gundamFitter -c $GUNDAM_CONFIG_DIR/RunConfigs/$Pair/$RC/config_Fitter_${RC}_${Tag}_${Pair}.yaml \
    -o $gridWD/$Fit -t $NThreads --pca --use-data-entry Asimov > log_$Fit.txt 2>&1
echo "@@ gundamFitter exit code $?"
gundamCalcXsec -c $GUNDAM_CONFIG_DIR/RunConfigs/$Pair/$RC/config_CalcXSec_${RC}_${Tag}_${Pair}.yaml \
    -f $gridWD/$Fit -o $gridWD/$XS -s $Seed -t $NThreads --use-data-entry Asimov \
    --SaveParThrows -n $NToys --use-bf-as-xsec > log_$XS.txt 2>&1
echo "@@ gundamCalcXsec exit code $?"

ifdh mkdir_p $OutputDest
for f in $Fit log_$Fit.txt $XS log_$XS.txt; do
  [ -f $gridWD/$f ] || { echo "@@ $f not produced"; continue; }
  for trial in $(seq 1 10); do
    if ifdh cp $gridWD/$f $OutputDest/$f; then echo "@@ Copied $f"; break; fi
    echo "@@ Copy of $f failed, trial $trial"; sleep 10
  done
done
