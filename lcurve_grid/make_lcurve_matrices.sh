#!/bin/bash
# Usage (from configs/): bash ../lcurve_grid/make_lcurve_matrices.sh <start> <stop> <step>
# Writes Configs_ParameterSet/TemplateParameters/lcurve/<TAG>/SumRegCovMat_true_*.root for every log10 lambda in the range:
# prior 1 for the Norm templates, prior 0 (files *_lnN.root) for the lnN templates. One python process for all of them.
set -e
python3 - "$@" << 'PY'
import sys, os
sys.path.insert(0, 'Configs_ParameterSet/TemplateParameters')
from make_sumreg_covmat import write
a, b, s = (float(x) for x in sys.argv[1:4])
n = int(round((b - a) / s))
SETS = [('binnings/binning_true_dpT_contained.txt', 'true_dpT_contained'),
        ('binnings/binning_true_dalphaT_deg_contained.txt', 'true_dalphaT_contained'),
        ('binnings/binning_true_muon_angle.txt', 'true_muon_angle'),
        ('binnings/binning_true_opening_angle.txt', 'true_opening_angle')]
worst = 0.0
for i in range(n + 1):
    L = f'{a + i * s:.3f}'.replace('-0.000', '0.000')
    tag = 'L' + L.replace('-', 'm').replace('.', 'p')
    d = f'Configs_ParameterSet/TemplateParameters/lcurve/{tag}'
    os.makedirs(d, exist_ok=True)
    for binning, name in SETS:
        worst = max(worst, write(binning, f'{d}/SumRegCovMat_{name}.root', float(L), prior=1.0, verbose=False))
        worst = max(worst, write(binning, f'{d}/SumRegCovMat_{name}_lnN.root', float(L), prior=0.0, verbose=False))
    print(tag, end=' ', flush=True)
print(f'\nmax|C*Cinv - I| over all matrices = {worst:.2e}')
PY
