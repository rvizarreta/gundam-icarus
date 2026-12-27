# Goodness-of-fit toy fits following Jaesung Kim (see grid_executable_toyfit_jsk.sh).
# python3 Submit_ToyFit_JSK.py [--pair <name>] [--ntoys N] [--submit]
import os, sys

DoSUBMIT = '--submit' in sys.argv
LAMBDA = {'dpT_and_dalphaT': '0.520', 'muon_angle_and_opening_angle': '-0.027'}   # same as the data fit (Submit_Final_JSK.py)
PAIRS = list(LAMBDA)
if '--pair' in sys.argv: PAIRS = [sys.argv[sys.argv.index('--pair') + 1]]
NTOYFITS = int(sys.argv[sys.argv.index('--ntoys') + 1]) if '--ntoys' in sys.argv else None
if NTOYFITS is None: sys.exit('give --ntoys N (his older RunGUNDAM.py: NToyFits = 1000)')
CHUNK = 10                                   # toys per job
NThreads = 8                                 # Jaesung: -t 8
RUNCONFIG = 'RealData_lnN_jsk_toy'
SCAN = 'jsk_toyfit'

PNFS = '/pnfs/icarus/scratch/users/rvizarr/lcurve'
gundam_Tar = f'{PNFS}/tars/local_gundam_b133996e.tar'
config_Tar = f'{PNFS}/tars/local_config_jsk_toy.tar'
input_File = f'{PNFS}/inputs/icarus_numi_numu_mc_onbeam_offbeam_syst_gundam.root'
here = os.path.dirname(os.path.abspath(__file__))
NJOBS = (NTOYFITS + CHUNK - 1) // CHUNK

for P in PAIRS:
    TAG = 'L' + LAMBDA[P].replace('-', 'm').replace('.', 'p')
    print(f'{P}: log10 lambda = {LAMBDA[P]}, {NTOYFITS} toy fits in {NJOBS} jobs of {CHUNK}, output {SCAN}/{P}/{TAG}')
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
-N {NJOBS} \\
"file://{here}/grid_executable_toyfit_jsk.sh" \\
--dest {PNFS}/output/{SCAN}/{P}/{TAG} \\
--gundamTar {gundam_Tar} \\
--configTar {config_Tar} \\
--inputFile {input_File} \\
--pair {P} \\
--log10lambda {LAMBDA[P]} \\
--threads {NThreads} --chunk {CHUNK} \\
--runconfig {RUNCONFIG}
'''
    print(cmd)
    if DoSUBMIT:
        os.system(cmd)
