#!/usr/bin/env python3
"""Build the sum-regularisation covariance matrix for a template parameter set.

Penalty (Jaesung Kim's scheme):  lam * (sum_i (p_i - p0))^2  =  (p-p0)^T Cinv (p-p0)
with Cinv = lam*J + eps*I  (J = all-ones; eps makes it invertible).
GUNDAM wants C, so we store C = (1/eps) * [I - lam/(eps+N*lam) * J]  (Sherman-Morrison).
N is read from the template parameter binning file (one parameter per bin, overflow included).
p0 is the prior: 1 for Norm templates (p = c), 0 for lnN templates (p = ln c).

Usage: python3 make_sumreg_covmat.py <binning.txt> <out.root> [log10_lambda] [eps] [prior]
"""
import sys, math


def n_params(binning):
    with open(binning) as f:
        return len([l for l in f if l.strip() and not l.lstrip().startswith(("variables", "#"))])


def write(binning, out, log10lam=-0.272, eps=1e-3, prior=1.0, verbose=True):
    import ROOT
    lam = 10**log10lam
    N = n_params(binning)
    a = lam/(eps + N*lam)
    C = ROOT.TMatrixD(N, N)
    Cinv = ROOT.TMatrixD(N, N)
    for i in range(N):
        for j in range(N):
            d = 1.0 if i == j else 0.0
            C[i][j] = (d - a)/eps
            Cinv[i][j] = lam + eps*d
    p0 = ROOT.TVectorD(N)
    for i in range(N):
        p0[i] = prior

    prod = ROOT.TMatrixD(C, ROOT.TMatrixD.kMult, Cinv)
    maxdev = max(abs(prod[i][j] - (1.0 if i == j else 0.0)) for i in range(N) for j in range(N))

    f = ROOT.TFile(out, "RECREATE")
    C.Write("SumRegCovMat")
    p0.Write("PriorVals")
    f.Close()

    if verbose:
        print(f"{out}: N={N}, log10(lam)={log10lam}, lam={lam:.5f}, eps={eps}, prior={prior}")
        print(f"  max|C*Cinv - I| = {maxdev:.2e}")
        print(f"  1-sigma common shift of all templates = 1/sqrt(lam*N^2 + eps*N) = {1/math.sqrt(lam*N*N + eps*N):.3f}")
    return maxdev


if __name__ == "__main__":
    write(sys.argv[1], sys.argv[2],
          float(sys.argv[3]) if len(sys.argv) > 3 else -0.272,
          float(sys.argv[4]) if len(sys.argv) > 4 else 1e-3,
          float(sys.argv[5]) if len(sys.argv) > 5 else 1.0)
