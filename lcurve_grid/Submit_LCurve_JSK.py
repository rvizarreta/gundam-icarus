# L-curve scan following Jaesung Kim's procedure (see grid_executable_lcurve_jsk.sh).
# Run on the GPVM, after MakeCovMat_JSK.C and the config tar.
# python3 Submit_LCurve_JSK.py           -> prints the jobsub commands only
# python3 Submit_LCurve_JSK.py --submit  -> submits
# add --pair <name> to do only one pair
import os, sys

DoSUBMIT = '--submit' in sys.argv
PAIRS = ['dpT_and_dalphaT', 'muon_angle_and_opening_angle']
if '--pair' in sys.argv: PAIRS = [sys.argv[sys.argv.index('--pair') + 1]]
START, STOP, STEP = -1.20, 1.00, 0.001      # Jaesung: MakeCovMat.C / MakeConfigs.py
CHUNK = 10                                  # lambdas per job
NThreads = 4
SCAN = 'jsk_lcurve'
RUNCONFIG = 'RealData_lnN'

PNFS = '/pnfs/icarus/scratch/users/rvizarr/lcurve'
gundam_Tar = f'{PNFS}/tars/local_gundam_b133996e.tar'
config_Tar = f'{PNFS}/tars/local_config_jsk.tar'
input_File = f'{PNFS}/inputs/icarus_numi_numu_mc_onbeam_offbeam_syst_gundam.root'

# same accumulation as MakeCovMat.C
lams, x = [], START
while x <= STOP + 0.5 * STEP:
    lams.append(f'{x:1.3f}'); x += STEP
NJOBS = (len(lams) + CHUNK - 1) // CHUNK
here = os.path.dirname(os.path.abspath(__file__))

for P in PAIRS:
    print(f'{P}: {len(lams)} lambdas ({lams[0]} ... {lams[-1]}), {NJOBS} jobs of {CHUNK}')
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
"file://{here}/grid_executable_lcurve_jsk.sh" \\
--dest {PNFS}/output/{SCAN}/{P} \\
--gundamTar {gundam_Tar} \\
--configTar {config_Tar} \\
--inputFile {input_File} \\
--pair {P} \\
--threads {NThreads} \\
--runconfig {RUNCONFIG} \\
--start {START} --stop {STOP} --step {STEP} --chunk {CHUNK}
'''
    print(cmd)
    if DoSUBMIT:
        os.system(cmd)
