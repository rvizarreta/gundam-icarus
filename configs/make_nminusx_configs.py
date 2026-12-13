"""Build the N-X config sets for the 7 observables from their current Asimov_Containment configs.
Run from gundam-icarus/configs. Creates only new files; nothing existing is modified."""
import os, re

VARS = ['dpT', 'dalphaT', 'dpTT', 'dphiT', 'muon_angle', 'opening_angle', 'proton_momentum']
TAGS = ['noDet', 'noFlux', 'noXsec', 'noXsecSignal', 'noXsecBkgd', 'noG4', 'noSyst', 'noBkg']
G = '"${GUNDAM_CONFIG_DIR}/'
SET = {
    'DetSys': 'Configs_ParameterSet/DetSys/parameterSet_DetSys.yaml',
    'Flux': 'Configs_ParameterSet/Flux/parameterSet_Flux.yaml',
    'GENIE': 'Configs_ParameterSet/GENIE/parameterSet_GENIE.yaml',
    'G4': ['Configs_ParameterSet/G4/parameterSet_G4Proton.yaml',
           'Configs_ParameterSet/G4/parameterSet_G4Piplus.yaml',
           'Configs_ParameterSet/G4/parameterSet_G4Piminus.yaml'],
    'Bkg': 'Configs_ParameterSet/BackgroundFit/parameterSet_backgroundFit_true_w_binbybin.yaml',
}
DESC = {
    'noDet': 'detector set removed', 'noFlux': 'flux set removed', 'noXsec': 'GENIE set removed',
    'noXsecSignal': 'GENIE replaced by parameterSet_GENIE_Bkgd.yaml (signal dials removed)',
    'noXsecBkgd': 'GENIE replaced by parameterSet_GENIE_Signal.yaml (background dials removed)',
    'noG4': 'three G4 sets removed', 'noSyst': 'template parameters only', 'noBkg': 'background-fit set removed',
}


def ref(f, key):
    vals = [l for l in open(f) if re.match(rf'\s*{key}:', l)]
    assert len(vals) == 1, (f, key, vals)
    return re.search(r'\}/([^"]+)"', vals[0]).group(1)


def nx_list(lines, tag):
    """Apply the N-X change for `tag` to the entries of a parameter-set list."""
    def drop(paths):
        paths = paths if isinstance(paths, list) else [paths]
        out = [l for l in lines if not any(p in l for p in paths)]
        assert len(out) == len(lines) - len(paths), (tag, paths)
        return out

    def swap(new):
        assert sum(SET['GENIE'] in l for l in lines) == 1
        return [l.replace(SET['GENIE'], new) for l in lines]

    if tag == 'noDet': return drop(SET['DetSys'])
    if tag == 'noFlux': return drop(SET['Flux'])
    if tag == 'noXsec': return drop(SET['GENIE'])
    if tag == 'noXsecSignal': return swap('Configs_ParameterSet/GENIE/parameterSet_GENIE_Bkgd.yaml')
    if tag == 'noXsecBkgd': return swap('Configs_ParameterSet/GENIE/parameterSet_GENIE_Signal.yaml')
    if tag == 'noG4': return drop(SET['G4'])
    if tag == 'noBkg': return drop(SET['Bkg'])
    if tag == 'noSyst':
        out = [l for l in lines if 'TemplateParameters/' in l]
        assert len(out) == 1
        return out


def write(p, s, created):
    if os.path.exists(p):
        old = [l for l in open(p) if l.strip() and not l.lstrip().startswith('#')]
        new = [l for l in s.splitlines(keepends=True) if l.strip() and not l.lstrip().startswith('#')]
        assert old == new, f'{p} exists with different content'
        return                       # already there (dpT, made earlier) and identical
    open(p, 'w').write(s)
    created.append(p)


created = []
for v in VARS:
    base = f'RunConfigs/{v}/Asimov_Containment'
    fit_p, xs_p = f'{base}/config_Fitter_FakeData_{v}.yaml', f'{base}/config_CalcXSec_FakeData_{v}.yaml'
    lst = ref(fit_p, 'parameterSetList')
    assert lst == ref(xs_p, 'parameterSetList')
    ts = ref(xs_p, 'fitSampleSetConfig')
    lbase = os.path.basename(lst)[len('parameterSetList_true_'):-len('.yaml')]
    tbase = os.path.basename(ts)[:-len('.yaml')]

    # 1. parameter-set lists
    entries = [l for l in open(lst) if l.strip().startswith('- ')]
    for t in TAGS:
        body = ''.join(nx_list(entries, t))
        hdr = (f"# N-X run '{t}' for {v}: copy of {os.path.basename(lst)} with {DESC[t]}.\n")
        write(f'Configs_ParameterSetList/parameterSetList_true_{lbase}_NX_{t}.yaml', hdr + body, created)

    # 2. true fit samples with the flux-integral uncertainty off (noFlux, noSyst)
    s = open(ts).read()
    m = re.findall(r'stdDev:\s*5\.78333e\+10[^\n]*', s)
    assert len(m) == 1, (ts, m)
    s = s.replace(m[0], 'stdDev: 0 # N-X: flux-integral uncertainty switched off (Howard, Kiyoung)')
    ts_nf = f'Configs_FitSampleSet/{tbase}_noFluxInt.yaml'
    write(ts_nf, f'# N-X (noFlux, noSyst): copy of {tbase}.yaml with the flux-integral stdDev set to 0.\n' + s, created)

    # 3. run configs
    out = f'RunConfigs/{v}/Asimov_NminusX'
    os.makedirs(out, exist_ok=True)
    fit, xs = open(fit_p).read(), open(xs_p).read()
    L = os.path.basename(lst) + '"'
    T = os.path.basename(ts) + '"'
    assert fit.count(L) == 1 and xs.count(L) == 1 and xs.count(T) == 1
    for t in TAGS:
        nl = f'parameterSetList_true_{lbase}_NX_{t}.yaml"'
        write(f'{out}/config_Fitter_{t}_{v}.yaml',
              f'# N-X fitter config ({t}), {v}. Copy of Asimov_Containment/config_Fitter_FakeData_{v}.yaml; only parameterSetList changed.\n'
              + fit.replace(L, nl), created)
        x2, note = xs.replace(L, nl), 'parameterSetList (must match the fitter) changed'
        if t in ('noFlux', 'noSyst'):
            x2 = x2.replace(T, os.path.basename(ts_nf) + '"')
            note += ', and the true fit samples use the flux-integral stdDev = 0 file'
        write(f'{out}/config_CalcXSec_{t}_{v}.yaml',
              f'# N-X CalcXSec config ({t}), {v}. Copy of Asimov_Containment/config_CalcXSec_FakeData_{v}.yaml; {note}.\n' + x2,
              created)

# 4. every ${GUNDAM_CONFIG_DIR} path in the new files must exist (commented lines skipped)
missing = []
for p in created:
    for l in open(p):
        if l.lstrip().startswith('#'):
            continue
        for q in re.findall(r'\$\{GUNDAM_CONFIG_DIR\}/([^"\s]+)', l):
            if not os.path.exists(q):
                missing.append((p, q))
print(len(created), 'files created; missing references:', missing)
