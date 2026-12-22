# Copy of Jaesung Kim's CrossSectionToyUtil.CalcXsecFromThrows
# (github.com/jedori0228/gundam_configs, commit 435f443, run_configs/260311_LogNormal/CrossSectionToyUtil.py).
# Changed for this analysis, nothing else:
#  - sample names: ours are True_<var>_XS (his TrueSignal_<cut>_True<Var>); best fit from calcXsec/histograms/True_<var>_XS_TH1D
#  - TKI: the last dpT bin (800-99999 MeV/c, overflow) is not reported. His true samples use
#    binning_TruedeltaPT_NoOverFlow.txt (6 reported dpT bins, 6 + 6 = 12 = paper Table II ndof); each bin of a
#    calcXsec output is computed on its own, so dropping that column here is the same as leaving the bin out of the binning.
import numpy as np
import awkward as ak
import uproot

SAMPLES = {
    'TKI':     ('True_dpT_XS', 'True_dalphaT_XS'),
    'Angular': ('True_muon_angle_XS', 'True_opening_angle_XS'),
}
DROP_LAST_BIN_X = {'TKI': True, 'Angular': False}

def CalcXsecFromThrows(CalcXsecOutputFilepath, VarType):

    VarXName, VarYName = SAMPLES[VarType]

    with uproot.open(CalcXsecOutputFilepath) as f:

        df = f[f'calcXsec/throws/xsecThrow_TTree'].arrays(library='ak')

        NXSecBins = []
        for VarName in [VarXName, VarYName]:

            this_akarr_xsec = df[VarName]
            NToys = len(this_akarr_xsec)

            this_BinColNames = this_akarr_xsec.type.content.fields
            this_NXsecBin = len(this_BinColNames)

            this_arr_xsec = np.zeros((NToys, this_NXsecBin))
            for iBin in range(this_NXsecBin):
                this_arr_xsec[:,iBin] = this_akarr_xsec[this_BinColNames[iBin]].to_numpy()

            bf = f[f'calcXsec/histograms/{VarName}_TH1D'].to_numpy()[0]

            if VarName==VarXName and DROP_LAST_BIN_X[VarType]:
                this_arr_xsec = this_arr_xsec[:, :-1]
                bf = bf[:-1]
                this_NXsecBin -= 1
            NXSecBins.append(this_NXsecBin)

            if VarName==VarXName:
                arr_xsec = this_arr_xsec
                bestfit_vals = bf
            else:
                arr_xsec = np.hstack((arr_xsec, this_arr_xsec))
                bestfit_vals = np.append(bestfit_vals, bf)

        del df

        NXSecBins = np.array(NXSecBins)

        arr_xsec_log = np.log(arr_xsec)

        cov_log = np.cov(arr_xsec_log, rowvar=False)

        std_log = np.std(arr_xsec_log, axis=0)
        up_log = np.log(bestfit_vals) + std_log
        dn_log = np.log(bestfit_vals) - std_log

        up = np.exp(up_log)
        dn = np.exp(dn_log)

        final_up_err = up-bestfit_vals
        final_dn_err = bestfit_vals-dn

        NXSecBin_VarX = NXSecBins[0]
        NXSecBin_VarY = NXSecBins[1]

        SubIndices_VarX = np.arange(0, NXSecBin_VarX)
        SubIndices_VarY = np.arange(NXSecBin_VarX, NXSecBin_VarX+NXSecBin_VarY)

        return cov_log, bestfit_vals, (final_dn_err, final_up_err), NXSecBins, (SubIndices_VarX, SubIndices_VarY)
