from matplotlib.legend_handler import HandlerErrorbar
from matplotlib.container import ErrorbarContainer
import numpy as np

def _read_nuisflat_dir(file_dir, generator_name, branches, signal_expr,
                       nuisance_var, flux_binwidth_divided,
                       reweight_mode=None):
    """
    Read all nuisflat files from one directory and return the SELECTED
    dataframe (signal cut + reweight applied), the flux integral, and the
    number of files. Histogramming is left to the caller so the same df can
    be re-binned on multiple grids without re-reading files.

    Returns
    -------
    df_sel : pd.DataFrame with columns [nuisance_var, 'FinalWeight']
    flux_integral : float  (cm^-2)
    n_files : int
    """
    import uproot
    import pandas as pd
    import numpy as np
    import glob
    import os

    files = sorted(glob.glob(os.path.join(file_dir, f'output_{generator_name}_*.nuisflat.root')))
    if not files:
        raise FileNotFoundError(f'No files found in {file_dir}')

    # Skip empty (0-byte) files, e.g. from an interrupted copy; n_files below
    # counts only the files actually read so the normalization stays correct.
    _empty = [f for f in files if os.path.getsize(f) == 0]
    if _empty:
        print(f'WARNING: skipping {len(_empty)} empty file(s) in {file_dir}')
        files = [f for f in files if os.path.getsize(f) > 0]
    if not files:
        raise FileNotFoundError(f'All files in {file_dir} are empty')

    df_all = None
    flux_integral = None

    for f_path in files:
        with uproot.open(f_path) as f:
            read_branches = list(branches)
            if reweight_mode in ('QE_0p8', 'RES_0p8', 'MEC_0p8', 'QE_dpTShape', 'QE_ProtonPShape', 'RES_dpTShape') and 'Mode' not in read_branches:
                read_branches.append('Mode')
            elif reweight_mode == 'Q2_suppression' and 'Q2_true' not in read_branches:
                read_branches.append('Q2_true')

            df = f['FlatTree_VARS'].arrays(read_branches, library='pd')
            if df_all is None:
                df_all = df
                flux_vals = f['FlatTree_FLUX'].to_numpy()[0]
                flux_bins = f['FlatTree_FLUX'].to_numpy()[1]
                flux_integral = (
                    np.sum(flux_vals * np.diff(flux_bins))
                    if flux_binwidth_divided
                    else np.sum(flux_vals)
                )
                flux_integral *= 1e-4  # /m^2 -> /cm^2
            else:
                df_all = pd.concat([df_all, df], ignore_index=True)

    df_all['FinalWeight'] = df_all['InputWeight'] * df_all['fScaleFactor']

    if reweight_mode == 'QE_0p8':
        df_all['FinalWeight'] = df_all['FinalWeight'] * np.where(df_all['Mode'] == 1, 0.8, 1.0)
    elif reweight_mode == 'RES_0p8':
        df_all['FinalWeight'] = df_all['FinalWeight'] * np.where(
            df_all['Mode'].isin([11, 12, 13]), 0.8, 1.0
        )
    elif reweight_mode == 'MEC_0p8':
        df_all['FinalWeight'] = df_all['FinalWeight'] * np.where(
            df_all['Mode'].isin([2]), 0.8, 1.0
        )
    elif reweight_mode == 'Q2_suppression':
        # Same Q2-dependent suppression as the GUNDAM FakeData_Q2 dataset
        # config (Configs_DataSetList/dataSetListConfig_FakeData_Q2.yaml),
        # minus its category-4-7 cut (not available in the nuisflat tree;
        # signal_expr is applied downstream instead). Suppression is active
        # for 0.0 <= Q2 <= 0.7 GeV^2:
        #   f(Q2)  = -0.6*Q2*(Q2-0.7)/0.1225 + Q2*(Q2-0.35)/0.245
        #   weight = 1.0 - 0.7*(1.0 - f(Q2))**2
        # Q2_true in the nuisflat tree is in MeV^2 (checked on a sample file:
        # min 229.99, max 1.831e7, mean 6.066e5 -- i.e. mean ~0.607 GeV^2
        # once converted, consistent with MeV^2 rather than GeV^2), so it is
        # converted before applying the formula.
        q2 = df_all['Q2_true'].to_numpy(dtype=float) / 1e6  # MeV^2 -> GeV^2
        f_q2 = -0.6 * q2 * (q2 - 0.7) / 0.1225 + q2 * (q2 - 0.35) / 0.245
        suppression = 1.0 - 0.7 * np.power(1.0 - f_q2, 2)
        in_range = (q2 >= 0.0) & (q2 <= 0.7)
        df_all['FinalWeight'] = df_all['FinalWeight'] * np.where(in_range, suppression, 1.0)
    elif reweight_mode == 'QE_dpTShape':
        # QE-only true delta_pT SHAPE reweight (not a flat scale): ratio of
        # the NEUT and GENIE true delta_pT shapes for QE (abs(Mode)==1)
        # events, each area-normalized in the true_dpT_lp_genie binning used
        # by the template parameters (binnings/binning_true_dpT.txt, MeV/c):
        #   [0, 135, 246, 352, 465, 598, 800, inf]
        # NEUT shape built from the fhc_Nu14 + fhc_Nu-14 nuisflat samples
        # (InputWeight*fScaleFactor-weighted per species, to correctly
        # combine the numu/numubar statistics -- both were generated with
        # equal raw event counts, not proportional to their real flux
        # fractions, so an unweighted sum over-represents the numubar
        # component). GENIE shape from the true_interaction_mode==0 (QE)
        # subset of the GUNDAM input's events/full/signal tree, weighted by
        # ppfx_cv_weight. This ratio-of-normalized-shapes construction
        # preserves the total QE integral by construction (it is not an
        # extra normalization step). See
        # Configs_DataSetList/dataSetListConfig_FakeData_QE_dpTShape.yaml,
        # which applies the identical per-bin weights at reco level to the
        # fake data itself -- this reweight is what the fit must recover.
        #
        # BUGFIX (this line only, applied retroactively -- see git history /
        # conversation log for the original values): Mode is signed in the
        # NEUT/GENIE convention (negative for antineutrino interactions), so
        # QE must be selected via abs(Mode)==1, not Mode==1. The original
        # weights below were derived with Mode==1 only, which silently
        # selected zero events from the fhc_Nu-14 (numubar) sample for the
        # NEUT shape (verified: every Mode value in that sample is negative,
        # with QE at Mode==-1, ~19% of its signal events) -- i.e. the NEUT
        # shape was built from numu statistics alone despite the docstring
        # above describing a combined numu+numubar shape. Recomputed with
        # abs(Mode)==1 (numu=1,793,799 + numubar=386,313 QE signal events,
        # vs. numu-only=1,793,799 before): the correction factor
        # (new_shape/old_shape) is 0.96-1.10 across the 7 bins, growing with
        # delta_pT, i.e. NOT a rounding-level effect on the high bins.
        dpt_edges_gev = np.array([0.0, 0.135, 0.246, 0.352, 0.465, 0.598, 0.800, np.inf])
        dpt_weights = np.array([0.7846, 0.9967, 1.4091, 1.4249, 1.3291, 1.0962, 0.8216])
        dpt_vals = df_all[nuisance_var].to_numpy(dtype=float)
        bin_idx = np.clip(np.digitize(dpt_vals, dpt_edges_gev) - 1, 0, len(dpt_weights) - 1)
        qe_shape_weight = np.where(np.abs(df_all['Mode']) == 1, dpt_weights[bin_idx], 1.0)
        df_all['FinalWeight'] = df_all['FinalWeight'] * qe_shape_weight
    elif reweight_mode == 'QE_ProtonPShape':
        # QE-only true delta_pT SHAPE reweight from an ad hoc 15% reduction of
        # the leading proton's true momentum magnitude (direction unchanged),
        # motivated by committee review comment (Sec. 7.5): "a 10-20% reduction
        # in the leading proton momentum would directly impact [the] distribution
        # shape ... in ways that differ from normalization." Unlike QE_dpTShape
        # (a NEUT/GENIE cross-generator shape ratio), this is a single-generator
        # (GENIE) closure test: the "nominal" and "shifted" delta_pT shapes are
        # both built from the same GENIE QE (|Mode|==1) events, using the exact
        # transverse-momentum-imbalance construction in
        # ICARUS-NuMI-CC0pi-Selection/selection/include/mctruth.h::dpT_lp_genie
        # (verified to reproduce ICARUS_1muNp0pi_deltaPT event-by-event to
        # 5-6 sig figs from the raw nu_4mom/pmu_4mom/hm_pprot_4mom branches),
        # but with the leading proton's 3-momentum scaled by 0.85 before the
        # transverse projection. Because the transverse-projection operator is
        # linear, scaling the full 3-momentum by f scales its transverse
        # component by exactly f, so
        #   dpT_shifted = |transverse(p_mu) + 0.85 * transverse(p_proton)|
        # Both shapes are binned in the true_dpT_lp_genie template binning
        # (MeV/c): [0, 135, 246, 352, 465, 598, 800, inf], area-normalized, and
        # weight_i = shifted_shape_i / nominal_shape_i -- same
        # ratio-of-normalized-shapes construction as QE_dpTShape, so the total
        # QE integral is preserved by construction. NOTE: Mode is signed in the
        # NEUT/GENIE convention (negative for antineutrino interactions), so QE
        # is selected via abs(Mode)==1, not Mode==1 -- unlike the QE_dpTShape
        # block above, which only catches Mode==1 and silently drops the
        # fhc_Nu-14 (numubar) QE contribution. See
        # Configs_DataSetList/dataSetListConfig_FakeData_QE_ProtonP.yaml, which
        # applies the identical per-bin weights at reco level to the fake data
        # itself. Weights (computed once from the nuisflat sample, not derived
        # on the fly here):
        #   [0,135)     -> 0.9917
        #   [135,246)   -> 0.9598
        #   [246,352)   -> 1.1602
        #   [352,465)   -> 1.0216
        #   [465,598)   -> 1.0199
        #   [598,800)   -> 1.0084
        #   [800,inf)   -> 0.8977
        dpt_edges_gev = np.array([0.0, 0.135, 0.246, 0.352, 0.465, 0.598, 0.800, np.inf])
        dpt_weights = np.array([0.9917, 0.9598, 1.1602, 1.0216, 1.0199, 1.0084, 0.8977])
        dpt_vals = df_all[nuisance_var].to_numpy(dtype=float)
        bin_idx = np.clip(np.digitize(dpt_vals, dpt_edges_gev) - 1, 0, len(dpt_weights) - 1)
        qe_protonp_weight = np.where(np.abs(df_all['Mode']) == 1, dpt_weights[bin_idx], 1.0)
        df_all['FinalWeight'] = df_all['FinalWeight'] * qe_protonp_weight
    elif reweight_mode == 'RES_dpTShape':
        # RES-only true delta_pT SHAPE reweight (not a flat scale): ratio of
        # the GiBUU and GENIE true delta_pT shapes for RES (abs(Mode) in
        # {11,12,13}) events, each area-normalized in the true_dpT_lp_genie
        # binning used by the template parameters
        # (binnings/binning_true_dpT.txt, MeV/c):
        #   [0, 135, 246, 352, 465, 598, 800, inf]
        # Motivated by Smedley et al. (CC>1p0pi multi-proton technote, "A
        # Model Comparisons"): "GiBUU suggests a significantly more
        # RES-dominated signal than any of the other event generators,
        # likely owing to its unique treatment of FSI." (Fig. 33, relative
        # interaction-mode rates per generator). GiBUU shape built from the
        # fhc_Nu14 + fhc_Nu-14 nuisflat samples (InputWeight*fScaleFactor
        # weighted per species, combining numu/numubar statistics via
        # abs(Mode) -- same convention as QE_dpTShape/QE_ProtonPShape).
        # GENIE shape from the true_interaction_mode==1 (RES) subset of the
        # GUNDAM input's events/full/signal tree, weighted by
        # ppfx_cv_weight. This ratio-of-normalized-shapes construction
        # preserves the total RES integral by construction, exactly as
        # QE_dpTShape does for QE. See
        # Configs_DataSetList/dataSetListConfig_FakeData_RES_dpTShape.yaml,
        # which applies the identical per-bin weights at reco level to the
        # fake data itself -- this reweight is what the fit must recover.
        #
        # Weights computed once (not derived on the fly here), from:
        #   GiBUU RES sample: 6,512,643 weighted signal-mode events (fhc_Nu14
        #     + fhc_Nu-14, |Mode| in {11,12,13}, out of 45,821,245 total rows
        #     across 1,871 nuisflat files)
        #   GENIE RES sample: 16,466 weighted events from events/full/signal,
        #     true_interaction_mode==1 (raw per-bin counts: 1492, 3062, 3095,
        #     2581, 2251, 2354, 1631 -- ~2.0-2.6% relative statistical
        #     precision per bin)
        # Bin edges (MeV/c) and weights (GiBUU_shape_i / GENIE_shape_i):
        #   [0,135)     -> 1.1146
        #   [135,246)   -> 1.0263
        #   [246,352)   -> 1.0555
        #   [352,465)   -> 1.1365
        #   [465,598)   -> 1.0896
        #   [598,800)   -> 0.8452
        #   [800,inf)   -> 0.6291
        dpt_edges_gev = np.array([0.0, 0.135, 0.246, 0.352, 0.465, 0.598, 0.800, np.inf])
        dpt_weights = np.array([1.1146, 1.0263, 1.0555, 1.1365, 1.0896, 0.8452, 0.6291])
        dpt_vals = df_all[nuisance_var].to_numpy(dtype=float)
        bin_idx = np.clip(np.digitize(dpt_vals, dpt_edges_gev) - 1, 0, len(dpt_weights) - 1)
        res_shape_weight = np.where(df_all['Mode'].abs().isin([11, 12, 13]), dpt_weights[bin_idx], 1.0)
        df_all['FinalWeight'] = df_all['FinalWeight'] * res_shape_weight
    elif reweight_mode is not None:
        raise ValueError(f"Unknown reweight_mode: '{reweight_mode}'. "
                         f"Supported values: 'QE_0p8', 'RES_0p8', 'MEC_0p8', "
                         f"'Q2_suppression', 'QE_dpTShape', 'QE_ProtonPShape', "
                         f"'RES_dpTShape', None.")

    df_sel = df_all.query(signal_expr)[[nuisance_var, 'FinalWeight']].copy()
    return df_sel, flux_integral, len(files)


