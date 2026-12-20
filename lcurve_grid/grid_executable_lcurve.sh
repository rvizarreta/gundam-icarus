#!/bin/bash
set -e
set -o pipefail

OutputDest=""
gundamTar=""
configTar=""
inputFile=""
Pair=""
Tags=""
NThreads=4
NToys=0

while [ $# -gt 0 ]; do
  case "$1" in
    --dest )       OutputDest=$2; shift ;;
    --gundamTar )  gundamTar=$2; shift ;;
    --configTar )  configTar=$2; shift ;;
    --inputFile )  inputFile=$2; shift ;;
    --pair )       Pair=$2; shift ;;
    --tags )       Tags=$2; shift ;;
    --threads )    NThreads=$2; shift ;;
    --calcxsec )   NToys=$2; shift ;;
    * ) echo "Unknown option $1"; exit 1 ;;
  esac
  shift
done

IFS=',' read -ra TS <<< "$Tags"
TAG=${TS[$PROCESS]}
[ -z "$TAG" ] && { echo "No tag for PROCESS=$PROCESS"; exit 1; }
echo "@@ PROCESS=$PROCESS pair=$Pair tag=$TAG"

gridWD=$(pwd)

. /cvmfs/larsoft.opensciencegrid.org/spack-v0.22.0-fermi/setup-env.sh
spack load /hljl7gy
spack load gcc@12.2.0
spack load /b2vqwgc
spack load xrootd@5.6.9%gcc@12.2.0

export GUNDAM_DIR=$gridWD
export INSTALL_DIR=$GUNDAM_DIR/Install
export GUNDAM_CONFIG_DIR=$GUNDAM_DIR/work

ifdh cp $gundamTar $GUNDAM_DIR/local_gundam.tar
mkdir -p $INSTALL_DIR
tar xf local_gundam.tar -C $INSTALL_DIR
export CMAKE_PREFIX_PATH=$CMAKE_PREFIX_PATH:$INSTALL_DIR/yaml-cpp/:$INSTALL_DIR/json/
export LD_LIBRARY_PATH=$LD_LIBRARY_PATH:$INSTALL_DIR/yaml-cpp/lib64/
export LIBRARY_PATH=$LIBRARY_PATH:$INSTALL_DIR/yaml-cpp/lib64/
export PATH=$INSTALL_DIR/gundam/bin:$PATH
export LD_LIBRARY_PATH=$INSTALL_DIR/gundam/lib:$LD_LIBRARY_PATH

cd $gridWD
ifdh cp $configTar $GUNDAM_DIR/local_config.tar
mkdir -p $GUNDAM_CONFIG_DIR
tar xf local_config.tar -C $GUNDAM_CONFIG_DIR

# regularization matrices for this lambda
T=$GUNDAM_CONFIG_DIR/Configs_ParameterSet/TemplateParameters
[ -d $T/lcurve/$TAG ] || { echo "Missing matrices $T/lcurve/$TAG"; exit 1; }
cp -f $T/lcurve/$TAG/SumRegCovMat_true_*.root $T/
echo "@@ Matrices:"; md5sum $T/lcurve/$TAG/*.root $T/SumRegCovMat_true_*.root

# input file to local scratch, rewrite the dataset list
INPUT_LOCAL=$gridWD/inputs/$(basename $inputFile)
mkdir -p $gridWD/inputs
ifdh cp $inputFile $INPUT_LOCAL
EXP_PATH="/exp/icarus/data/users/rvizarr/medulla/icarus_numi_numu_mc_onbeam_offbeam_syst_gundam.root"
for DSL in $GUNDAM_CONFIG_DIR/Configs_DataSetList/dataSetListConfig_RealData_${Pair}.yaml $GUNDAM_CONFIG_DIR/Configs_DataSetList/dataSetListConfig_True_${Pair}.yaml; do
  [ -f $DSL ] || continue
  sed -i "s|${EXP_PATH}|${INPUT_LOCAL}|g" $DSL
  echo "@@ Dataset list $DSL:"; grep -n "\.root" $DSL
done

Out=real_${Pair}_sumReg_${TAG}.root
gundamFitter -c $GUNDAM_CONFIG_DIR/RunConfigs/$Pair/RealData/config_Fitter_RealData_${Pair}.yaml \
    -t $NThreads -o $gridWD/$Out 2>&1 | tee log_${Pair}_${TAG}.txt

Files="$Out log_${Pair}_${TAG}.txt"
if [ "$NToys" -gt 0 ]; then
  XOut=real_XSec_${Pair}_sumReg_${TAG}.root
  gundamCalcXsec -c $GUNDAM_CONFIG_DIR/RunConfigs/$Pair/RealData/config_CalcXSec_RealData_${Pair}.yaml \
      -f $gridWD/$Out -t $NThreads -n $NToys --use-bf-as-xsec -o $gridWD/$XOut 2>&1 | tee log_XSec_${Pair}_${TAG}.txt
  Files="$Files $XOut log_XSec_${Pair}_${TAG}.txt"
fi

ifdh mkdir_p $OutputDest
for f in $Files; do
  for trial in $(seq 1 10); do
    if ifdh cp $gridWD/$f $OutputDest/$f; then echo "@@ Copied $f"; break; fi
    echo "@@ Copy of $f failed, trial $trial"; sleep 10
  done
done
