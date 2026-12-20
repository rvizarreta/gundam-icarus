import os, sys

DoSUBMIT = False
START, STOP, STEP = -2.0, 2.0, 0.1          # log10 lambda grid
PAIRS = ['dpT_and_dalphaT', 'muon_angle_and_opening_angle']
NThreads = 4
SCAN = 'grid0p1'                            # output subfolder name for this scan

PNFS = '/pnfs/icarus/scratch/users/rvizarr/lcurve'
gundam_Tar = f'{PNFS}/tars/local_gundam.tar'
config_Tar = f'{PNFS}/tars/local_config.tar'
input_File = f'{PNFS}/inputs/icarus_numi_numu_mc_onbeam_offbeam_syst_gundam.root'

n = int(round((STOP - START) / STEP))
lams = [f'{START + i * STEP:.3f}'.replace('-0.000', '0.000') for i in range(n + 1)]
here = os.path.dirname(os.path.abspath(__file__))
tags = ['L' + L.replace('-', 'm').replace('.', 'p') for L in lams]
missing = [t for t in tags if not os.path.isdir(os.path.join(here, '..', 'configs', 'Configs_ParameterSet', 'TemplateParameters', 'lcurve', t))]
if missing:
    sys.exit(f'Matrices missing for {missing}: run make_lcurve_matrices.sh first, then rebuild the config tar')
print(f'{len(lams)} lambdas: {lams[0]} ... {lams[-1]}')

for P in PAIRS:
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
--expected-lifetime 8h \\
-N {len(lams)} \\
"file://{here}/grid_executable_lcurve.sh" \\
--dest {PNFS}/output/{SCAN}/{P} \\
--gundamTar {gundam_Tar} \\
--configTar {config_Tar} \\
--inputFile {input_File} \\
--pair {P} \\
--tags {",".join(tags)} \\
--threads {NThreads}
'''
    print(cmd)
    if DoSUBMIT:
        os.system(cmd)
