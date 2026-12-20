import os, sys

DoSUBMIT = False
START, STOP, STEP = -2.0, 2.0, 0.1          # log10 lambda grid
PAIRS = ['dpT_and_dalphaT', 'muon_angle_and_opening_angle']
NThreads = 4
SCAN = 'grid0p1'                            # output subfolder name for this scan
NTOYS = 0                                   # > 0: also run gundamCalcXsec with this many toys
LAMBDAS_BY_PAIR = {}                        # optional {pair: [log10 lambda, ...]}; overrides START/STOP/STEP
RUNCONFIG = 'RealData'                      # RunConfigs/<pair>/<RUNCONFIG>/config_{Fitter,CalcXSec}_<RUNCONFIG>_<pair>.yaml

PNFS = '/pnfs/icarus/scratch/users/rvizarr/lcurve'
gundam_Tar = f'{PNFS}/tars/local_gundam.tar'
config_Tar = f'{PNFS}/tars/local_config.tar'
input_File = f'{PNFS}/inputs/icarus_numi_numu_mc_onbeam_offbeam_syst_gundam.root'

n = int(round((STOP - START) / STEP))
grid = [START + i * STEP for i in range(n + 1)]
here = os.path.dirname(os.path.abspath(__file__))
def tags_for(P):
    lams = [f'{L:.3f}'.replace('-0.000', '0.000') for L in LAMBDAS_BY_PAIR.get(P, grid)]
    return ['L' + L.replace('-', 'm').replace('.', 'p') for L in lams]
missing = sorted({t for P in PAIRS for t in tags_for(P)
                  if not os.path.isdir(os.path.join(here, '..', 'configs', 'Configs_ParameterSet', 'TemplateParameters', 'lcurve', t))})
if missing:
    sys.exit(f'Matrices missing for {missing}: run make_lcurve_matrices.sh first, then rebuild the config tar')

for P in PAIRS:
    tags = tags_for(P)
    print(f'{P}: {len(tags)} lambdas: {", ".join(tags)}')
    cmd = f'''jobsub_submit \\
-G icarus \\
--role=Analysis \\
--resource-provides="usage_model=DEDICATED,OPPORTUNISTIC" \\
--lines '+FERMIHTC_AutoRelease=True' \\
--lines '+FERMIHTC_GraceMemory=2000' \\
--lines '+FERMIHTC_GraceLifetime=3600' \\
--cpu {NThreads} \\
--disk 20GB \\
--memory 8GB \\
--expected-lifetime 12h \\
-N {len(tags)} \\
"file://{here}/grid_executable_lcurve.sh" \\
--dest {PNFS}/output/{SCAN}/{P} \\
--gundamTar {gundam_Tar} \\
--configTar {config_Tar} \\
--inputFile {input_File} \\
--pair {P} \\
--tags {",".join(tags)} \\
--threads {NThreads} \\
--calcxsec {NTOYS} \\
--runconfig {RUNCONFIG}
'''
    print(cmd)
    if DoSUBMIT:
        os.system(cmd)
