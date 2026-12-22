#!/usr/bin/env python3
# Usage (from configs/): python3 ../lcurve_grid/make_config_tar.py <list.txt>
# Lists every file the joint fitter and calcXsec configs read (following ${GUNDAM_CONFIG_DIR} paths),
# plus the lambda matrices under Configs_ParameterSet/TemplateParameters/lcurve/. Then: tar cf <tar> -T <list.txt>
import re, os, sys
PAIRS = ['dpT_and_dalphaT', 'muon_angle_and_opening_angle']
RCS = ['RealData', 'RealData_lnN', 'RealData_lnN_jsk', 'RealData_lnN_jsk_toy', 'FakeData_SignalX1p0', 'FakeData_SignalX1p2']
todo = [f'RunConfigs/{p}/{rc}/config_{k}_{rc}_{p}.yaml' for p in PAIRS for rc in RCS for k in ('Fitter', 'CalcXSec')]
todo += [f'RunConfigs/{p}/Asimov_dataPOT_NminusX_jsk/config_{k}_Asimov_dataPOT_NminusX_jsk_{t}_{p}.yaml'   # make_nminusx_jsk_configs.py
         for p in PAIRS for t in ('all', 'noDetG4', 'noXsecBkgd', 'noXsecSignal', 'noFlux', 'noSyst') for k in ('Fitter', 'CalcXSec')]
seen, missing = set(), set()
while todo:
    f = todo.pop()
    if f in seen: continue
    if not os.path.isfile(f):
        if f.startswith('RunConfigs/'): continue                                     # not every run config has both Fitter and CalcXSec
        if not os.path.basename(f).startswith('SumRegCovMat_true_'): missing.add(f)   # the job copies these from lcurve/<TAG>
        continue
    seen.add(f)
    if f.endswith('.yaml'):
        for line in open(f):
            if line.lstrip().startswith('#'): continue
            for r in re.findall(r'\$\{GUNDAM_CONFIG_DIR\}/([^"\' ,\]\n]+)', line): todo.append(r.strip())
for d, _, fs in os.walk('Configs_ParameterSet/TemplateParameters/lcurve'):
    seen.update(os.path.join(d, x) for x in fs)
for d, _, fs in os.walk('Configs_ParameterSet/TemplateParameters/lcurve_jsk'):   # Jaesung-style matrices (MakeCovMat_JSK.C)
    seen.update(os.path.join(d, x) for x in fs)
open(sys.argv[1], 'w').write('\n'.join(sorted(seen)) + '\n')
print(len(seen), 'files; MISSING:', sorted(missing) if missing else 'none')
