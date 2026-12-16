"""Data-POT Asimov N-X set (BarlowLLH_BANFF_OA2021). Run from gundam-icarus/configs.
Creates new files only:
  Configs_DataSetList/dataSetListConfig_Asimov_dataPOT.yaml
  RunConfigs/<var>/Asimov_dataPOT_NminusX/config_{Fitter,CalcXSec}_{all,<tag>}_<var>.yaml
"""
import os, re, yaml

VARS = ['dpT', 'dalphaT', 'dpTT', 'dphiT', 'muon_angle', 'opening_angle', 'proton_momentum']
TAGS = ['noDet', 'noFlux', 'noXsec', 'noXsecSignal', 'noXsecBkgd', 'noG4', 'noSyst', 'noBkg']
LLH = 'BarlowLLH_BANFF_OA2021'
DSL_NEW = 'Configs_DataSetList/dataSetListConfig_Asimov_dataPOT.yaml'


def new_file(p, s):
    assert not os.path.exists(p), f'{p} already exists'
    open(p, 'w').write(s)


# ---- 1. dataset list: the real-data MC prediction (scaled to 2.1433e20 POT) as Asimov data
real = yaml.safe_load(open('Configs_DataSetList/dataSetListConfig_RealData.yaml'))
out = []
for ds in real:
    d = {k: v for k, v in ds.items() if k != 'data'}
    d['selectedDataEntry'] = 'Asimov'
    out.append(d)
hdr = ("# Asimov dataset at the data exposure (2.1433e20 POT), for the N-X uncertainty breakdown.\n"
       "# Built from dataSetListConfig_RealData.yaml: same MC entries and weights (POT, livetime and rock\n"
       "# scalings included), with selectedDataEntry = \"Asimov\", so GUNDAM uses the MC prediction as data.\n"
       "# No real data is read.\n")
new_file(DSL_NEW, hdr + yaml.safe_dump(out, sort_keys=False, width=200))

# ---- 2. run configs
created = [DSL_NEW]
for v in VARS:
    src_nx, src_all = f'RunConfigs/{v}/Asimov_NminusX', f'RunConfigs/{v}/Asimov_Containment'
    dst = f'RunConfigs/{v}/Asimov_dataPOT_NminusX'
    os.makedirs(dst, exist_ok=False)
    pairs = [(f'{src_all}/config_Fitter_FakeData_{v}.yaml', f'{dst}/config_Fitter_all_{v}.yaml'),
             (f'{src_all}/config_CalcXSec_FakeData_{v}.yaml', f'{dst}/config_CalcXSec_all_{v}.yaml')]
    for t in TAGS:
        pairs += [(f'{src_nx}/config_Fitter_{t}_{v}.yaml', f'{dst}/config_Fitter_{t}_{v}.yaml'),
                  (f'{src_nx}/config_CalcXSec_{t}_{v}.yaml', f'{dst}/config_CalcXSec_{t}_{v}.yaml')]
    for src, dpath in pairs:
        s = open(src).read()
        s, k = re.subn(r'^(\s*type:\s*)"PoissonLLH"', rf'\1"{LLH}"', s, flags=re.M)
        assert k == 1, (src, k)
        if 'Fitter' in os.path.basename(dpath):
            s, k = re.subn(r'Configs_DataSetList/dataSetListConfig_Asimov\.yaml',
                           'Configs_DataSetList/dataSetListConfig_Asimov_dataPOT.yaml', s)
            assert k == 1, (src, k)
        else:
            assert 'dataSetListConfig_True.yaml' in s, src
        note = (f'# Data-POT Asimov N-X: copy of {src} with the likelihood set to {LLH}'
                + (' and the Asimov dataset scaled to the data POT (dataSetListConfig_Asimov_dataPOT.yaml).\n'
                   if 'Fitter' in os.path.basename(dpath) else '.\n'))
        new_file(dpath, note + s)
        created.append(dpath)

# ---- 3. references exist
missing = [(p, q) for p in created for l in open(p) if not l.lstrip().startswith('#')
           for q in re.findall(r'\$\{GUNDAM_CONFIG_DIR\}/([^"\s]+)', l) if not os.path.exists(q)]
print(len(created), 'files created; missing references:', missing)