def _xsec_from_df(df_sel, nuisance_var, bin_edges, n_files, n_nucleons):
    """
    Histogram df_sel on bin_edges and normalize to a per-Ar cross-section
    shape: h / bin_width / n_files * n_nucleons.
    Flux normalization and scaling_power_of_10 are applied by the caller.
    """
    import numpy as np
    h = np.histogram(df_sel[nuisance_var], bins=bin_edges,
                     weights=df_sel['FinalWeight'])[0]
    bin_widths = np.diff(bin_edges)
    return h / bin_widths / n_files * n_nucleons


def _read_expected_xsec_txt(path):
    """
    Parse the plain-text "expected fake-data cross section" table (e.g.
    Notebooks/dpT/expected_fakedata_xsec.txt), generated from the truth-level
    events/full/signal tree in the GUNDAM input file -- see
    signal_xs_studies.ipynb Part 4 for the per-study weight formulas and
    Notebooks/export_expected_fakedata_xsec.py for the script that writes it.

    File format: a '#'-prefixed header line naming the columns, then one row
    per bin:
        bin_low_GeV   bin_high_GeV   <study_1>   <study_2>   ...
    The two bin-edge columns must be named 'bin_low' and 'bin_high' in the
    header (with or without the trailing '_GeV'/'_MeV' the header text may
    add for readability -- only the first token up to '_' is compared).

    Units: these values are already expressed in the shared display
    convention used throughout this file ("1e-37 cm^2/(GeV/c)/Ar", i.e. the
    same convention `scaling_power_of_10=1e37` produces from the NUISANCE
    flat trees) -- they are used as-is, with no further scaling applied.

    Returns
    -------
    bin_edges : np.ndarray, shape (n_bins+1,)
        Bin edges reconstructed from the low/high columns (validated to be
        contiguous: row i's high edge must equal row i+1's low edge).
    columns : dict[str, np.ndarray]
        One array per study column (as named in the header), each of shape
        (n_bins,).
    """
    import numpy as np

    with open(path) as f:
        raw_lines = [ln.rstrip('\n') for ln in f if ln.strip()]

    header_line = None
    data_lines = []
    for ln in raw_lines:
        if ln.lstrip().startswith('#'):
            # Keep the last (most complete) '#' line as the header -- earlier
            # ones may just be free-text provenance comments.
            if len(ln.split()) >= 3:
                header_line = ln
            continue
        data_lines.append(ln)

    if header_line is None:
        raise ValueError(
            f"No '#'-prefixed column-header line (with >=3 whitespace-"
            f"separated fields) found in {path}."
        )

    col_names = header_line.lstrip('#').split()
    first_two = [c.split('_')[0] for c in col_names[:2]]
    if first_two != ['bin', 'bin']:
        raise ValueError(
            f"Expected the first two columns of {path} to be bin-edge "
            f"columns named 'bin_low...' and 'bin_high...', got: "
            f"{col_names[:2]}"
        )
    study_names = col_names[2:]
    if not study_names:
        raise ValueError(f"No study columns found in the header of {path}.")

    rows = [[float(x) for x in ln.split()] for ln in data_lines]
    if not rows:
        raise ValueError(f"No data rows found in {path}.")
    rows = np.array(rows)
    if rows.shape[1] != len(col_names):
        raise ValueError(
            f"{path}: header has {len(col_names)} columns but data rows "
            f"have {rows.shape[1]}."
        )

    bin_low, bin_high = rows[:, 0], rows[:, 1]
    if not np.allclose(bin_low[1:], bin_high[:-1]):
        raise ValueError(
            f"Bin edges in {path} are not contiguous -- row i's high edge "
            f"must equal row i+1's low edge."
        )
    bin_edges = np.concatenate([bin_low, bin_high[-1:]])

    columns = {name: rows[:, 2 + i] for i, name in enumerate(study_names)}
    return bin_edges, columns


