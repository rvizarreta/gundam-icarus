// Copy of Jaesung Kim's MakeCovMat.C:
//   github.com/jedori0228/gundam_configs, commit 435f443,
//   run_configs/260311_LogNormal/TemplateSumRegCov_LCurve/MakeCovMat.C
// Only the variable names, the number of bins and the output folder are changed for this analysis.
// For each variable it writes one file with one matrix per log10(lambda), from -1.20 to 1.00 in steps of 0.001:
//   C^-1 = lambda * J, with each diagonal element multiplied by (1 + 1e-3 * r), r uniform in [0,1) from TRandom3(1),
//   stored inverted (C) as "SumRegCovMat_Log10Strength%1.3f", plus the prior vector "PriorVals" = 0 (log-normal templates).
// Usage (from configs/Configs_ParameterSet/TemplateParameters/): root -l -b -q ../../../lcurve_grid/MakeCovMat_JSK.C
void MakeCovMat_JSK(){

  std::vector<TString> VariableNames = {
"true_dpT_contained_lnN",
"true_dalphaT_contained_lnN",
"true_muon_angle_lnN",
"true_opening_angle_lnN",
  };

  // number of template parameters = number of bins in
  // binning_true_dpT_contained.txt, binning_true_dalphaT_deg_contained.txt,
  // binning_true_muon_angle.txt, binning_true_opening_angle.txt
  std::vector<int> NBins = {
11,
7,
7,
11
  };

  TRandom3 my_rand(1);

  double Log10Strength_min = -1.20;
  double Log10Strength_max = 1.00;
  double Log10Strength_d = 0.001;
  vector<double> Log10Strengths;
  double tmp_Log10Strength = Log10Strength_min;
  while(tmp_Log10Strength<=Log10Strength_max+0.5*Log10Strength_d){
    Log10Strengths.push_back(tmp_Log10Strength);
    tmp_Log10Strength += Log10Strength_d;
  }
  std::cout << "@ Number of lambda = " << Log10Strengths.size() << std::endl;

  gSystem->mkdir("lcurve_jsk", kTRUE);

  for(int i_var=0; i_var<VariableNames.size(); i_var++){

    TString VariableName = VariableNames[i_var];
    int NBin = NBins[i_var];

    TFile *out = new TFile("lcurve_jsk/SumRegCovMat_"+VariableName+".root", "RECREATE");

    for(int i_s=0; i_s<Log10Strengths.size(); i_s++){

      double Log10Strength = Log10Strengths[i_s];
      double Strength = pow(10., Log10Strength);

      TString RegStrName = TString::Format("%1.3f", Log10Strength);

      TMatrixTSym<double> xsec_cov(NBin);
      for(int ix=0; ix<NBin; ix++){
        for(int iy=0; iy<NBin; iy++){
          xsec_cov(ix, iy) = Strength;
          if(ix==iy){
            xsec_cov(ix, iy) *= (1 + my_rand.Rndm()*1E-3);
          }
        }
      }
      xsec_cov.Invert();
      xsec_cov.SetTol(1E-20);
      out->cd();
      xsec_cov.Write("SumRegCovMat_Log10Strength"+RegStrName);

    }
    // Prior vector
    TVectorD param_prior(NBin);
    for(int j=0; j<NBin; j++) param_prior[j] = 0;
    param_prior.Write("PriorVals");

    out->Close();

  }

}
