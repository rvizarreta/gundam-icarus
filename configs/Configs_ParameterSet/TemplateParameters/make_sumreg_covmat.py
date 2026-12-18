#!/usr/bin/env python3
"""Build the sum-regularisation covariance matrix for a template parameter set.

Penalty (Jaesung Kim's scheme):  lam * (sum_i (c_i - 1))^2  =  (c-1)^T Cinv (c-1)
with Cinv = lam*J + eps*I  (J = all-ones; eps makes it invertible).
GUNDAM wants C, so we store C = (1/eps) * [I - lam/(eps+N*lam) * J]  (Sherman-Morrison).
N is read from the template parameter binning file (one parameter per bin, overflow included).

Usage: python3 make_sumreg_covmat.py <binning.txt> <out.root> [log10_lambda] [eps]
"""
import sys, math, ROOT

binning, out = sys.argv[1], sys.argv[2]
log10lam = float(sys.argv[3]) if len(sys.argv) > 3 else -1.022
eps      = float(sys.argv[4]) if len(sys.argv) > 4 else 1e-3
lam = 10**log10lam

with open(binning) as f:
    rows = [l for l in f if l.strip() and not l.lstrip().startswith(("variables", "#"))]
N = len(rows)

a = lam/(eps + N*lam)
C = ROOT.TMatrixD(N, N)
Cinv = ROOT.TMatrixD(N, N)
for i in range(N):
    for j in range(N):
        d = 1.0 if i == j else 0.0
        C[i][j] = (d - a)/eps
        Cinv[i][j] = lam + eps*d
prior = ROOT.TVectorD(N)
for i in range(N):
    prior[i] = 1.0

prod = ROOT.TMatrixD(C, ROOT.TMatrixD.kMult, Cinv)
maxdev = max(abs(prod[i][j] - (1.0 if i == j else 0.0)) for i in range(N) for j in range(N))

f = ROOT.TFile(out, "RECREATE")
C.Write("SumRegCovMat")
prior.Write("PriorVals")
f.Close()

print(f"{out}: N={N}, log10(lam)={log10lam}, lam={lam:.5f}, eps={eps}")
print(f"  max|C*Cinv - I| = {maxdev:.2e}")
print(f"  1-sigma common shift of all templates = 1/sqrt(lam*N^2 + eps*N) = {1/math.sqrt(lam*N*N + eps*N):.3f}")
