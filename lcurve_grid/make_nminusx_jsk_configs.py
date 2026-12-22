# N-minus-X configs for the joint fits, following Jaesung Kim's RunGUNDAM_NminusOne.py
# (gundam_configs 435f443, run_configs/261012_FixFluxIntegralThrow_AndBB; categories of the 261012 version):
#   all (FullSyst), noDetG4 (DetectorAndGEANT4), noXsecBkgd (xsecBkgd: signal GENIE dials only, no BackgroundFit),
#   noXsecSignal (xsecSignal: background GENIE dials only), noFlux (Flux),
#   noSyst (NoSyst, template sets only; in his 260311 version, not in 261012; paper Sec. VI stat-only component).
#   Asimov at the data POT, StatCovariance, template matrices at the L-curve lambda (set by the grid job).
# Flux integral in calcXsec: thrown in every category except noFlux and noSyst (his 260311 version of the same script:
#   NoNormSmearing for Flux, SmearFlux otherwise; our flux treatment is kept, decision of 21 Dec 2026).
# His N-minus-Flux list also drops the Cosmic Slice set; we have no such set.
# Run from gundam-icarus/configs on the Mac:  python3 ../lcurve_grid/make_nminusx_jsk_configs.py
import os, re

PAIRS = {
  'dpT_and_dalphaT': dict(psl='parameterSetList_true_dpT_and_dalphaT_containedOnly_sumReg_lnN',
                          fs='fitSamples_true_dpT_and_dalphaT_containedOnly'),
  'muon_angle_and_opening_angle': dict(psl='parameterSetList_true_muon_angle_and_opening_angle_sumReg_lnN',
                                       fs='fitSamples_true_muon_angle_and_opening_angle'),
}
GENIE = '"${GUNDAM_CONFIG_DIR}/Configs_ParameterSet/GENIE/parameterSet_GENIE.yaml"'
DROP = {
  'all':          [],
  'noDetG4':      ['DetSys/parameterSet_DetSys.yaml', 'G4/parameterSet_G4Proton.yaml', 'G4/parameterSet_G4Piplus.yaml', 'G4/parameterSet_G4Piminus.yaml'],
  'noXsecBkgd':   ['BackgroundFit/parameterSet_backgroundFit_true_w_binbybin.yaml'],
  'noXsecSignal': [],
  'noFlux':       ['Flux/parameterSet_Flux.yaml'],
  'noSyst':       [],
}
SWAP_GENIE = {'noXsecBkgd': 'parameterSet_GENIE_Signal.yaml', 'noXsecSignal': 'parameterSet_GENIE_Bkgd.yaml'}
RC = 'Asimov_dataPOT_NminusX_jsk'

def write_new(path, text):
    if os.path.exists(path):
        assert open(path).read() == text, f'{path} exists and differs'
        return 'same'
    open(path, 'w').write(text); return 'new'

for P, c in PAIRS.items():
    base = open(f'Configs_ParameterSetList/{c["psl"]}.yaml').read()
    # true samples without the flux-integral throw (only "Constant flux" stdDev set to 0)
    fs = open(f'Configs_FitSampleSet/{c["fs"]}.yaml').read()
    fs0, n = re.subn(r'(- name: "Constant flux"\n(?:.*\n)*?\s+stdDev: )[0-9.eE+-]+', r'\g<1>0', fs)
    assert n == 2, n
    print(write_new(f'Configs_FitSampleSet/{c["fs"]}_noFluxInt.yaml', fs0), f'{c["fs"]}_noFluxInt.yaml')
    fitter0 = open(f'RunConfigs/{P}/RealData_lnN_jsk/config_Fitter_RealData_lnN_jsk_{P}.yaml').read()
    calc0 = open(f'RunConfigs/{P}/RealData_lnN_jsk/config_CalcXSec_RealData_lnN_jsk_{P}.yaml').read()
    os.makedirs(f'RunConfigs/{P}/{RC}', exist_ok=True)
    for tag, drops in DROP.items():
        lst = base
        for d in drops:
            line = f'- "${{GUNDAM_CONFIG_DIR}}/Configs_ParameterSet/{d}"\n'
            assert lst.count(line) == 1, (P, tag, d)
            lst = lst.replace(line, '')
        if tag == 'noSyst':                       # his NminusOne/NoSyst lists: the two template sets only
            lst = ''.join(l for l in base.splitlines(True) if 'TemplateParameters/' in l and not l.lstrip().startswith('#'))
            assert lst.count('\n') == 2, lst
        if tag in SWAP_GENIE:
            assert lst.count(GENIE) == 1
            lst = lst.replace(GENIE, GENIE.replace('parameterSet_GENIE.yaml', SWAP_GENIE[tag]))
        pslname = c['psl'] if tag == 'all' else f'{c["psl"]}_NX_{tag}'
        if tag != 'all':
            print(write_new(f'Configs_ParameterSetList/{pslname}.yaml', f'# N-minus-X ({tag}), from {c["psl"]}.yaml\n' + lst), pslname)
        f = fitter0.replace(f'Configs_DataSetList/dataSetListConfig_RealData_{P}.yaml', f'Configs_DataSetList/dataSetListConfig_Asimov_dataPOT_{P}.yaml')
        f = f.replace(f'Configs_ParameterSetList/{c["psl"]}.yaml', f'Configs_ParameterSetList/{pslname}.yaml')
        assert f'dataSetListConfig_Asimov_dataPOT_{P}.yaml' in f and pslname + '.yaml' in f
        k = calc0.replace(f'Configs_ParameterSetList/{c["psl"]}.yaml', f'Configs_ParameterSetList/{pslname}.yaml')
        if tag in ('noFlux', 'noSyst'):
            k = k.replace(f'Configs_FitSampleSet/{c["fs"]}.yaml', f'Configs_FitSampleSet/{c["fs"]}_noFluxInt.yaml')
            assert '_noFluxInt.yaml' in k
        assert pslname + '.yaml' in k
        hdr = f'# N-minus-X ({tag}) for {P}: made by lcurve_grid/make_nminusx_jsk_configs.py from RealData_lnN_jsk\n'
        print(write_new(f'RunConfigs/{P}/{RC}/config_Fitter_{RC}_{tag}_{P}.yaml', hdr + f), 'Fitter', P, tag)
        print(write_new(f'RunConfigs/{P}/{RC}/config_CalcXSec_{RC}_{tag}_{P}.yaml', hdr + k), 'CalcXSec', P, tag)
