#!/bin/bash
# L-curve scan following Jaesung Kim's procedure
# (gundam_configs 435f443, run_configs/260311_LogNormal/TemplateSumRegCov_LCurve/MakeConfigs.py):
# one gundamFitter --pca fit per log10(lambda), lambda grid -1.20 ... 1.00 in steps of 0.001,
# template matrix "SumRegCovMat_Log10Strength%1.3f" from lcurve_jsk/ (made by MakeCovMat_JSK.C).
# Each job runs CHUNK consecutive lambdas: job PROCESS takes indices PROCESS*CHUNK ... PROCESS*CHUNK+CHUNK-1.
set -o pipefail

OutputDest=""
gundamTar=""
configTar=""
inputFile=""
Pair=""
NThreads=4
RC=RealData_lnN
Start=-1.20
Stop=1.00
Step=0.001
Chunk=10

while [ $# -gt 0 ]; do
  case "$1" in
    --dest )       OutputDest=$2; shift ;;
    --gundamTar )  gundamTar=$2; shift ;;
    --configTar )  configTar=$2; shift ;;
    --inputFile )  inputFile=$2; shift ;;
    --pair )       Pair=$2; shift ;;
    --threads )    NThreads=$2; shift ;;
    --runconfig )  RC=$2; shift ;;
    --start )      Start=$2; shift ;;
    --stop )       Stop=$2; shift ;;
    --step )       Step=$2; shift ;;
    --chunk )      Chunk=$2; shift ;;
    * ) echo "Unknown option $1"; exit 1 ;;
  esac
  shift
done

# same accumulation as MakeCovMat.C: x = start; while(x <= stop + step/2){ use x; x += step; }, names "%1.3f"
LAMS=$(awk -v a=$Start -v b=$Stop -v d=$Step 'BEGIN{x=a; while(x<=b+0.5*d){printf "%1.3f\n", x; x+=d}}')
NLAM=$(echo "$LAMS" | wc -l)
FIRST=$(( PROCESS * Chunk ))
MINE=$(echo "$LAMS" | sed -n "$((FIRST+1)),$((FIRST+Chunk))p")
[ -z "$MINE" ] && { echo "No lambda for PROCESS=$PROCESS (NLAM=$NLAM)"; exit 1; }
echo "@@ PROCESS=$PROCESS pair=$Pair NLAM=$NLAM lambdas:" $MINE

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
mkdir -p $INSTALL_DIR
tar xf local_gundam.tar -C $INSTALL_DIR || exit 1
export CMAKE_PREFIX_PATH=$CMAKE_PREFIX_PATH:$INSTALL_DIR/yaml-cpp/:$INSTALL_DIR/json/
export LD_LIBRARY_PATH=$LD_LIBRARY_PATH:$INSTALL_DIR/yaml-cpp/lib64/
export LIBRARY_PATH=$LIBRARY_PATH:$INSTALL_DIR/yaml-cpp/lib64/
export PATH=$INSTALL_DIR/gundam/bin:$PATH
export LD_LIBRARY_PATH=$INSTALL_DIR/gundam/lib:$LD_LIBRARY_PATH

cd $gridWD
ifdh cp $configTar $GUNDAM_DIR/local_config.tar || exit 1
mkdir -p $GUNDAM_CONFIG_DIR
tar xf local_config.tar -C $GUNDAM_CONFIG_DIR || exit 1

# Jaesung-style matrices: one file per variable, all lambdas inside
T=$GUNDAM_CONFIG_DIR/Configs_ParameterSet/TemplateParameters
ls $T/lcurve_jsk/SumRegCovMat_true_*_lnN.root || { echo "Missing $T/lcurve_jsk"; exit 1; }
cp -f $T/lcurve_jsk/SumRegCovMat_true_*_lnN.root $T/
echo "@@ Matrices:"; md5sum $T/lcurve_jsk/*.root

# input file to local scratch, rewrite the dataset list
INPUT_LOCAL=$gridWD/inputs/$(basename $inputFile)
mkdir -p $gridWD/inputs
ifdh cp $inputFile $INPUT_LOCAL || exit 1
EXP_PATH="/exp/icarus/data/users/rvizarr/medulla/icarus_numi_numu_mc_onbeam_offbeam_syst_gundam.root"
for DSL in $GUNDAM_CONFIG_DIR/Configs_DataSetList/*.yaml; do
  sed -i "s|${EXP_PATH}|${INPUT_LOCAL}|g" $DSL
done

ifdh mkdir_p $OutputDest
Pfx=$RC; [ "$RC" = RealData ] && Pfx=real
for L in $MINE; do
  TAG=L$(echo $L | sed -e 's/-/m/' -e 's/\./p/')
  # point the four log-normal template sets at this lambda
  for Y in $T/parameterSet_true_*_sumReg_lnN.yaml; do
    sed -i "s|^covarianceMatrixTMatrixD:.*|covarianceMatrixTMatrixD: \"SumRegCovMat_Log10Strength${L}\"|" $Y
  done
  echo "@@ lambda $L ($TAG):"; grep -H "^covarianceMatrix" $T/parameterSet_true_*_sumReg_lnN.yaml

  Out=${Pfx}_${Pair}_jsk_${TAG}.root
  Log=log_${Pfx}_${Pair}_jsk_${TAG}.txt
  gundamFitter -c $GUNDAM_CONFIG_DIR/RunConfigs/$Pair/$RC/config_Fitter_${RC}_${Pair}.yaml \
      -t $NThreads --pca -o $gridWD/$Out > $Log 2>&1
  echo "@@ gundamFitter exit code $? for $TAG"

  for f in $Out $Log; do
    [ -f $gridWD/$f ] || { echo "@@ $f not produced"; continue; }
    for trial in $(seq 1 10); do
      if ifdh cp $gridWD/$f $OutputDest/$f; then echo "@@ Copied $f"; break; fi
      echo "@@ Copy of $f failed, trial $trial"; sleep 10
    done
  done
  rm -f $gridWD/$Out
done
