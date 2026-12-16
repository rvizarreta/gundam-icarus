#!/bin/bash
# run_all_banff.sh
# Re-runs everything affected by the switch from BarlowLLH to BarlowLLH_BANFF_OA2021, one after the other:
#   1. real-data fit + cross-section extraction + prefit/postfit toys, 7 observables  (run_gundam_studies.sh --real)
#   2. binary-dial grid on real data, 7 observables x 8 points                         (run_binary_grid.sh)
#   3. N-X breakdown with the Asimov at the data POT, 7 observables                    (configs/run_nminusx_dataPOT.sh all)
# Before step 1 and 2, the outputs made with plain BarlowLLH are moved to old_BarlowLLH_<date>/ folders,
# so they are kept for comparison and nothing is overwritten.
# Each stage runs even if an earlier one had failures (each script writes its own summary).
#
# Usage (on the gpvm, inside tmux):
#   ./run_all_banff.sh 2>&1 | tee run_all_banff.log
#   ./run_all_banff.sh real grid       # only some stages (real, grid, nx)

BASE=/exp/icarus/app/users/rvizarr/gundam-icarus
GRID_OUT=/exp/icarus/data/users/rvizarr/gundam/binary_grid
TAG=old_BarlowLLH_$(date +%Y%m%d)
STAGES="${*:-real grid nx}"

cd "$BASE" || { echo "Cannot cd to $BASE"; exit 1; }

for st in $STAGES; do
  case $st in
    real)
      echo "######## [$(date +%F' '%H:%M)] STAGE real: back up old outputs"
      mkdir -p configs/$TAG
      for f in configs/real_containment_*.root configs/prefit_real_containment_*.root configs/postfit_real_containment_*.root; do
        [ -e "$f" ] && mv -n "$f" configs/$TAG/
      done
      echo "moved $(ls configs/$TAG | wc -l) files to configs/$TAG"
      echo "######## [$(date +%F' '%H:%M)] STAGE real: fits, extractions and toys"
      ./run_gundam_studies.sh --real
      ;;
    grid)
      echo "######## [$(date +%F' '%H:%M)] STAGE grid: back up old outputs"
      mkdir -p "$GRID_OUT/$TAG"
      for f in "$GRID_OUT"/binarygrid_*.root; do
        [ -e "$f" ] && mv -n "$f" "$GRID_OUT/$TAG/"
      done
      echo "moved $(ls "$GRID_OUT/$TAG" | wc -l) files to $GRID_OUT/$TAG"
      echo "######## [$(date +%F' '%H:%M)] STAGE grid: binary-dial grid"
      ./run_binary_grid.sh
      ;;
    nx)
      echo "######## [$(date +%F' '%H:%M)] STAGE nx: N-X at data POT"
      ( source setup_spack.sh
        cd GUNDAM-1.9.X && source setup_GUNDAM.sh && cd ../configs || exit 1
        ./run_nminusx_dataPOT.sh all )
      ;;
    *) echo "unknown stage: $st (use real, grid, nx)"; exit 1 ;;
  esac
done
echo "######## [$(date +%F' '%H:%M)] all stages done"