def _all_panels(fig, ax):
    """Main axes plus the ratio panel, if one has been created."""
    panels = [ax]
    rax = getattr(fig, '_nuisance_ratio_ax', None)
    if rax is not None:
        panels.append(rax)
    return panels


def _tighten_ylim(ax, headroom=1.12, new_hi=None):
    """
    Shrink the y-range to just above the tallest drawn point.

    Used once the legend has moved outside the axes: the headroom that was
    needed to keep the legend clear of the curves is now dead space.
    """
    ymax = None

    def _bump(value):
        nonlocal ymax
        if value is None or not np.isfinite(value):
            return
        ymax = value if ymax is None else max(ymax, value)

    for line in ax.get_lines():
        yd = np.asarray(line.get_ydata(), dtype=float)
        if yd.size:
            _bump(np.nanmax(yd))

    # hlines/vlines and errorbar bars are LineCollections, not Line2D.
    for coll in ax.collections:
        get_segments = getattr(coll, 'get_segments', None)
        if get_segments is None:
            continue
        for seg in get_segments():
            seg = np.asarray(seg, dtype=float)
            if seg.size:
                _bump(np.nanmax(seg[:, 1]))

    if new_hi is None:
        if ymax is None or ymax <= 0:
            return
        new_hi = ymax * headroom

    old_lo, old_hi = ax.get_ylim()
    ax.set_ylim(0, new_hi)

    # Header text (ICARUS/POT labels) is placed in DATA coordinates just above the old
    # y-limit, so it has to follow the limit down or it floats away from the axes.
    # Anything anchored at/above the old top is moved, keeping the same fraction of the
    # axes height above the top as before.
    #
    # The header of the histogram-style plots is made of annotations: a few are anchored
    # in data coordinates (the ICARUS word, the second line) and the rest (the DATA box
    # and the text after it) are anchored to the previous annotation, so only the data-
    # anchored ones need to move. For an annotation the data anchor is .xy; the text
    # position .xyann follows it unless it is an offset (e.g. 'offset points').
    from matplotlib.text import Annotation
    old_span = old_hi - old_lo
    new_span = new_hi - 0.0

    def _moved(y):
        return new_hi + (y - old_hi) / old_span * new_span

    for txt in ax.texts:
        if isinstance(txt, Annotation):
            if txt.xycoords != 'data':
                continue
            x, y = txt.xy
            if y < old_hi - 0.02 * old_span:
                continue
            txt.xy = (x, _moved(y))
            if txt.anncoords == 'data':
                xt, yt = txt.xyann
                txt.xyann = (xt, _moved(yt))
        else:
            if txt.get_transform() is not ax.transData:
                continue
            x, y = txt.get_position()
            if y >= old_hi - 0.02 * old_span:
                txt.set_position((x, _moved(y)))


class _MarkerOnlyErrorbarHandler(HandlerErrorbar):
    """Legend handle for data points drawn with ax.errorbar: thin cross (error bars) with
    the marker on top, so the marker shape is not hidden by thick bars and caps."""
    def create_artists(self, *args, **kwargs):
        arts = list(super().create_artists(*args, **kwargs))
        # Bars and caps as in the plotted data, with the marker drawn last (on top), so the dot stays
        # visible at the center of the cross.
        is_dot = lambda a: hasattr(a, 'get_marker') and a.get_marker() == 'o'
        for a in arts:
            if is_dot(a):
                continue
            if hasattr(a, 'set_markersize'):      # caps: same size and thickness as the data points
                a.set_markersize(6)
                a.set_markeredgewidth(1.5)
            if hasattr(a, 'set_linewidth'):
                a.set_linewidth(1.5)
        return [a for a in arts if not is_dot(a)] + [a for a in arts if is_dot(a)]



def _content_top_in_x_range(ax, x0, x1):
    """
    Highest y (data units) reached by anything drawn in ax (curves, data points, error
    bars) between x0 and x1. Segments that only cross the range count too.
    """
    best = -np.inf

    def _consider(xs, ys, as_points):
        nonlocal best
        xs = np.asarray(xs, dtype=float); ys = np.asarray(ys, dtype=float)
        ok = np.isfinite(xs) & np.isfinite(ys)
        xs, ys = xs[ok], ys[ok]
        if xs.size == 0:
            return
        if as_points or xs.size == 1:
            m = (xs >= x0) & (xs <= x1)
            if m.any():
                best = max(best, ys[m].max())
            return
        for k in range(xs.size - 1):
            if max(xs[k], xs[k + 1]) >= x0 and min(xs[k], xs[k + 1]) <= x1:
                best = max(best, ys[k], ys[k + 1])

    for line in ax.get_lines():
        xs, ys = line.get_data()
        only_markers = line.get_linestyle() in ('None', '', ' ')
        _consider(xs, ys, only_markers)
    for coll in ax.collections:
        get_segments = getattr(coll, 'get_segments', None)
        if get_segments is None:
            continue
        for seg in get_segments():
            seg = np.asarray(seg, dtype=float)
            if seg.ndim == 2 and seg.shape[0] >= 1:
                _consider(seg[:, 0], seg[:, 1], False)
    return best


