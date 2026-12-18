"""Correlation matrix of the joint dpT + dalphaT cross-section extraction (gundamCalcXsec output).

Usage: python plot_joint_correlation.py <asimov_XSec_dpT_and_dalphaT.root> [out_basename]
Reads calcXsec/matrices/correlationMatrix_TH2D (true bins: dpT 1-11, then dalphaT 1-7) and saves PDF + JPEG.
Run from gundam-icarus/Notebooks so that src/plot_gundam_stacked.py and ../style.mplstyle are found.
"""
import sys
from pathlib import Path
import numpy as np
import uproot
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "src"))
import plot_gundam_stacked as pgs  # header badge

N_DPT, N_DALPHAT = 11, 7


def main(xsec_file, out="joint_dpT_dalphaT_xsec_correlation"):
    cor = uproot.open(xsec_file)["calcXsec/matrices/correlationMatrix_TH2D"].values()
    n1, N = N_DPT, N_DPT + N_DALPHAT
    assert cor.shape == (N, N), cor.shape
    with plt.style.context(str(HERE.parent / "style.mplstyle")):
        plt.rcParams["font.sans-serif"] = ["DejaVu Sans"]
        fig, ax = plt.subplots(figsize=(6.5, 6.0))
        im = ax.pcolormesh(np.arange(N + 1), np.arange(N + 1), cor.T, cmap="RdBu_r", vmin=-1, vmax=1)
        ax.set_xlim(0, N); ax.set_ylim(0, N); ax.set_aspect("equal")
        ax.axvline(n1, color="black", lw=1.5); ax.axhline(n1, color="black", lw=1.5)
        ticks = np.arange(N) + 0.5
        lab = [str(i + 1) for i in range(N_DPT)] + [str(i + 1) for i in range(N_DALPHAT)]
        ax.set_xticks(ticks); ax.set_xticklabels(lab, fontsize=9)
        ax.set_yticks(ticks); ax.set_yticklabels(lab, fontsize=9)
        ax.minorticks_off(); ax.tick_params(top=False, right=False, length=3)
        axlab = r"True bin:  $\delta p_T$  |  $\delta\alpha_T$"
        ax.set_xlabel(axlab, fontsize=13, fontweight="bold"); ax.set_ylabel(axlab, fontsize=13, fontweight="bold")
        cb = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.03)
        cb.set_label("Correlation coefficient", fontsize=13, fontweight="bold")
        cb.ax.tick_params(labelsize=10); cb.set_ticks([-1, -0.5, 0, 0.5, 1])
        pgs._mark_header(ax, r"$\bf{ICARUS}$ MC ASIMOV" + "\nJoint fit, NuMI 2.14$\\times10^{20}$ POT",
                         fontsize=12, subtitle_fontsize=10)
        fig.savefig(out + ".pdf", bbox_inches="tight")
        fig.savefig(out + ".jpg", dpi=300, bbox_inches="tight")
        plt.close(fig)


if __name__ == "__main__":
    main(*sys.argv[1:])
