# Summary CSV of the goodness-of-fit toy fits (and the data fit), as the inputs of Jaesung's p-value cells
# (gundam_configs 435f443, run_configs/260311_LogNormal/DrawFitterPlots_SimFit.ipynb, cells 56-69):
#   - totalLikelihoodAtBestFit, statLikelihoodAtBestFit, penaltyLikelihoodAtBestFit (bestFitStats)
#   - llhPenalty of every parameter set (bestFitStats, one column per set, spaces -> underscores)
#   - per sample: his GetChi2Gauss = sum (Data - MC)^2 / Data over the post-fit histograms
#     FitterEngine/postFit/samples/histograms/<sample>/<variable>/{Data,MC}_TH1D, converted to event counts (x bin width)
# The script that wrote his toyfit_LLHs_*.csv is not in his repo; this one reads the same quantities.
# Fit status columns are kept; no toy is removed (his cells do not cut on status).
# Usage on the GPVM:  python3 make_toyfit_summary_jsk.py <pair> <lambda tag, e.g. L0p520>
import sys, glob, os, re
import numpy as np, pandas as pd, uproot
from multiprocessing import Pool

PAIR, TAG = sys.argv[1], sys.argv[2]
TOYDIR = f'/pnfs/icarus/scratch/users/rvizarr/lcurve/output/jsk_toyfit/{PAIR}/{TAG}'
if not os.path.isdir(TOYDIR):   # toys of 22 Dec (Lm1p099, Lm0p027) were written directly in the pair folder
    TOYDIR = os.path.dirname(TOYDIR)
DATAFIT = f'/pnfs/icarus/scratch/users/rvizarr/lcurve/output/jsk_final/{PAIR}/RealData_lnN_jsk_{PAIR}_{TAG}.root'
OUT = f'/exp/icarus/data/users/rvizarr/gundam/toyfit_jsk/toyfit_summary_{PAIR}_{TAG}.csv'

def read_one(args):
    path, itoy = args
    try:
        with uproot.open(path) as f:
            bf = f['FitterEngine/postFit/bestFitStats'].arrays()[0]
            row = {'toy': itoy}
            for k in ('fitConverged', 'fitStatusCode', 'covStatusCode', 'totalLikelihoodAtBestFit',
                      'statLikelihoodAtBestFit', 'penaltyLikelihoodAtBestFit'):
                row[k] = float(bf[k])
            for k in bf.fields:
                try:
                    row[k] = float(bf[k]['llhPenalty'])      # parameter sets: struct with llhPenalty
                except Exception:
                    pass
            hs = f['FitterEngine/postFit/hesseStats'].arrays()[0] if 'FitterEngine/postFit/hesseStats' in f else None
            row['hesseCovStatusCode'] = float(hs['covStatusCode']) if hs is not None else np.nan
            base = 'FitterEngine/postFit/samples/histograms'
            for samp in f[base].keys(recursive=False):
                samp = samp.split(';')[0]
                for var in f[f'{base}/{samp}'].keys(recursive=False):
                    var = var.split(';')[0]
                    hd = f[f'{base}/{samp}/{var}/Data_TH1D']
                    w = np.diff(hd.axis().edges())
                    # our reco plot configs have rescaleAsBinWidth: true (GUNDAM PlotGenerator.cpp divides each bin by its
                    # width); his reco plot configs have rescaleAsBinWidth: false, so his histograms are event counts.
                    # Multiply by the width to get counts back.
                    d = hd.values() * w
                    m = f[f'{base}/{samp}/{var}/MC_TH1D'].values() * w
                    row[f'gauss_{samp}'] = float(np.sum((d - m)**2 / d))
                    row[f'nzero_{samp}'] = int(np.sum(d <= 0))
            return row
    except Exception as e:
        print('@@ cannot read', path, e)
        return None

files = glob.glob(f'{TOYDIR}/output_Toy_{PAIR}_*.root')
jobs = [(p, int(re.search(r'_(\d+)\.root$', p).group(1))) for p in files]
jobs.sort(key=lambda x: x[1])
print(f'{PAIR}: {len(jobs)} toy files; data fit {os.path.basename(DATAFIT)}')
with Pool(processes=8) as pool:
    rows = list(pool.imap(read_one, [(DATAFIT, -1)] + jobs))
bad = [j[1] for j, r in zip([(DATAFIT, -1)] + jobs, rows) if r is None]
print('unreadable:', len(bad), bad[:50])
df = pd.DataFrame([r for r in rows if r is not None])
os.makedirs(os.path.dirname(OUT), exist_ok=True)
df.to_csv(OUT, index=False)
t = df[df.toy >= 0]
print(f'written {OUT}: {len(t)} toys + data fit')
print('toys with fitStatusCode != 0:', int((t.fitStatusCode != 0).sum()), '| covStatusCode != 3:', int((t.covStatusCode != 3).sum()))
print('toys with a zero-data bin in a sample:', int((t.filter(like='nzero_').sum(axis=1) > 0).sum()))