def _draw_legend_table(ax, fontsize=8, min_fontsize=5.5, table_bg='white', side='right',
                       anchor=None, max_top=None, min_bottom=None):
    """
    Legend inside the axes (upper right by default, `side`='left' for upper left) made of the data entry (marker with error bars)
    followed by a table of the overlaid models with three columns: generator,
    chi2/ndof and p-value. Rebuilt from ax._table_entries at every call, so each overlay
    adds one row.

    The axes are not resized: the table takes the free space at the top corner of `side`. The font
    is reduced from `fontsize` down to `min_fontsize` until the table does not cover any
    data point, error bar or curve; if even the smallest does not fit, it is drawn at
    `min_fontsize` anyway and a warning is printed. Everything is laid out in points, so
    the table scales with the figure when it is saved at another dpi.

    anchor=(x, y) (axes fraction) puts the lower-left corner of the table there instead of
    at the top corner, and max_top (axes fraction) caps how high its top edge may reach;
    both are used when a zoom inset takes the upper part of the axes.
    min_bottom (axes fraction) keeps the table's bottom edge above that height (table at the
    top corner, with a zoom inset below it).
    """
    import contextlib
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    try:
        from src.plot_gundam_stacked import _STYLE_RC
    except ImportError:
        try:
            from plot_gundam_stacked import _STYLE_RC
        except ImportError:
            _STYLE_RC = {}

    fig = ax.figure
    old = getattr(ax, '_table_ax', None)
    if old is not None:
        try:
            old.remove()
        except Exception:
            pass
    leg = ax.get_legend()
    if leg is not None:
        leg.remove()

    entries = getattr(ax, '_table_entries', [])
    data_label = None
    for cont in ax.containers:
        if isinstance(cont, ErrorbarContainer):
            lab = cont.get_label()
            if lab and not lab.startswith('_'):
                data_label = lab
                break

    ctx = plt.rc_context(_STYLE_RC) if getattr(fig, '_hist_style', False) else contextlib.nullcontext()
    with ctx:
        renderer = fig.canvas.get_renderer()
        pt = 72.0 / fig.dpi                     # pixels -> points
        axbb = ax.get_window_extent(renderer)
        ax_w, ax_h = axbb.width * pt, axbb.height * pt
        xlo, xhi = ax.get_xlim()
        ylo, yhi = ax.get_ylim()
        margin = 11.0                           # table to axes edge, points
        mx, my = margin / ax_w, margin / ax_h

        hdr_chi2 = r'$\chi^2/n_{\rm dof}$'
        hdr_p = 'p-value'
        rows = []
        # Largest p-value first; models without a chi2 go last (stable for ties).
        entries = sorted(entries, key=lambda e: -e['p_value'] if e.get('p_value') is not None else float('inf'))
        for e in entries:
            if e['chi2'] is None:
                rows.append((e, e['label'], '–', '–'))
            else:
                rows.append((e, e['label'], f"{e['chi2']:.1f}/{e['ndof']}", f"{e['p_value']:.3f}"))

        def text_w(txt, fs, weight='normal'):
            t = ax.text(0, 0, txt, fontsize=fs, fontweight=weight, transform=ax.transAxes)
            w = t.get_window_extent(renderer).width * pt
            t.remove()
            return w

        def layout(fs):
            sc = fs / 7.0                       # paddings scale with the font
            L = dict(fs=fs, sc=sc, pad=7.0 * sc, gap=9.0 * sc, line_len=16.0 * sc,
                     row_h=fs * 1.55, sep_after_data=4.0 * sc)
            L['w_name'] = max([text_w('Generator', fs, 'bold')] + [text_w(r[1], fs) for r in rows])
            L['w_chi'] = max([text_w(hdr_chi2, fs, 'bold')] + [text_w(r[2], fs) for r in rows])
            L['w_p'] = max([text_w(hdr_p, fs, 'bold')] + [text_w(r[3], fs) for r in rows])
            half = L['gap'] / 2
            w_table = half + L['line_len'] + 5.0 * sc + L['w_name'] + L['gap'] + L['w_chi'] + L['gap'] + L['w_p'] + half
            w_data = (half + L['line_len'] + 5.0 * sc + text_w(data_label, fs) + half) if data_label else 0.0
            L['W'] = 2 * L['pad'] + max(w_table, w_data)
            n_top = 1 if data_label else 0
            L['H'] = (2 * L['pad'] + n_top * L['row_h'] * 1.15 + (len(rows) + 1) * L['row_h']
                      + (L['sep_after_data'] if n_top else 0.0) + 3.0 * sc)
            if anchor is not None:
                L['left_frac'], L['bottom_frac'] = anchor
            else:
                L['left_frac'] = mx if side == 'left' else 1 - mx - L['W'] / ax_w
                L['bottom_frac'] = 1 - my - L['H'] / ax_h
            return L

        # Largest font (down to min_fontsize) at which the table covers nothing.
        sizes = [fontsize]
        while sizes[-1] - 0.25 >= min_fontsize:
            sizes.append(sizes[-1] - 0.25)
        chosen = None
        for fs in sizes:
            L = layout(fs)
            x_a = xlo + max(L['left_frac'], 0.0) * (xhi - xlo)
            x_b = xlo + min(L['left_frac'] + L['W'] / ax_w, 1.0) * (xhi - xlo)
            top = _content_top_in_x_range(ax, x_a, x_b)
            top_frac = (top - ylo) / (yhi - ylo) if np.isfinite(top) else -np.inf
            if anchor is not None:
                fits = (L['bottom_frac'] >= top_frac + 0.015 and
                        (max_top is None or L['bottom_frac'] + L['H'] / ax_h <= max_top))
            else:
                fits = L['bottom_frac'] >= top_frac + 0.015
                if min_bottom is not None:
                    fits = fits and L['bottom_frac'] >= min_bottom
            if fits:
                chosen = L
                break
        if chosen is None:
            chosen = layout(min_fontsize)
            print(f"WARNING: the legend table does not fit in the free space of the plot at "
                  f"{min_fontsize} pt and covers part of the data; reduce the number of "
                  f"generators per plot or change the y-range of the plot.")
        L = chosen
        fs, sc, pad, gap, line_len, row_h = L['fs'], L['sc'], L['pad'], L['gap'], L['line_len'], L['row_h']
        W, H = L['W'], L['H']
        ax_pos = [L['left_frac'], L['bottom_frac'], W / ax_w, H / ax_h]

        tax = ax.inset_axes(ax_pos, zorder=20)
        tax.set_xticks([]); tax.set_yticks([]); tax.minorticks_off()
        # The frame is a rounded box drawn by hand (an axes frame can only have square
        # corners), so the axes' own frame and background are switched off.
        from matplotlib.patches import FancyBboxPatch
        for sp in tax.spines.values():
            sp.set_visible(False)
        tax.patch.set_visible(False)
        tax.set_navigate(False)
        tax.set_xlim(0, W); tax.set_ylim(0, H)
        tax.add_patch(FancyBboxPatch((0, 0), W, H,
                                     boxstyle='round,pad=0,rounding_size=%.1f' % (1.2 * sc),
                                     facecolor='none', edgecolor='none', linewidth=0,
                                     clip_on=False, zorder=0))

        def add_line(xs, ys, **kw):
            tax.add_line(Line2D(xs, ys, solid_capstyle='butt', **kw))

        y = H - pad
        half = gap / 2
        x_line0 = pad + half
        x_name = x_line0 + line_len + 5.0 * sc
        grid = dict(color='0.72', lw=0.7)
        if data_label:
            yc = y - row_h * 0.575
            xc = x_line0 + line_len / 2
            hb, cp = 4.5 * sc, 2.5 * sc
            add_line([x_line0, x_line0 + line_len], [yc, yc], color='k', lw=1.5)
            add_line([xc, xc], [yc - hb, yc + hb], color='k', lw=1.5)
            for yy in (yc - hb, yc + hb):
                add_line([xc - cp, xc + cp], [yy, yy], color='k', lw=1.5)
            for xx in (x_line0, x_line0 + line_len):
                add_line([xx, xx], [yc - cp, yc + cp], color='k', lw=1.5)
            tax.add_line(Line2D([xc], [yc], marker='o', ms=5.5 * sc, color='k', ls='none'))
            tax.text(x_name, yc, data_label, fontsize=fs, va='center', ha='left')
            y -= row_h * 1.15 + L['sep_after_data']

        # Table with all its borders: outer frame, a line between every row and between
        # the three columns.
        x_tab0, x_tab1 = pad, W - pad
        v1 = x_name + L['w_name'] + half
        v2 = v1 + half + L['w_chi'] + half
        x_chi = (v1 + v2) / 2
        x_p = (v2 + x_tab1) / 2
        n_tab = len(rows) + 1
        y_top = y
        y_bot = y_top - n_tab * row_h
        from matplotlib.patches import Rectangle
        tax.add_patch(Rectangle((x_tab0, y_bot), x_tab1 - x_tab0, y_top - y_bot,
                                facecolor=table_bg, edgecolor='none', zorder=1))
        for k in range(n_tab + 1):
            yy = y_top - k * row_h
            add_line([x_tab0, x_tab1], [yy, yy], **grid)
        for xx in (x_tab0, v1, v2, x_tab1):
            add_line([xx, xx], [y_bot, y_top], **grid)

        yc = y - row_h * 0.5
        tax.text(x_name, yc, 'Generator', fontsize=fs, fontweight='bold', va='center', ha='left')
        tax.text(x_chi, yc, hdr_chi2, fontsize=fs, fontweight='bold', va='center', ha='center')
        tax.text(x_p, yc, hdr_p, fontsize=fs, fontweight='bold', va='center', ha='center')
        y -= row_h
        for e, name, chi_txt, p_txt in rows:
            yc = y - row_h * 0.5
            add_line([x_line0, x_line0 + line_len], [yc, yc], color=e['color'], lw=1.5,
                     ls=e.get('linestyle') or '-')
            tax.text(x_name, yc, name, fontsize=fs, va='center', ha='left')
            tax.text(x_chi, yc, chi_txt, fontsize=fs, va='center', ha='center')
            tax.text(x_p, yc, p_txt, fontsize=fs, va='center', ha='center')
            y -= row_h
    ax._table_ax = tax
    ax._table_fontsize = fs
    ax._table_top_frac = ax_pos[1] + ax_pos[3]


