# N-X uncertainty breakdown for the 7 observables

Contribution of a group X to the cross-section uncertainty, per bin:
sigma_X = sqrt(sigma_all^2 - sigma_noX^2). Stat-only = `noSyst`; syst-only = sqrt(all^2 - stat^2).

## Configs
Built from each observable's current `RunConfigs/<var>/Asimov_Containment` configs by
`make_nminusx_configs.py` (creates new files only; re-running it checks that existing ones are unchanged).

- `RunConfigs/<var>/Asimov_NminusX/config_{Fitter,CalcXSec}_<tag>_<var>.yaml`: same as Asimov_Containment,
  with the N-X parameter-set list.
- `Configs_ParameterSetList/parameterSetList_true_<list>_NX_<tag>.yaml`: the observable's list with group X
  removed (noXsecSignal / noXsecBkgd keep only the background / signal GENIE dials).
- `Configs_FitSampleSet/fitSamples_true_<...>_noFluxInt.yaml`: flux-integral stdDev = 0, used by the noFlux
  and noSyst extractions (the number-of-targets uncertainty stays on).

Tags: noDet, noFlux, noXsecSignal, noXsecBkgd, noG4, noSyst (plotted), plus noXsec and noBkg.
The October dpT set (`RunConfigs/dpT/Asimov_Containment_NminusX`) is kept unchanged for reference.

## Run (GPVM)
Commit, push, pull. Then from `gundam-icarus/configs`, in tmux, with GUNDAM loaded:
```bash
./run_nminusx.sh all              # sequential
./run_nminusx.sh muon_angle       # or one observable per tmux window
```
Outputs: `nminusx_outputs/<var>/asimov_XSec_<var>_NX_<tag>_recoOff_poisson.root` (tag `all` = all syst).

## Check
```bash
python3 -c "
import uproot, glob, re
for fn in sorted(glob.glob('nminusx_outputs/*/asimov_XSec_*_recoOff_poisson.root')):
    f = uproot.open(fn)
    cfg = f['gundam/config/unfoldedJson_TNamed;1'].member('fTitle')
    cmd = f['gundam/runtime/commandLine_TNamed;1'].member('fTitle')
    sets = sorted(set(x for x in re.findall(r'\"name\"\s*:\s*\"(G4 [^\"]*?)\"', cfg) if 'dialSet' not in x))
    h = [k for k in f['calcXsec/histograms'].keys() if k.startswith('True_')][0]
    print(fn, '| flag:', 'TurnRecoOnlyOff' in cmd, '| bins:', len(f['calcXsec/histograms/' + h].values()), '|', sets)
"
```
noG4 and noSyst should list no G4 sets.

## Plot
Copy `nminusx_outputs/` to `ICARUS_CC0pi_GUNDAM/data/XSection/NminusX/` on the Mac and run
`gundam-icarus/Notebooks/NminusX_AllObservables.ipynb`.

## Data-POT set (current)
The set above uses an Asimov dataset at the MC POT (7.10e20) with PoissonLLH, so its statistical
uncertainty is too small for the 2.14e20 POT data. The current set scales the Asimov to the data POT and
uses BarlowLLH_BANFF_OA2021 (data and MC statistics in the fit; plain BarlowLLH has a known bug):

- `Configs_DataSetList/dataSetListConfig_Asimov_dataPOT.yaml`: MC entries of dataSetListConfig_RealData.yaml
  (POT, livetime and rock scalings) with selectedDataEntry = "Asimov". No real data is read.
- `RunConfigs/<var>/Asimov_dataPOT_NminusX/config_{Fitter,CalcXSec}_{all,<tag>}_<var>.yaml`
  (built by `make_nminusx_dataPOT_configs.py`).
- Run: `./run_nminusx_dataPOT.sh all` (or one observable per tmux window).
  Outputs: `nminusx_dataPOT_outputs/<var>/asimov_XSec_<var>_NX_<tag>_recoOff_barlow.root`.
- Plot: copy `nminusx_dataPOT_outputs/*` to `ICARUS_CC0pi_GUNDAM/data/XSection/NminusX_dataPOT/` and run
  `Notebooks/NminusX_AllObservables.ipynb` with NX_SET = 'dataPOT' (default). The MC-POT plots were kept as
  `<var>_nminusx*_mcPOT`.
