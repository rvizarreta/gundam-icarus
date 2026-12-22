# N-minus-X jobs (one per pair and tag) at the L-curve lambda, see grid_executable_nminusx_jsk.sh.
# python3 Submit_NminusX_JSK.py [--pair <name>] [--tag <tag>] [--submit]
import os, sys

DoSUBMIT = '--submit' in sys.argv
LAMBDA = {                                   # log10 lambda, Notebooks/DrawLCurve_JSK.ipynb, 21 Dec 2026
    'dpT_and_dalphaT': '-1.099',
    'muon_angle_and_opening_angle': '-0.027',
}
PAIRS = list(LAMBDA)
if '--pair' in sys.argv: PAIRS = [sys.argv[sys.argv.index('--pair') + 1]]
TAGS = ['all', 'noDetG4', 'noXsecBkgd', 'noXsecSignal', 'noFlux', 'noSyst']   # his FullSyst, DetectorAndGEANT4, xsecBkgd, xsecSignal, Flux, NoSyst
if '--tag' in sys.argv: TAGS = [sys.argv[sys.argv.index('--tag') + 1]]
NThreads, NToys, Seed = 8, 10000, 1          # Jaesung RunGUNDAM_NminusOne.py (261012): -t 8, NToys = 10000, -s 1
RUNCONFIG = 'Asimov_dataPOT_NminusX_jsk'
SCAN = 'jsk_nminusx'

PNFS = '/pnfs/icarus/scratch/users/rvizarr/lcurve'
gundam_Tar = f'{PNFS}/tars/local_gundam_b133996e.tar'
config_Tar = f'{PNFS}/tars/local_config_jsk_nminusx.tar'
input_File = f'{PNFS}/inputs/icarus_numi_numu_mc_onbeam_offbeam_syst_gundam.root'
here = os.path.dirname(os.path.abspath(__file__))

for P in PAIRS:
  for TAG in TAGS:
    print(f'{P} {TAG}: log10 lambda = {LAMBDA[P]}')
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
-N 1 \\
"file://{here}/grid_executable_nminusx_jsk.sh" \\
--dest {PNFS}/output/{SCAN}/{P} \\
--gundamTar {gundam_Tar} \\
--configTar {config_Tar} \\
--inputFile {input_File} \\
--pair {P} \\
--log10lambda {LAMBDA[P]} \\
--threads {NThreads} --ntoys {NToys} --seed {Seed} \\
--runconfig {RUNCONFIG} --tag {TAG}
'''
    print(cmd)
    if DoSUBMIT:
        os.system(cmd)