def _adaptive_legend(ax, max_models_inside=2, widen_factor=1.55,
                     tighten_y=True, inside_anchor=None):
    """
    Place the legend inside the axes while there are few models, and move it
    outside (to the right of the plot) once more than `max_models_inside`
    models are overlaid.

    Going outside widens the figure and shrinks the axes by the same factor,
    so the panels keep their original size in inches and the legend gets its
    own strip of canvas rather than covering the curves.
    """
    handles, labels = ax.get_legend_handles_labels()
    if not handles:
        return

    n = len(handles)
    # One of the entries is the extracted data; the rest are models.
    n_models = max(n - 1, 0)

    # Fontsize tiers — explicit, no interpolation
    if n <= 2:
        fontsize = 10
    elif n <= 4:
        fontsize = 9
    elif n <= 6:
        fontsize = 8
    else:
        fontsize = 7

    common = dict(
        fontsize=fontsize,
        framealpha=0.9,
        handlelength=2.0,
        handletextpad=0.5,
        labelspacing=0.3,
        handler_map={ErrorbarContainer: _MarkerOnlyErrorbarHandler(xerr_size=1.0, yerr_size=1.0)},
    )

    if inside_anchor is not None:
        # Forced inside: lower-left corner of the legend at inside_anchor
        # (axes fraction), e.g. under the zoom inset.
        common['fontsize'] = min(fontsize, 7)
        ax.legend(handles[::-1], labels[::-1], loc='lower left',
                  bbox_to_anchor=inside_anchor, borderaxespad=0.0, **common)
        return

    if n_models <= max_models_inside:
        ax.legend(handles[::-1], labels[::-1], loc='upper left',
                  borderaxespad=0.8, **common)
        return

    # Outside, to the right. Widen the canvas once.
    fig = ax.figure
    if not getattr(fig, '_nuisance_legend_outside', False):
        w, h = fig.get_size_inches()
        fig.set_size_inches(w * widen_factor, h, forward=True)
        # Figure-fraction positions must shrink by the same factor so the
        # panels keep their absolute width.
        for a in _all_panels(fig, ax):
            p = a.get_position()
            a.set_position([p.x0 / widen_factor, p.y0,
                            p.width / widen_factor, p.height])
        fig._nuisance_legend_outside = True

    ax.legend(handles[::-1], labels[::-1],
              loc='upper left', bbox_to_anchor=(1.02, 1.0),
              borderaxespad=0.0, **common)

    # The legend no longer sits over the curves, so reclaim the headroom.
    if tighten_y:
        _tighten_ylim(ax)


def _get_or_make_ratio_ax(fig, ax, height_frac=0.28, gap=0.08):
    """
    Add a ratio panel beneath an existing single-panel axes.

    The figure is grown taller to make room, so the main panel keeps its
    original height in inches instead of being squeezed. `height_frac` and
    `gap` are expressed as fractions of the main panel's height.

    The panel is created once and cached on the figure, so repeated overlay
    calls all draw into the same axes. The x-label is moved down to the ratio
    panel and the top panel's tick labels are hidden.
    """
    existing = getattr(fig, '_nuisance_ratio_ax', None)
    if existing is not None:
        return existing

    pos = ax.get_position()
    w, h = fig.get_size_inches()

    # Work in inches so the main panel is preserved exactly.
    main_h_in = pos.height * h
    ratio_h_in = main_h_in * height_frac
    gap_in = main_h_in * gap
    new_h = h + ratio_h_in + gap_in

    fig.set_size_inches(w, new_h, forward=True)

    # Everything below the main panel keeps its absolute offset from the
    # bottom; fractions rescale by h / new_h.
    shrink = h / new_h
    bottom = pos.y0 * shrink
    ratio_h = ratio_h_in / new_h
    gap_f = gap_in / new_h
    main_h = main_h_in / new_h

    ax.set_position([pos.x0, bottom + ratio_h + gap_f, pos.width, main_h])
    rax = fig.add_axes([pos.x0, bottom, pos.width, ratio_h])

    rax.set_xlim(ax.get_xlim())
    rax.set_xscale(ax.get_xscale())
    rax.set_xlabel(ax.get_xlabel(), fontsize=12, weight='bold')
    ax.set_xlabel('')
    ax.tick_params(labelbottom=False)

    rax.tick_params(axis='both', which='major', labelsize=10,
                    direction='in', top=True, right=True)
    rax.minorticks_on()
    rax.tick_params(axis='both', which='minor', direction='in',
                    top=True, right=True)

    fig._nuisance_ratio_ax = rax
    return rax


def _zoom_init(ax, zoom_range, inset_bounds):
    """
    One-time setup (cached on `ax`) for the zoom inset: a small axes inside
    `ax` that shows only `zoom_range` on x. The main axes keeps its normal
    range and binning.

    Called at the start of the first overlay on `ax`, i.e. while the axes still
    holds only what plot_scatter drew, so the data points and error bars are
    copied into the inset here, and the tallest data point (with its error bar)
    inside the zoom window is recorded to set the inset's y-range. Each later
    overlay draws its curve into the inset too and raises that maximum.
    """
    state = getattr(ax, '_zoom_state', None)
    if state is not None:
        return state

    from matplotlib.collections import LineCollection
    from matplotlib.ticker import FormatStrFormatter

    zlo, zhi = zoom_range
    state = {'ymax': 0.0, 'inset': None}

    def _bump(v):
        if np.isfinite(v):
            state['ymax'] = max(state['ymax'], float(v))

    for line in ax.get_lines():
        xd = np.asarray(line.get_xdata(), dtype=float)
        yd = np.asarray(line.get_ydata(), dtype=float)
        if xd.size and xd.size == yd.size:
            m = (xd >= zlo) & (xd <= zhi)
            if m.any():
                _bump(np.nanmax(yd[m]))
    for coll in ax.collections:
        get_segments = getattr(coll, 'get_segments', None)
        if get_segments is None:
            continue
        for seg in get_segments():
            seg = np.asarray(seg, dtype=float)
            if seg.size and ((seg[:, 0] >= zlo) & (seg[:, 0] <= zhi)).any():
                _bump(np.nanmax(seg[:, 1]))

    inset = ax.inset_axes(list(inset_bounds))
    inset.set_facecolor('white')
    # copy the data points / error bars that plot_scatter drew
    for line in ax.get_lines():
        inset.plot(line.get_xdata(), line.get_ydata(),
                   color=line.get_color(), linestyle=line.get_linestyle(),
                   linewidth=line.get_linewidth(),
                   marker=line.get_marker(),
                   markersize=max(line.get_markersize() * 0.6, 2),
                   markeredgewidth=line.get_markeredgewidth(),
                   zorder=line.get_zorder())
    for coll in ax.collections:
        if isinstance(coll, LineCollection):
            inset.add_collection(LineCollection(
                coll.get_segments(), colors=coll.get_colors(),
                linewidths=coll.get_linewidths(), zorder=coll.get_zorder()))
    inset.set_xlim(zlo, zhi)
    inset.tick_params(axis='both', which='major', labelsize=7,
                      direction='in', top=True, right=True)
    inset.minorticks_on()
    inset.tick_params(axis='both', which='minor', direction='in',
                      top=True, right=True)
    # major x ticks start and end exactly on the window limits
    inset.set_xticks(np.linspace(zlo, zhi, 5))
    inset.xaxis.set_major_formatter(FormatStrFormatter('%.4g'))
    state['inset'] = inset

    ax._zoom_state = state
    return state


