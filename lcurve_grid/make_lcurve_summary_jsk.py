# Summary CSV of the Jaesung-style L-curve scan: the "Creating csv" branch of his DrawLCurve.ipynb
# (gundam_configs 435f443, run_configs/260311_LogNormal/TemplateSumRegCov_LCurve/DrawLCurve.ipynb, cells 5 and 7).
# Changes from his code, all mechanical:
#   - input/output paths and file names, our template-set names;
#   - trees read with awkward instead of pandas (same numbers; pandas reading of struct branches needs awkward-pandas);
#   - fits that return None (no bestFitStats, or covStatusCode != 3) are dropped and counted
#     (in his code a None would stop zip(*results)); tqdm optional.
# Usage on the GPVM:  python3 make_lcurve_summary_jsk.py <pair>
import sys, glob, os
import numpy as np, pandas as pd, uproot
from multiprocessing import Pool

PAIR = sys.argv[1]
SETS = {'dpT_and_dalphaT': ('Template_Parameter_true_dpT_lp_genie_contained', 'Template_Parameter_true_dalphaT_deg_contained'),
        'muon_angle_and_opening_angle': ('Template_Parameter_true_leading_primary_muon_cos_theta_mu', 'Template_Parameter_true_opening_angle_cos')}
VarX, VarY = SETS[PAIR]
InputDir = f'/pnfs/icarus/scratch/users/rvizarr/lcurve/output/jsk_lcurve/{PAIR}'
Prefix = f'RealData_lnN_{PAIR}_jsk_L'
df_path = f'/exp/icarus/data/users/rvizarr/gundam/lcurve_jsk/summary_{PAIR}.csv'

def tag_to_log10(tag):            # m1p022 -> -1.022
    return float(tag.replace('m', '-').replace('p', '.'))

def process_single_strength(Log10Strenght):
    Strenght = pow(10., Log10Strenght)
    tag = f'{Log10Strenght:1.3f}'.replace('-', 'm').replace('.', 'p')
    path = f'{InputDir}/{Prefix}{tag}.root'
    try:
        with uproot.open(path) as f:
            if 'FitterEngine/postFit/bestFitStats' not in f:
                return None
            bf = f['FitterEngine/postFit/bestFitStats'].arrays()[0]
            hs = f['FitterEngine/postFit/hesseStats'].arrays()[0]
            if hs['covStatusCode'] != 3:
                return None
            LLH_Stat = float(bf['statLikelihoodAtBestFit'])
            LLH_Reg = float(bf[VarX]['llhPenalty']) + float(bf[VarY]['llhPenalty'])
            return (Strenght, LLH_Stat, LLH_Reg, LLH_Reg / Strenght)
    except Exception as e:
        print('@@ cannot read', path, e)
        return None

Log10Strengths = []
for fpath in glob.glob(f'{InputDir}/{Prefix}*.root'):
    Log10Strengths.append(tag_to_log10(os.path.basename(fpath)[len(Prefix):-len('.root')]))
Log10Strengths.sort()
Log10Strengths = np.array(Log10Strengths)
print(f'{PAIR}: {len(Log10Strengths)} fit files')

with Pool(processes=8) as pool:
    results = list(pool.imap(process_single_strength, Log10Strengths))
dropped = [l for l, r in zip(Log10Strengths, results) if r is None]
print(f'dropped (no bestFitStats or covStatusCode != 3): {len(dropped)}', ['%1.3f' % l for l in dropped][:50])
results = [r for r in results if r is not None]

Lambdas, LLHStats, LLHRegs, LLHNormRegs = map(np.array, zip(*results))

dx = np.gradient(LLHStats)
dy = np.gradient(LLHNormRegs)
ddx = np.gradient(dx)
ddy = np.gradient(dy)
curvature = np.abs(dx * ddy - dy * ddx) / (dx**2 + dy**2)**1.5

df = pd.DataFrame({'lambda': Lambdas, 'llhStat': LLHStats, 'llhReg': LLHRegs,
                   'llhRegOverlambda': LLHNormRegs, 'curvature': curvature})
os.makedirs(os.path.dirname(df_path), exist_ok=True)
df.to_csv(df_path)
print('written', df_path, len(df), 'points')
