#!/bin/bash
# Usage (from configs/): bash ../lcurve_grid/make_lcurve_matrices.sh <start> <stop> <step>
# Writes Configs_ParameterSet/TemplateParameters/lcurve/<TAG>/SumRegCovMat_true_*.root for every log10 lambda in the range.
set -e
T=Configs_ParameterSet/TemplateParameters
python3 - "$@" << 'PY' > /tmp/lcurve_lambdas_$USER.txt
import sys
a, b, s = (float(x) for x in sys.argv[1:4])
n = int(round((b - a) / s))
print('\n'.join(f'{a + i * s:.3f}' for i in range(n + 1)))
PY
for L in $(cat /tmp/lcurve_lambdas_$USER.txt); do
  [ "$L" = "-0.000" ] && L=0.000
  TAG=L$(echo $L | sed 's/-/m/; s/\./p/'); D=$T/lcurve/$TAG; mkdir -p $D
  python3 $T/make_sumreg_covmat.py binnings/binning_true_dpT_contained.txt        $D/SumRegCovMat_true_dpT_contained.root     $L > /dev/null
  python3 $T/make_sumreg_covmat.py binnings/binning_true_dalphaT_deg_contained.txt $D/SumRegCovMat_true_dalphaT_contained.root $L > /dev/null
  python3 $T/make_sumreg_covmat.py binnings/binning_true_muon_angle.txt           $D/SumRegCovMat_true_muon_angle.root        $L > /dev/null
  python3 $T/make_sumreg_covmat.py binnings/binning_true_opening_angle.txt        $D/SumRegCovMat_true_opening_angle.root     $L > /dev/null
  echo "$TAG"
done