def _zoom_apply(state, headroom=1.1, n_intervals=4):
    """
    Set the inset's y-range from the tallest data/curve value in its window.
    The top is rounded up to a multiple of a 'nice' tick step so that the
    major y ticks run from 0 exactly to the top limit.
    """
    inset = state['inset']
    if inset is None or state['ymax'] <= 0:
        return
    raw_step = state['ymax'] * headroom / n_intervals
    mag = 10 ** np.floor(np.log10(raw_step))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw_step)
    top = step * np.ceil(state['ymax'] * headroom / step)
    inset.set_ylim(0, top)
    inset.set_yticks(np.arange(0, top + 0.5 * step, step))


def overlay_genie_nuisance_xsec(fig, ax,
                                nuisance_file_dir=None,
                                bin_edges=None,
                                nuisance_file_dir_numubar=None,
                                generator_name='GENIE',
                                n_nucleons=40,
                                do_per_nucleon=False,
                                nuisance_var='ICARUS_1muNp0pi_deltaPT',
                                signal_expr='ICARUS_1muNp0pi_IsSignal == True',
                                flux_binwidth_divided=True,
                                color='steelblue',
                                label='GENIE AR23',
                                alpha=0.4,
                                scaling_power_of_10=1.0,
                                extracted_xsec=None,
                                extracted_xsec_errors=None,
                                reweight_mode=None,
                                finer_binning=False,
                                n_fine_bins=80,
                                add_ratio=False,
                                ratio_ax=None,
                                nominal_label='Reference Model',
                                nominal_xsec=None,
                                ratio_ylabel='Ratio to\nReference Model',
                                ratio_ylim=(0.5, 1.5),
                                draw_extracted_ratio=True,
                                expected_xsec_file=None,
                                expected_xsec_study=None,
                                zoom_range=None,
                                inset_bounds=(0.13, 0.38, 0.52, 0.58),
                                legend_inside_anchor=None,
                                legend_on_top=False,
                                linewidth=None,
                                linestyle=None,
                                zorder=1,
                                draw_style='curve',
                                legend_style=None,
                                table_side='right',
                                table_fontsize=8):
    """
    Overlay a GENIE NUISANCE flat-tree cross-section -- OR an already-computed
    "expected fake-data" cross-section read from a text file -- on an
    existing plot.

    Parameters
    ----------
    fig, ax : existing matplotlib figure and axes
    nuisance_file_dir : str
        Directory containing numu output_GENIE_*.nuisflat.root files.
        Required unless `expected_xsec_file`/`expected_xsec_study` are used
        instead (see below).
    bin_edges : array-like
        Coarse analysis bin edges. χ² against extracted_xsec is ALWAYS
        computed on these bins. Always required.
    nuisance_file_dir_numubar : str, optional
        Directory containing numubar output_GENIE_*.nuisflat.root files.
    generator_name : str
        Generator prefix used in filenames. Default 'GENIE'.
    n_nucleons : int
        Number of nucleons in target (40 for Ar).
    do_per_nucleon : bool
        If True, divide xsec by n_nucleons.
    nuisance_var : str
        Branch name in FlatTree_VARS to histogram.
    signal_expr : str
        Pandas query string for signal selection.
    flux_binwidth_divided : bool
        Whether the stored flux histogram is already divided by bin width.
    color, label, alpha : plot styling.
    scaling_power_of_10 : float
        Same scaling factor used in plot_scatter so units match.
    extracted_xsec, extracted_xsec_errors : np.ndarray, optional
        Extracted cross-section values and 1-sigma errors per coarse bin.
        If both provided, χ²/ndof is computed and added to the label.
    reweight_mode : {'QE_0p8', 'RES_0p8', 'MEC_0p8', 'Q2_suppression', 'QE_dpTShape', 'RES_dpTShape', None}
        Optional truth-level reweight. 'QE_0p8'/'RES_0p8'/'MEC_0p8' scale by
        GENIE Mode. 'Q2_suppression' applies the same Q2-dependent
        suppression as the GUNDAM FakeData_Q2 dataset config (see
        _read_nuisflat_dir), using the 'Q2_true' branch; it does not apply
        that config's category-4-7 cut (no equivalent branch in the
        nuisflat tree) -- signal_expr is relied on instead. 'QE_dpTShape'
        applies the NEUT/GENIE QE true-delta_pT shape-ratio reweight used by
        the FakeData_QE_dpTShape study (see _read_nuisflat_dir); it needs
        `nuisance_var` to be the true delta_pT branch.
    finer_binning : bool
        If True, GENIE is drawn as a smooth continuous curve on a fine grid
        of `n_fine_bins` uniform bins spanning [bin_edges[0], bin_edges[-1]].
        If False (default), original step rendering on `bin_edges`.
    n_fine_bins : int
        Number of uniform fine bins used when finer_binning=True. Default 80.
    add_ratio : bool
        If True, shrink `ax` and create a ratio panel beneath it automatically
        (created once, reused by later overlay calls on the same figure).
    ratio_ax : matplotlib axes, optional
        Explicit ratio panel axes, if you built the two-panel figure yourself.
        Takes precedence over `add_ratio`.
    nominal_label : str
        Label identifying the nominal model. When a call is made with
        `label == nominal_label`, its coarse (and fine) xsec is cached on `ax`
        and used as the denominator for this and all later overlays. The
        nominal must therefore be overlaid FIRST.
    nominal_xsec : array-like, optional
        Explicit denominator on the coarse bins, bypassing the cache above.
    ratio_ylabel : str
        Y-axis label for the ratio panel.
    ratio_ylim : tuple
        Y-limits for the ratio panel.
    zoom_range : (float, float), optional
        If given, add a zoom inset in the upper left of `ax` showing only this
        x-range (data points plus every overlaid curve, y autoscaled to what
        is inside the window). The main panel and the ratio panel keep their
        normal range and binning. Pass the same value on every overlay call
        on the same `ax`. Typical use: a variable whose cross section is
        concentrated at one end (e.g. cos(theta_mu), zoom_range=(0.8, 1.0)).
        The legend is placed outside the axes so it does not cover the inset.
    draw_style : {'curve', 'histogram'}
        'curve' (default): the model is drawn as before (smooth curve on the fine grid if
        finer_binning=True, otherwise the old boxes). 'histogram': the model is drawn as a
        step histogram on the coarse analysis bins `bin_edges` (one value per bin, bins joined
        by vertical steps, no lines down to zero), in the main panel, the ratio panel and the
        zoom inset. It forces finer_binning=False, so n_fine_bins is ignored.
    legend_style : {None, 'table', 'legend'}
        'table': legend inside the axes (upper right or left, see table_side) with the data entry on top and a
        table of the overlaid models (generator, chi2/ndof, p-value), one row per overlay
        call. 'legend': the previous adaptive legend (outside the axes with many models).
        None (default): 'table' for figures made by plot_scatter in the histogram design,
        'legend' otherwise. With a zoom inset the previous legend is always used.
    table_side : {'right', 'left'}
        Side of the axes where the legend table goes. Default 'right'.
    table_fontsize : float
        Largest font size (pt) of the table (it shrinks down to 5.5 pt if needed to fit).
    linewidth, linestyle, zorder :
        Style of the model curve (main panel, zoom inset and ratio panel). Defaults 1.5, 1.
        linestyle=None means '--' for draw_style='curve' and solid ('-') for 'histogram'.
        Giving overlapping models different widths/dash patterns (thickest and
        lowest zorder first) keeps each one visible where they coincide.
    inset_bounds : (x0, y0, width, height)
        Inset position in axes-fraction coordinates.
    legend_on_top : bool
        With a zoom inset: table at the top-left corner and the inset below it, at
        inset_bounds as given; the table font shrinks until it ends above the inset.
    legend_inside_anchor : (x, y), optional
        With a zoom inset, draw the legend inside the main axes with its
        lower-left corner at this axes-fraction point (7 pt max), instead of
        outside to the right. Put it in the free space under the inset.
    draw_extracted_ratio : bool
        If True, draw extracted_xsec / nominal as points with errors in the
        ratio panel. Drawn only once per ratio_ax.
    expected_xsec_file : str, optional
        Path to a plain-text "expected fake-data cross section" table (see
        `_read_expected_xsec_txt`), e.g. Notebooks/dpT/expected_fakedata_xsec.txt.
        When given together with `expected_xsec_study`, the "modified with
        fake-data criteria" curve is read directly from this file's column
        instead of being recomputed from the NUISANCE flat-tree Mode/Q2_true
        branches -- this is what LQCD and MINERvA (which have no native
        `reweight_mode` support, and use a different truth-level
        interaction-mode convention than the GUNDAM signal tree in the first
        place) should use. Mutually exclusive with `reweight_mode` and with
        `finer_binning`. `nuisance_file_dir` is not required in this mode.
        `bin_edges` must match the edges stored in the file exactly (checked;
        raises ValueError on mismatch rather than silently rebinning).
        `scaling_power_of_10` must be left at its default (1.0): the file's
        values are already expressed in the shared display convention.
    expected_xsec_study : str, optional
        Column name to read from `expected_xsec_file` (e.g. 'LQCD',
        'MINERvA', 'QE', 'QE_dpTShape', 'GENIE_nominal', ...). Required
        together with `expected_xsec_file`.

    Returns
    -------
    fig, ax : modified figure and axes
    xsec : np.ndarray
        GENIE cross-section values on the COARSE bin_edges (used for χ²).
    chi2_info : dict or None
        {'chi2', 'ndof', 'p_value'} if extracted_xsec was provided, else None.
    """
    import os
    import numpy as np
    from scipy.stats import chi2 as chi2_dist

    if draw_style not in ('curve', 'histogram'):
        raise ValueError(f"draw_style must be 'curve' or 'histogram', got {draw_style!r}")
    as_histogram = (draw_style == 'histogram')
    if linewidth is None:
        linewidth = 0.9 if as_histogram else 1.5   # thin steps so overlapping models stay distinguishable
    if as_histogram:
        finer_binning = False      # one value per analysis bin
    if linestyle is None:
        linestyle = '-' if as_histogram else '--'

    if bin_edges is None:
        raise ValueError("bin_edges is required.")

    using_expected_file = (expected_xsec_file is not None
                           or expected_xsec_study is not None)
    if using_expected_file:
        if expected_xsec_file is None or expected_xsec_study is None:
            raise ValueError(
                "expected_xsec_file and expected_xsec_study must both be "
                "given together (got only one of the two)."
            )
        if reweight_mode is not None:
            raise ValueError(
                "reweight_mode and expected_xsec_file are mutually "
                "exclusive: reweight_mode recomputes the modified curve "
                "from the NUISANCE flat-tree Mode/Q2_true branches; "
                "expected_xsec_file reads an already-computed curve "
                "instead. Pick one."
            )
        if finer_binning:
            raise ValueError(
                "finer_binning is not supported together with "
                "expected_xsec_file -- the file only has values on the "
                "coarse analysis bins."
            )
        if scaling_power_of_10 != 1.0:
            raise ValueError(
                "scaling_power_of_10 must be left at its default (1.0) "
                "when using expected_xsec_file: the file's values are "
                "already expressed in the shared '1e-37 cm^2/(GeV/c)/Ar' "
                "display convention, so scaling them again here would "
                "double-count the factor."
            )
    elif nuisance_file_dir is None:
        raise ValueError(
            "nuisance_file_dir is required unless expected_xsec_file and "
            "expected_xsec_study are both given."
        )

    branches = [
        'InputWeight', 'fScaleFactor', 'ELep', 'MLep',
        'ICARUS_1muNp0pi_IsSignal', nuisance_var,
    ]
    # Also read any ICARUS_* branch used in signal_expr, e.g. the
    # ICARUS_1muNp0pi_IsSignal_Howard step branch.
    import re
    for _name in re.findall(r'ICARUS_[A-Za-z0-9_]+', signal_expr):
        if _name not in branches:
            branches.append(_name)

    bin_edges   = np.array(bin_edges)
    bin_widths  = np.diff(bin_edges)
    bin_centers = 0.5 * (bin_edges[:-1] + bin_edges[1:])

    # Build fine grid only when explicitly turned on
    if finer_binning:
        fine_bin_edges = np.linspace(bin_edges[0], bin_edges[-1],
                                     int(n_fine_bins) + 1)
        fine_centers = 0.5 * (fine_bin_edges[:-1] + fine_bin_edges[1:])
    else:
        fine_bin_edges = None

    if using_expected_file:
        # ── read the "modified with fake-data criteria" curve straight from
        # the pre-computed text table instead of the NUISANCE flat trees ────
        file_bin_edges, file_columns = _read_expected_xsec_txt(expected_xsec_file)
        if expected_xsec_study not in file_columns:
            raise ValueError(
                f"'{expected_xsec_study}' is not a column in "
                f"{expected_xsec_file}. Available columns: "
                f"{sorted(file_columns)}"
            )
        if (file_bin_edges.shape != bin_edges.shape
                or not np.allclose(file_bin_edges, bin_edges)):
            raise ValueError(
                f"bin_edges passed to overlay_genie_nuisance_xsec do not "
                f"match the bin edges stored in {expected_xsec_file}.\n"
                f"  requested: {list(bin_edges)}\n"
                f"  in file:   {list(file_bin_edges)}\n"
                f"Use the exact edges from that file, or regenerate the "
                f"file on the edges you need."
            )
        xsec = file_columns[expected_xsec_study].copy()
        xsec_fine = None
    else:
        # ── load selected dfs once per directory ────────────────────────────
        df_numu, flux_numu, n_files_numu = _read_nuisflat_dir(
            nuisance_file_dir, generator_name, branches, signal_expr,
            nuisance_var, flux_binwidth_divided, reweight_mode=reweight_mode
        )

        if nuisance_file_dir_numubar is not None:
            df_numubar, flux_numubar, n_files_numubar = _read_nuisflat_dir(
                nuisance_file_dir_numubar, generator_name, branches, signal_expr,
                nuisance_var, flux_binwidth_divided, reweight_mode=reweight_mode
            )

        # ── helper: flux-combined, fully scaled xsec on any grid ────────────
        def _build_xsec(edges):
            xsec_numu_only = _xsec_from_df(df_numu, nuisance_var, edges,
                                           n_files_numu, n_nucleons)
            if nuisance_file_dir_numubar is not None:
                xsec_nbar = _xsec_from_df(df_numubar, nuisance_var, edges,
                                          n_files_numubar, n_nucleons)
                flux_sum = flux_numu + flux_numubar
                xsec_out = (xsec_numu_only * flux_numu
                            + xsec_nbar * flux_numubar) / flux_sum
            else:
                xsec_out = xsec_numu_only
            if do_per_nucleon:
                xsec_out = xsec_out / n_nucleons
            xsec_out = xsec_out * scaling_power_of_10
            return xsec_out

        # Coarse xsec — printout AND χ² against extracted data
        xsec = _build_xsec(bin_edges)

        # Fine xsec — only used for plotting when finer_binning=True
        xsec_fine = _build_xsec(fine_bin_edges) if finer_binning else None

    # ── printout (always on the coarse, analysis bins) ──────────────────────
    print("\n" + "="*70)
    if using_expected_file:
        print(f"Expected fake-data Cross-Section ({expected_xsec_study}, "
              f"from {os.path.basename(expected_xsec_file)})")
    else:
        print(f"GENIE NUISANCE Cross-Section ({nuisance_var})"
              + (f" [{reweight_mode}]" if reweight_mode else ""))
    print("="*70)
    print(f"{'Bin range':<25} {'xsec':>20}")
    print("-"*70)
    for i, (lo, hi) in enumerate(zip(bin_edges[:-1], bin_edges[1:])):
        print(f"  {lo:.4f} – {hi:.4f}   {xsec[i]:>20.6e}")
    print("="*70)

    # ── χ² / Ndof on coarse bins ────────────────────────────────────────────
    chi2_info = None
    label_with_chi2 = label

    if extracted_xsec is not None and extracted_xsec_errors is not None:
        extracted_xsec        = np.asarray(extracted_xsec)
        extracted_xsec_errors = np.asarray(extracted_xsec_errors)

        valid = (
            np.isfinite(extracted_xsec) &
            np.isfinite(xsec) &
            np.isfinite(extracted_xsec_errors) &
            (extracted_xsec_errors > 0)
        )

        if np.sum(valid) > 0:
            residual = extracted_xsec[valid] - xsec[valid]
            chi2     = np.sum((residual / extracted_xsec_errors[valid]) ** 2)
            ndof     = int(np.sum(valid))
            p_value  = 1.0 - chi2_dist.cdf(chi2, ndof)

            chi2_info = {'chi2': chi2, 'ndof': ndof, 'p_value': p_value}
            label_with_chi2 = (
                f"{label} "
                f"($\\chi^2/n_{{\\rm dof}} = {chi2:.1f}/{ndof}$, "
                f"p-value = {p_value:.3f})"
            )
            print(f"\nχ² / Ndof = {chi2:.1f} / {ndof} = {chi2/ndof:.3f}")
            print(f"p-value = {p_value:.3f}")

    # ── plot ────────────────────────────────────────────────────────────────
    zoom_state = None
    if zoom_range is not None:
        zoom_state = _zoom_init(ax, zoom_range, inset_bounds)
        zlo, zhi = zoom_range
        # Track the tallest curve value inside the zoom window (for the y-range)
        if finer_binning and xsec_fine is not None:
            in_win = (fine_centers >= zlo) & (fine_centers <= zhi)
            vals = np.asarray(xsec_fine)[in_win]
        else:
            in_win = (bin_edges[1:] > zlo) & (bin_edges[:-1] < zhi)
            vals = np.asarray(xsec)[in_win]
        if vals.size and np.isfinite(vals).any():
            zoom_state['ymax'] = max(zoom_state['ymax'], float(np.nanmax(vals)))

    def _draw_curve(target, lab):
        if as_histogram:
            # Step histogram on the coarse bins: horizontal line over each bin, joined to
            # the next bin by a vertical step; nothing is drawn down to zero.
            target.step(np.asarray(bin_edges, dtype=float),
                        np.append(xsec, xsec[-1]), where='post',
                        color=color, linestyle=linestyle, linewidth=linewidth,
                        label=lab, zorder=zorder)
        elif finer_binning:
            # Smooth continuous curve through fine bin centers
            target.plot(fine_centers, xsec_fine,
                        color=color, linestyle=linestyle, linewidth=linewidth,
                        label=lab, zorder=zorder)
        else:
            # Original step-style rendering on the coarse bins
            left  = bin_centers - bin_widths / 2
            right = bin_centers + bin_widths / 2
            target.hlines(xsec, left, right, colors=color, linestyles=linestyle,
                          linewidth=linewidth, label=lab, zorder=zorder)
            target.vlines(left,  0, xsec, colors=color, linestyles='--', linewidth=1.0, zorder=1)
            target.vlines(right, 0, xsec, colors=color, linestyles='--', linewidth=1.0, zorder=1)

    _draw_curve(ax, label_with_chi2)
    if zoom_state is not None:
        _draw_curve(zoom_state['inset'], None)

    # ── bottom ratio panel: this model / nominal model ──────────────────────
    if ratio_ax is None and add_ratio:
        ratio_ax = _get_or_make_ratio_ax(fig, ax)

    if ratio_ax is not None:
        # Cache the nominal the first time it is overlaid, so that this and
        # every later call can divide by it.
        if label == nominal_label or (nominal_label == 'Reference Model' and label == 'GENIE AR23_20i'):
            ax._nuisance_nominal_xsec = xsec.copy()
            ax._nuisance_nominal_xsec_fine = (
                xsec_fine.copy() if finer_binning else None
            )

        nominal = (np.asarray(nominal_xsec, dtype=float)
                   if nominal_xsec is not None
                   else getattr(ax, '_nuisance_nominal_xsec', None))

        if nominal is None:
            print(f"Warning: nominal model '{nominal_label}' has not been "
                  f"overlaid yet — skipping ratio for '{label}'. Overlay the "
                  f"nominal first, or pass nominal_xsec explicitly.")
        else:
            def _safe_ratio(num, den):
                num = np.asarray(num, dtype=float)
                den = np.asarray(den, dtype=float)
                with np.errstate(divide='ignore', invalid='ignore'):
                    return np.where(den > 0, num / den, np.nan)

            nominal_fine = getattr(ax, '_nuisance_nominal_xsec_fine', None)

            if as_histogram:
                ratio_ax.step(np.asarray(bin_edges, dtype=float),
                              np.append(_safe_ratio(xsec, nominal),
                                        _safe_ratio(xsec, nominal)[-1]),
                              where='post', color=color, linestyle=linestyle,
                              linewidth=linewidth, zorder=zorder)
            elif finer_binning and nominal_fine is not None:
                ratio_ax.plot(fine_centers, _safe_ratio(xsec_fine, nominal_fine),
                              color=color, linestyle=linestyle, linewidth=linewidth,
                              zorder=zorder)
            else:
                # Coarse step rendering (also the fallback when the nominal was
                # cached without a fine grid).
                ratio = _safe_ratio(xsec, nominal)
                left  = bin_centers - bin_widths / 2
                right = bin_centers + bin_widths / 2
                ratio_ax.hlines(ratio, left, right, colors=color,
                                linestyles=linestyle, linewidth=linewidth,
                                zorder=zorder)

            # Extracted GUNDAM xsec / nominal — points with errors, once only.
            if (draw_extracted_ratio
                    and extracted_xsec is not None
                    and not getattr(ratio_ax, '_extracted_ratio_drawn', False)):
                r_data = _safe_ratio(extracted_xsec, nominal)
                r_err = (_safe_ratio(extracted_xsec_errors, nominal)
                         if extracted_xsec_errors is not None else None)
                ratio_ax.errorbar(bin_centers, r_data,
                                  xerr=bin_widths / 2, yerr=r_err,
                                  fmt='o', color='black', markersize=4,
                                  capsize=3, linewidth=1.2, elinewidth=1.2,
                                  zorder=5)
                ratio_ax._extracted_ratio_drawn = True

            if not getattr(ratio_ax, '_ratio_styled', False):
                ratio_ax.axhline(1.0, color='gray', linestyle='--', linewidth=1)
                ratio_ax.set_ylabel(ratio_ylabel, fontsize=10, weight='bold')
                ratio_ax.set_ylim(ratio_ylim)
                ratio_ax.set_xlim(bin_edges[0], bin_edges[-1])
                ratio_ax._ratio_styled = True

    # Adaptive legend: shrinks fontsize with entry count and moves outside
    # the axes when entries are many or labels are long.
    # With a zoom inset in the upper left, the legend must not sit inside the axes.
    if legend_style is None:
        legend_style = 'table' if getattr(fig, '_hist_style', False) else 'legend'
    if legend_style == 'table' and (zoom_state is None or legend_inside_anchor is not None or legend_on_top):
        if not hasattr(ax, '_table_entries'):
            ax._table_entries = []
        ax._table_entries.append(dict(
            label=label, color=color, linestyle=linestyle,
            chi2=None if chi2_info is None else chi2_info['chi2'],
            ndof=None if chi2_info is None else chi2_info['ndof'],
            p_value=None if chi2_info is None else chi2_info['p_value']))
        if zoom_state is None:
            _draw_legend_table(ax, fontsize=table_fontsize, side=table_side)
        elif legend_on_top:
            _draw_legend_table(ax, fontsize=table_fontsize, side='left',
                               min_bottom=inset_bounds[1] + inset_bounds[3] + 0.04)
        else:
            # Table under the zoom inset; the inset is then moved up so that it
            # starts just above the table (its top edge stays where it was).
            _draw_legend_table(ax, fontsize=table_fontsize, anchor=legend_inside_anchor,
                               max_top=inset_bounds[1] - 0.08)
            from matplotlib.transforms import Bbox
            ix0, iy0, iw, ih = inset_bounds
            new_y0 = max(iy0, ax._table_top_frac + 0.08)
            new_b = (ix0, new_y0, iw, max(iy0 + ih - new_y0, 0.15))

            def _inset_locator(inset_ax, renderer, _b=new_b, _ax=ax):
                # same placement rule as Axes.inset_axes: bounds in the parent's axes fraction
                return Bbox.from_bounds(*_b).transformed(
                    _ax.transAxes - _ax.figure.transSubfigure)
            zoom_state['inset'].set_axes_locator(_inset_locator)
    else:
        _adaptive_legend(ax, max_models_inside=0 if zoom_state is not None else 2,
                         inside_anchor=legend_inside_anchor if zoom_state is not None else None)

    if zoom_state is not None:
        _zoom_apply(zoom_state)

    return fig, ax, xsec, chi2_info