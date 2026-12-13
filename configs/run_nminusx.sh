#!/bin/bash
# N-X uncertainty breakdown (Asimov, PoissonLLH) for one or more observables.
#
# Usage (on the GPVM, from gundam-icarus/configs, inside tmux, GUNDAM environment loaded):
#   ./run_nminusx.sh dpT dalphaT                 # chosen observables, one after the other
#   ./run_nminusx.sh all                         # the 7 observables
# One tmux window per observable runs them in parallel.
#
# For each observable: the all-systematics fit + extraction, then one fit + extraction per N-X tag.
# Configs: RunConfigs/<var>/Asimov_Containment (all syst) and RunConfigs/<var>/Asimov_NminusX (N-X),
# built by make_nminusx_configs.py. Outputs: nminusx_outputs/<var>/, logs next to them.
# --TurnRecoOnlyOff is required in every gundamCalcXsec call (fixes G4/detector sets at their prior,
# as Howard and Kiyoung do).

set -e
NTOYS=10000
TAGS="noDet noFlux noXsecSignal noXsecBkgd noG4 noSyst"
ALL="dpT dalphaT dpTT dphiT muon_angle opening_angle proton_momentum"

VARS="$*"
[ "$VARS" = "all" ] && VARS="$ALL"
[ -z "$VARS" ] && { echo "usage: $0 <var> [<var> ...] | all"; exit 1; }

for v in $VARS; do
  [ -d "RunConfigs/$v/Asimov_NminusX" ] || { echo "no RunConfigs/$v/Asimov_NminusX"; exit 1; }
done

for v in $VARS; do
  OUT=nminusx_outputs/$v
  mkdir -p $OUT
  echo "######## $v ($(date +%H:%M))"

  echo "== $v all syst: fit ($(date +%H:%M))"
  gundamFitter -c RunConfigs/$v/Asimov_Containment/config_Fitter_FakeData_$v.yaml \
    -o $OUT/asimov_${v}_NX_all.root -a > $OUT/all_fit.log 2>&1
  echo "== $v all syst: xsec ($(date +%H:%M))"
  gundamCalcXsec -c RunConfigs/$v/Asimov_Containment/config_CalcXSec_FakeData_$v.yaml \
    -f $OUT/asimov_${v}_NX_all.root -n $NTOYS \
    -o $OUT/asimov_XSec_${v}_NX_all_recoOff_poisson.root --use-bf-as-xsec --TurnRecoOnlyOff > $OUT/all_xsec.log 2>&1

  for t in $TAGS; do
    echo "== $v $t: fit ($(date +%H:%M))"
    gundamFitter -c RunConfigs/$v/Asimov_NminusX/config_Fitter_${t}_$v.yaml \
      -o $OUT/asimov_${v}_NX_${t}.root -a > $OUT/${t}_fit.log 2>&1
    echo "== $v $t: xsec ($(date +%H:%M))"
    gundamCalcXsec -c RunConfigs/$v/Asimov_NminusX/config_CalcXSec_${t}_$v.yaml \
      -f $OUT/asimov_${v}_NX_${t}.root -n $NTOYS \
      -o $OUT/asimov_XSec_${v}_NX_${t}_recoOff_poisson.root --use-bf-as-xsec --TurnRecoOnlyOff > $OUT/${t}_xsec.log 2>&1
  done
done
echo "== done ($(date +%H:%M))"
