import os
import re

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib.collections import PatchCollection

# Generator configuration quoted on the plots (technote, MC sample section).
GENIE_VERSION = 'GENIE v3.04.00'
GENIE_TUNE = 'AR23_20i_00_000'

# Plot style of the selection plots (spineplot/styles/muon2024.mplstyle),
# written here as rcParams so this file does not depend on the spineplot
# repository. figure.constrained_layout.use is part of the style: the figure
# must be created inside the rc_context below.
_STYLE_RC = {
    # muon2024.mplstyle lists Helvetica, Helvetica Neue, Nimbus Sans, Liberation Sans, Arial
    # first, but the selection plots (spineplot) are rendered in DejaVu Sans, whose glyphs
    # are wider. DejaVu Sans is used here so that the text widths (legend, text block,
    # header) are the same as in those plots.
    'font.sans-serif': ['DejaVu Sans'],
    'figure.titlesize': 30,
    'figure.constrained_layout.use': True,
    'figure.facecolor': 'white',
    'axes.linewidth': 1.0,
    'axes.labelsize': 'xx-large',
    'axes.titlesize': 36,
    'axes.titlepad': 28,
    'patch.linewidth': 2.0,
    'xtick.top': True, 'xtick.bottom': True, 'xtick.direction': 'in',
    'xtick.minor.visible': True, 'xtick.major.size': 10, 'xtick.minor.size': 5,
    'xtick.labelsize': 'x-large',
    'ytick.left': True, 'ytick.right': True, 'ytick.direction': 'in',
    'ytick.minor.visible': True, 'ytick.major.size': 10, 'ytick.minor.size': 5,
    'ytick.labelsize': 'x-large',
    'grid.color': '#b2b2b2', 'grid.linestyle': '--', 'grid.linewidth': 0.5,
    'legend.fontsize': 12,
    'legend.frameon': False,
    'lines.linewidth': 2,
    'savefig.facecolor': 'white',
}


def _chi2_sf(x, k):
    """Upper-tail chi2 probability Q(k/2, x/2) without scipy (series / continued fraction)."""
    import math
    a, z = k / 2.0, x / 2.0
    if z <= 0:
        return 1.0
    lg = math.lgamma(a)
    if z < a + 1:
        term = total = 1.0 / a
        n = a
        for _ in range(1000):
            n += 1
            term *= z / n
            total += term
            if abs(term) < abs(total) * 1e-14:
                break
        return 1.0 - total * math.exp(-z + a * math.log(z) - lg)
    tiny = 1e-300
    b = z + 1 - a
    c = 1 / tiny
    d = 1 / b
    h = d
    for i in range(1, 1000):
        an = -i * (i - a)
        b += 2
        d = an * d + b
        d = tiny if abs(d) < tiny else d
        c = b + an / c
        c = tiny if abs(c) < tiny else c
        d = 1 / d
        delta = d * c
        h *= delta
        if abs(delta - 1) < 1e-14:
            break
    return math.exp(-z + a * math.log(z) - lg) * h


def _pvalue(chi2_val, ndf):
    """p = P(chi2_ndf >= chi2_val), the upper tail of the chi2 distribution."""
    try:
        from scipy.stats import chi2 as chi2_dist
        return float(chi2_dist.sf(chi2_val, ndf))
    except ImportError:
        return _chi2_sf(chi2_val, ndf)


def _format_pvalue(p):
    if p < 0.001:
        return r'p < 0.001'
    if p < 0.01:
        return rf'p = {p:.3f}'
    return rf'p = {p:.2f}'


def _draw_error_boxes(ax, x, y, xerr, yerr, **kwargs):
    """Error boxes centred on (x, y), half-width xerr and half-height yerr."""
    boxes = [Rectangle((x[i] - xerr[i], y[i] - yerr[i]), 2 * np.abs(xerr[i]), 2 * yerr[i])
             for i in range(len(x))]
    ax.add_collection(PatchCollection(boxes, **kwargs))


def _badge_color(word):
    """Box colour of the header word: MOCK DATA black, DATA forestgreen, MC / MC ASIMOV blue."""
    w = word.lower()
    if 'mock' in w:
        return 'black'
    if 'data' in w:
        return 'forestgreen'
    return 'blue'


def _header_word(title_line1):
    """Header box word from a title: 'MOCK DATA', 'MC ASIMOV', 'DATA' or 'MC'."""
    t = title_line1.lower()
    if 'mock' in t:
        return 'MOCK DATA'
    if 'asimov' in t:
        return 'MC ASIMOV'
    if 'data' in t:
        return 'DATA'
    return 'MC'


def _mark_header(ax, label, fontsize=10, va='baseline', subtitle_fontsize=10):
    """
    Header at the top left of the axes, same layout as the selection plots:
    '$\\bf{ICARUS}$ DATA <rest>' on the first line (ICARUS bold black, DATA in
    white bold on a rounded box, <rest> regular black) and a second line
    (the sample) in regular black. 'DATA' gets a forestgreen box, 'MOCK DATA' a black one,
    'MC' and 'MC ASIMOV' a blue one. A label that does not follow this pattern is drawn as
    plain text.
    """
    yrange = ax.get_ylim()
    usey = yrange[1] + 0.025 * (yrange[1] - yrange[0])
    xrange = ax.get_xlim()
    usex = xrange[0] + 0.025 * (xrange[1] - xrange[0])
    first, _, subtitle = label.partition('\n')
    m = re.match(r'^(\$\\bf\{([^}]*)\}\$)\s+(MOCK DATA|MC ASIMOV|\S+)(?:\s+(.*))?$', first)
    color = _badge_color(m.group(3) if m is not None else label)
    if m is not None:
        try:
            renderer = ax.figure.canvas.get_renderer()
            gap = 0.3 * fontsize
            sub_fs = subtitle_fontsize
            line_pts = (0.72 * sub_fs + 0.22 * fontsize + 5) if subtitle else 0
            sub_artist = None
            if subtitle:
                sub_artist = ax.annotate(subtitle, xy=(usex, usey), xycoords='data',
                            fontsize=sub_fs, color='black',
                            horizontalalignment='left', verticalalignment=va,
                            annotation_clip=False)
            head = ax.annotate(m.group(2), xy=(usex, usey), xycoords='data',
                               xytext=(0, line_pts), textcoords='offset points',
                               fontsize=fontsize, fontweight='bold', color='black',
                               horizontalalignment='left', verticalalignment=va,
                               annotation_clip=False)
            descent_px = renderer.get_text_width_height_descent(
                'lp', head.get_fontproperties(), False)[2]
            descent_pts = descent_px * 72.0 / renderer.dpi

            def _next(prev, text, extra_x=0, descent=None, size=None, **kw):
                return ax.annotate(text, xy=(1, 0), xycoords=prev,
                                   xytext=(gap + extra_x, descent_pts if descent is None else descent),
                                   textcoords='offset points',
                                   fontsize=fontsize if size is None else size,
                                   horizontalalignment='left', verticalalignment='baseline',
                                   annotation_clip=False, **kw)

            word_size = 0.8 * fontsize
            pad = 0.2
            pad_pts = pad * word_size
            wfp = head.get_fontproperties().copy()
            wfp.set_size(word_size)
            _, w_h_px, w_d_px = renderer.get_text_width_height_descent('lp', wfp, False)
            box_center_pts = (w_h_px - 2 * w_d_px) / 2.0 * 72.0 / renderer.dpi
            shift = 0.365 * fontsize - box_center_pts
            word = _next(head, m.group(3), extra_x=pad_pts, size=word_size,
                         descent=descent_pts + shift,
                         color='white', fontweight='bold',
                         bbox=dict(boxstyle=f'round,pad={pad},rounding_size=0.5',
                                   fc=color, ec=color))
            if m.group(4):
                word_descent_px = renderer.get_text_width_height_descent(
                    'lp', word.get_fontproperties(), False)[2]
                _next(word, m.group(4), extra_x=pad_pts,
                      descent=word_descent_px * 72.0 / renderer.dpi - shift, color='black')
            return sub_artist
        except Exception:
            pass
    ax.text(x=usex, y=usey, s=label, fontsize=fontsize, color=color, verticalalignment=va)
    return None


def _hist_stat_error(hist):
    """Per-bin statistical error of a ROOT histogram, or None if it has no Sumw2."""
    try:
        if len(hist.member('fSumw2')) == 0:
            return None
    except Exception:
        return None
    return np.asarray(hist.errors())


def count_events_outside_range(file_path, tree_name, variable, x_range, cuts):
    """Number of events passing `cuts` whose `variable` lies outside [x_range[0], x_range[1]).

    The GUNDAM histograms in the output files only hold the plotted bins, so the events in the
    overflow (and underflow) bin of the sample binning are not in them. `cuts` is a list of
    expressions (uproot syntax), combined with AND.
    """
    import uproot
    tree = uproot.open(file_path)[tree_name]
    cut = ' & '.join(f'({c})' for c in cuts) if cuts else None
    x = tree.arrays([variable], cut=cut, library='np')[variable]
    return int(((x < x_range[0]) | (x >= x_range[1])).sum())


def _load_gundam_stacked(postfit_file_path, fitterengine_file_path, fit_type, sample_name,
                         variable_name, cov_bin_range, categories_config, is_data):
    """Read the category histograms, the data and the covariance from the GUNDAM output."""
    import uproot

    file = uproot.open(postfit_file_path)
    fitterengine_file = uproot.open(fitterengine_file_path)

    category_data, category_err = {}, {}
    bin_edges = None
    # Note: "(pre-fit)" below is a directory name inside the GUNDAM output
    # file, not a plot label -- it must stay hyphenated.
    if fit_type in ('prefit', 'pre-fit'):
        path_template = f"toyGen/plots/histograms/{sample_name} (pre-fit)/{variable_name}/category/{{cat}}/MC_TH1D"
    else:
        path_template = f"toyGen/plots/histograms/{sample_name}/{variable_name}/category/{{cat}}/MC_TH1D"

    for cat in categories_config.keys():
        path = path_template.format(cat=cat)
        try:
            hist = file[path]
            values, edges = hist.to_numpy()
            if bin_edges is None:
                bin_edges = edges
            category_data[cat] = values
            category_err[cat] = _hist_stat_error(hist)
        except KeyError:
            print(f"Warning: Category {cat} not found at {path}")

    if is_data is False:
        data_path = f"FitterEngine/preFit/plots/histograms/{sample_name}/{variable_name}/MC_TH1D"
    else:
        data_path = f"FitterEngine/preFit/plots/histograms/{sample_name}/{variable_name}/Data_TH1D"
    data_hist = fitterengine_file[data_path]

    cov_matrix = file["toyGen/matrices/covarianceMatrix_TH2D"].values()
    bin_start, bin_end = cov_bin_range
    cov_syst = cov_matrix[bin_start:bin_end, bin_start:bin_end]

    return dict(bin_edges=bin_edges, category_data=category_data, category_err=category_err,
                data_values=data_hist.values(), data_errors=data_hist.errors(), cov_syst=cov_syst)


def _render_gundam_stacked(inp, categories_config, stack_order, fit_type, is_data, xlabel, ylabel,
                           title, containment, sample_label, genie_label, pot, xlim, ylim_top,
                           yrange_factor, ylim_ratio, figsize, chi2_stat_source, show_ppfx, text_block_x=0.93, text_block_scale=0.85, text_block_side='right',
                           zoom_range=None, zoom_bounds=(0.10, 0.17, 0.36, 0.33)):
    bin_edges = np.asarray(inp['bin_edges'], dtype=float)
    category_data = inp['category_data']
    category_err = inp['category_err']
    data_values = np.asarray(inp['data_values'], dtype=float)
    data_errors = np.asarray(inp['data_errors'], dtype=float)
    cov_syst = np.asarray(inp['cov_syst'], dtype=float)

    bin_widths = np.diff(bin_edges)
    bin_centers = bin_edges[:-1] + bin_widths / 2
    syst_errors = np.sqrt(np.diag(cov_syst))

    # Group categories by (label, color); the GUNDAM histograms are densities
    # (events per unit of the variable, rescaleAsBinWidth).
    unique_categories = {}
    unique_err2 = {}
    err_available = True
    for cat in stack_order:
        if cat not in category_data:
            continue
        key = categories_config[cat]
        unique_categories.setdefault(key, np.zeros_like(category_data[cat]))
        unique_categories[key] = unique_categories[key] + category_data[cat]
        if category_err.get(cat) is None:
            err_available = False
        else:
            unique_err2[key] = unique_err2.get(key, 0.0) + category_err[cat] ** 2

    cumulative = np.zeros_like(list(unique_categories.values())[0])
    for values in unique_categories.values():
        cumulative = cumulative + values

    # MC statistical uncertainty of the prediction (density units): from the
    # Sumw2 of the category histograms; if a histogram has none, the Poisson
    # error sqrt(N) of the prediction.
    mc_stat = None
    if err_available and unique_err2:
        mc_stat = np.sqrt(np.sum(list(unique_err2.values()), axis=0))
        if not np.any(mc_stat > 0):
            mc_stat = None
    mc_stat_source = 'Sumw2'
    if mc_stat is None:
        mc_stat_source = 'sqrt(N)'
        print("Warning: the category histograms have no Sumw2, so the MC statistical band "
              "(ratio panel, 'Stat.') uses sqrt(N) of the prediction. This overestimates it "
              "if the MC sample is larger than the data.")
        mc_stat = np.sqrt(np.maximum(cumulative * bin_widths, 0.0)) / bin_widths
    total_err = np.sqrt(syst_errors ** 2 + mc_stat ** 2)

    # ---------------- chi^2 / Ndof ----------------
    # Poisson variance of a density d = N/w is N/w^2 = d/w.
    if chi2_stat_source == 'prediction':
        cov_stat = np.diag(cumulative / bin_widths)
    elif chi2_stat_source == 'data':
        cov_stat = np.diag(np.where(data_values > 0, data_values, 1.0) / bin_widths)
    else:
        raise ValueError(f"Unknown chi2_stat_source: {chi2_stat_source}")
    cov_total = cov_syst + cov_stat
    if cov_total.shape[0] != len(cumulative):
        print(f"Warning: cov shape {cov_total.shape} doesn't match cumulative shape "
              f"{cumulative.shape}. Check cov_bin_range.")
    try:
        cov_inv = np.linalg.inv(cov_total)
    except np.linalg.LinAlgError:
        cov_inv = np.linalg.pinv(cov_total)
    residual = data_values - cumulative
    chi2 = float(residual @ cov_inv @ residual)
    ndof = len(cumulative)
    p_value = _pvalue(chi2, ndof)

    # Shape-only chi^2, in event counts. The prediction m is rescaled to the
    # data total, m'_i = (D/T) m_i, with T = sum(m), D = sum(d). Propagating
    # the covariance M of m through the rescaling, dm'_i/dm_k = (D/T)(delta_ik
    # - m_i/T), gives M' = (D/T)^2 P M P^T with P_ik = delta_ik - m_i/T. The
    # statistical term is the same diagonal as in the total chi^2 (not
    # rescaled). One degree of freedom is lost to the normalization.
    chi2_shape, ndof_shape, p_shape = None, None, None
    m_cnt = cumulative * bin_widths
    d_cnt = data_values * bin_widths
    T_pred, D_data = float(m_cnt.sum()), float(d_cnt.sum())
    if T_pred > 0 and D_data > 0 and len(m_cnt) > 1:
        n_bins = len(m_cnt)
        W = np.diag(bin_widths)
        M_cnt = W @ cov_syst @ W
        stat_cnt = np.diag(cov_stat) * bin_widths ** 2
        f_norm = D_data / T_pred
        P = np.eye(n_bins) - np.outer(m_cnt, np.ones(n_bins)) / T_pred
        cov_shape = f_norm ** 2 * (P @ M_cnt @ P.T) + np.diag(stat_cnt)
        diff_shape = d_cnt - f_norm * m_cnt
        try:
            chi2_shape = float(diff_shape @ np.linalg.solve(cov_shape, diff_shape))
        except np.linalg.LinAlgError:
            chi2_shape = float(diff_shape @ np.linalg.pinv(cov_shape) @ diff_shape)
        ndof_shape = n_bins - 1
        p_shape = _pvalue(chi2_shape, ndof_shape)
    # ----------------------------------------------

    # Figure: main panel + Data/MC panel (height ratios 3 : 0.825, no gap).
    # The margins are fixed (in inches, measured on the selection plots at 5.5 x 6.0 in)
    # instead of letting constrained layout size the axes from the tick labels, so that
    # every plot made with this function has axes of the same size.
    fig = plt.figure(figsize=figsize)
    try:
        fig.set_layout_engine('none')
    except AttributeError:
        fig.set_constrained_layout(False)
    W, H = figsize
    m_left, m_right, m_top, m_bottom, gap = 0.52, 0.20, 0.53, 0.50, 0.25
    axes_h = H - m_top - m_bottom - gap
    h_main, h_ratio = axes_h * 3 / 3.825, axes_h * 0.825 / 3.825
    gs = fig.add_gridspec(2, 1, height_ratios=[3, 0.825],
                          hspace=gap / ((h_main + h_ratio) / 2),
                          left=m_left / W, right=1 - m_right / W,
                          top=1 - m_top / H, bottom=m_bottom / H)
    ax = fig.add_subplot(gs[0])
    ax_ratio = fig.add_subplot(gs[1], sharex=ax)

    ax.set_ylabel(ylabel, fontsize=12, weight='bold')
    x_range = tuple(xlim) if xlim else (bin_edges[0], bin_edges[-1])
    ax.set_xlim(*x_range)
    ax.tick_params(axis='both', which='major', labelsize=12, size=8, width=2)

    # Total uncertainty band (light gray, 'xxx' hatching) with a gray line on top.
    _draw_error_boxes(ax, bin_centers, cumulative, bin_widths / 2, total_err,
                      facecolor='lightgray', edgecolor='gray', alpha=1.0, hatch='xxx', linewidth=0.0)
    y_top = cumulative + total_err
    ax.step(bin_edges, np.append(y_top, y_top[-1]), where='post',
            color='grey', linewidth=1.5, zorder=1)

    # Stacked histogram. Legend labels: fraction of the prediction per category.
    cat_labels = [f'{label} ({100 * float((v * bin_widths).sum()) / float((cumulative * bin_widths).sum()):.2f}%)'
                  for (label, color), v in unique_categories.items()]
    colors = [color for (label, color) in unique_categories.keys()]
    n_cat = len(unique_categories)
    ax.hist([bin_centers] * n_cat, weights=list(unique_categories.values()), bins=bin_edges,
            label=cat_labels, color=colors, alpha=0.75, histtype='barstacked', stacked=True)

    # Prediction line. The legend quotes an event count: density x bin width.
    total_events = float((cumulative * bin_widths).sum())
    prediction_label = f'Prediction ({total_events:.1f} events)'
    ax.step(bin_edges, np.append(cumulative, cumulative[-1]), where='post',
            color='black', linewidth=1.5, label=prediction_label)

    # Data points (bins without data are left out).
    data_mask = data_values > 0
    data_label = f"Data ({float((data_values * bin_widths).sum()) + inp.get('data_overflow', 0):.0f} events)"
    ax.errorbar(bin_centers[data_mask], data_values[data_mask],
                xerr=(bin_widths / 2)[data_mask], yerr=data_errors[data_mask],
                fmt='o', markersize=6, markerfacecolor='black', markeredgecolor='black',
                color='black', capsize=3, capthick=1.5, elinewidth=1.5, label=data_label)

    # Legend: Data, Prediction, then the categories from the top of the stack
    # down, then the uncertainty band and one empty entry.
    h_all, l_all = ax.get_legend_handles_labels()
    by_label = dict(zip(l_all, h_all))
    order = [data_label, prediction_label] + cat_labels[::-1]
    handles = [by_label[l] for l in order if l in by_label]
    labels = [l for l in order if l in by_label]
    handles.append(plt.Rectangle((0, 0), 1, 1, fc='lightgray', ec='gray', alpha=0.6,
                                 hatch='xxx', linewidth=0.8))
    labels.append('All Systematics')
    handles.append(plt.Line2D([0], [0], color='none'))
    labels.append('')
    leg = ax.legend(handles, labels, fontsize=10, ncol=2, loc='upper center',
                    bbox_to_anchor=(0.5, 1.0), borderaxespad=1.2, labelspacing=0.3)

    # Text block: containment box, PPFX, chi2/ndf, chi2_shape/ndf, GENIE.
    # The block starts right below the legend with no gap: the top edge of the box is
    # level with the bottom of the lowest legend row (the legend bbox ends one borderpad,
    # 0.4 x 10 pt, below it; the box edge is one box pad, 0.35 x 8 pt, above its text).
    k = text_block_scale
    # Text block (containment box, PPFX, chi2 lines, GENIE) under the legend, on the
    # `text_block_side` of the axes. Right: right-aligned at x = text_block_x (axes
    # fraction), box top level with the legend bottom. Left: left-aligned at
    # x = 1 - text_block_x, with an extra 12 pt gap below the legend. Each following line
    # is anchored to the bbox of the previous one, so all share the aligned edge.
    if text_block_side not in ('right', 'left'):
        raise ValueError("text_block_side must be 'right' or 'left'")
    _left = text_block_side == 'left'
    _ha = 'left' if _left else 'right'
    _cx = 0 if _left else 1                       # bbox corner of the previous line used as anchor
    _x0 = (1 - text_block_x) if _left else text_block_x
    _gap = 12 if _left else 0
    top_xy = dict(xy=(_x0, 0), xycoords=('axes fraction', leg),
                  xytext=(0, 0.4 * 10 - 0.35 * 8 * k - _gap), textcoords='offset points')
    if containment:
        cont = ax.annotate(containment, fontsize=8 * k, color='black',
                           horizontalalignment=_ha, verticalalignment='top',
                           bbox=dict(boxstyle='square,pad=0.35', fc='white', ec='black', lw=0.8),
                           **top_xy)
        ppfx_kw = dict(xy=(_cx, 0), xycoords=cont, xytext=(0, -8 * k), textcoords='offset points')
    else:
        ppfx_kw = top_xy
    anchor = ax.annotate(r'$\mathbf{PPFX\ REWEIGHT\ APPLIED}$' if show_ppfx else '',
                         fontsize=7 * k, color='black',
                         horizontalalignment=_ha, verticalalignment='top', **ppfx_kw)
    prev = ax.annotate(rf'$\chi^2/\mathrm{{ndf}} = {chi2:.1f}/{ndof}\ ({_format_pvalue(p_value)})$',
                       xy=(_cx, 0), xycoords=anchor, xytext=(0, -2 * k), textcoords='offset points',
                       fontsize=10 * k, color='black',
                       horizontalalignment=_ha, verticalalignment='top')
    if chi2_shape is not None:
        prev = ax.annotate(rf'$\chi^2_{{\mathrm{{shape}}}}/\mathrm{{ndf}} = {chi2_shape:.1f}/{ndof_shape}\ ({_format_pvalue(p_shape)})$',
                           xy=(_cx, 0), xycoords=prev, xytext=(0, -1 * k), textcoords='offset points',
                           fontsize=10 * k, color='black',
                           horizontalalignment=_ha, verticalalignment='top')
    if genie_label:
        ax.annotate(f'{GENIE_VERSION}\n{GENIE_TUNE}', xy=(_cx, 0), xycoords=prev,
                    xytext=(0, -3 * k), textcoords='offset points',
                    fontsize=10 * k, color='gray',
                    horizontalalignment=_ha, verticalalignment='top')

    # y range: room for the legend and the text block.
    if ylim_top is not None:
        if np.ndim(ylim_top) == 0:
            ax.set_ylim(0, ylim_top)
        else:
            ax.set_ylim(*ylim_top)
    else:
        ax.set_ylim(None, ax.get_ylim()[1] * yrange_factor)

    # Zoom inset: the same stacked prediction, uncertainty band and data, restricted to
    # `zoom_range` on x, with its own y range (0 to 10% above the tallest value in the window).
    if zoom_range is not None:
        from matplotlib.ticker import FormatStrFormatter
        zlo, zhi = zoom_range
        zax = ax.inset_axes(list(zoom_bounds), zorder=5)
        zax.set_facecolor('white')
        _draw_error_boxes(zax, bin_centers, cumulative, bin_widths / 2, total_err,
                          facecolor='lightgray', edgecolor='gray', alpha=1.0, hatch='xxx', linewidth=0.0)
        zax.step(bin_edges, np.append(y_top, y_top[-1]), where='post',
                 color='grey', linewidth=1.2, zorder=1)
        zax.hist([bin_centers] * n_cat, weights=list(unique_categories.values()), bins=bin_edges,
                 color=colors, alpha=0.75, histtype='barstacked', stacked=True)
        zax.step(bin_edges, np.append(cumulative, cumulative[-1]), where='post',
                 color='black', linewidth=1.2)
        zax.errorbar(bin_centers[data_mask], data_values[data_mask],
                     xerr=(bin_widths / 2)[data_mask], yerr=data_errors[data_mask],
                     fmt='o', markersize=4, markerfacecolor='black', markeredgecolor='black',
                     color='black', capsize=2, capthick=1.0, elinewidth=1.0)
        zax.set_xlim(zlo, zhi)
        in_win = (bin_centers >= zlo) & (bin_centers <= zhi)
        if in_win.any():
            ymax = max(float(np.max((cumulative + total_err)[in_win])),
                       float(np.max((data_values + data_errors)[in_win & data_mask]))
                       if (in_win & data_mask).any() else 0.0)
            raw_step = ymax * 1.1 / 4
            mag = 10 ** np.floor(np.log10(raw_step))
            step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw_step)
            ztop = step * np.ceil(ymax * 1.1 / step)
            zax.set_ylim(0, ztop)
            zax.set_yticks(np.arange(0, ztop + 0.5 * step, step))
        zax.set_xticks(np.linspace(zlo, zhi, 5))
        zax.xaxis.set_major_formatter(FormatStrFormatter('%.2f'))
        zax.ticklabel_format(axis='y', style='sci', scilimits=(0, 0))
        zax.tick_params(axis='both', which='major', labelsize=9, size=4, width=1, direction='in',
                        top=True, right=True)
        zax.yaxis.get_offset_text().set_fontsize(9)
        zax.grid(True, color='0.85', linestyle='--', linewidth=0.5)
        zax.set_axisbelow(True)

    # Data/MC panel.
    ratio_pred = cumulative
    with np.errstate(divide='ignore', invalid='ignore'):
        ratio = np.where(data_values > 0, data_values / ratio_pred, 0)
        ratio_err = np.where(ratio_pred > 0, data_errors / ratio_pred, 0)
        rel_stat = np.where(ratio_pred > 0, mc_stat / ratio_pred, 0)
        rel_total = np.where(ratio_pred > 0, total_err / ratio_pred, 0)
    ax_ratio.axhline(y=1.0, color='black', linestyle='--', linewidth=1)
    stat_band_color, stat_band_alpha, total_band_color = 'dimgray', 0.6, 'lightgray'
    ones = np.ones(len(bin_centers))
    _draw_error_boxes(ax_ratio, bin_centers, ones, bin_widths / 2, rel_total,
                      facecolor=total_band_color, edgecolor='gray', alpha=1.0, hatch='xxx', linewidth=0.0)
    _draw_error_boxes(ax_ratio, bin_centers, ones, bin_widths / 2, rel_stat,
                      facecolor=stat_band_color, edgecolor='none', alpha=stat_band_alpha, linewidth=0.0)
    ratio_handles = [plt.Rectangle((0, 0), 1, 1, fc=stat_band_color, ec='none', alpha=stat_band_alpha),
                     plt.Rectangle((0, 0), 1, 1, fc=total_band_color, ec='gray', alpha=0.6,
                                   hatch='xxx', linewidth=0.8)]
    ax_ratio.legend(ratio_handles, ['Stat.', 'Stat.+Syst.'], fontsize=8, ncol=2,
                    loc='upper left', frameon=False, columnspacing=0.8,
                    handletextpad=0.4, borderaxespad=1.2)
    ax_ratio.errorbar(bin_centers[data_mask], ratio[data_mask],
                      xerr=(bin_widths / 2)[data_mask], yerr=ratio_err[data_mask],
                      fmt='o', markersize=4, markerfacecolor='black', markeredgecolor='black',
                      color='black', capsize=2, elinewidth=1)
    ax_ratio.set_ylabel('Data/MC', fontsize=12, weight='bold')
    ax_ratio.set_xlabel(xlabel, fontsize=12, weight='bold')
    ax_ratio.set_ylim(*ylim_ratio)
    ax_ratio.tick_params(axis='both', which='major', labelsize=12, size=8, width=2)
    ax_ratio.set_xlim(*x_range)
    ax.set_xlabel('')
    ax.tick_params(labelbottom=False)

    # POT (top right) and header (top left), above the axes.
    yr, xr = ax.get_ylim(), ax.get_xlim()
    usey = yr[1] + 0.025 * (yr[1] - yr[0])
    pot_artist = ax.text(x=xr[1] - 0.02 * (xr[1] - xr[0]), y=usey, s=pot, fontsize=10,
                         color='black', horizontalalignment='right')
    sub_artist = _mark_header(ax, title, fontsize=10, va='baseline')
    # A long second line (e.g. the sideband) must not run into the POT label: shrink
    # it in steps of 0.25 pt (down to 8 pt) until there are at least 8 px between them.
    if sub_artist is not None:
        try:
            renderer = fig.canvas.get_renderer()
            fs = sub_artist.get_fontsize()
            while (fs > 8 and sub_artist.get_window_extent(renderer).x1 + 8
                   > pot_artist.get_window_extent(renderer).x0):
                fs -= 0.25
                sub_artist.set_fontsize(fs)
        except Exception:
            pass

    # Margins: the fixed margins fit the usual tick labels; if the y tick labels / axis
    # label (or the last x tick label) stick out of the figure, widen the figure by the
    # missing amount. The axes keep their size in inches.
    try:
        renderer = fig.canvas.get_renderer()
        _pad = 0.06 * fig.dpi
        _bbs = [b for b in (ax.yaxis.get_tightbbox(renderer), ax_ratio.yaxis.get_tightbbox(renderer))
                if b is not None]
        _x0 = min(b.x0 for b in _bbs)
        _bbs = [b for b in (ax.xaxis.get_tightbbox(renderer), ax_ratio.xaxis.get_tightbbox(renderer))
                if b is not None]
        _x1 = max(b.x1 for b in _bbs)
        extra_l = max(0.0, _pad - _x0) / fig.dpi
        extra_r = max(0.0, _x1 + _pad - W * fig.dpi) / fig.dpi
        if extra_l > 0 or extra_r > 0:
            Wn = W + extra_l + extra_r
            fig.set_size_inches(Wn, H)
            gs.update(left=(m_left + extra_l) / Wn, right=1 - (m_right + extra_r) / Wn)
    except Exception as exc:
        print(f"Warning: could not adjust the figure margins ({exc})")

    return fig, (ax, ax_ratio), {'chi2': chi2, 'ndof': ndof, 'p_value': p_value,
                                 'chi2_shape': chi2_shape, 'ndof_shape': ndof_shape,
                                 'p_value_shape': p_shape, 'mc_stat_source': mc_stat_source}


def plot_gundam_stacked(
    postfit_file_path,
    fitterengine_file_path,
    fit_type='prefit',
    sample_name='signal_dpT',
    variable_name='reco_dpT_lp',
    cov_bin_range=(0, 12),
    categories_config=None,
    is_data=False,
    stack_order=None,
    xlabel=r'$\delta p_T^{\mathrm{reco}}$ [MeV/c]',
    ylabel='Candidates / (MeV/c)',
    title=None,
    sample_label=r'$\nu_\mu$CC0$\pi$ | Signal Selection',
    containment=None,
    genie_label=True,
    pot='NuMI 2.36$\\times 10^{19}$ POT',
    xlim=None,
    ylim_top=None,
    yrange_factor=1.8,
    ylim_ratio=(0.0, 2.0),
    figsize=(5.4, 6.0),
    style_file=None,
    output_file=None,
    save_dir=None,
    save_name=None,
    show_plot=True,
    chi2_stat_source='prediction',
    show_ppfx=True,
    text_block_x=0.93,
    text_block_side='right',
    text_block_scale=0.85,
    title_n_lines=None,
    mc_stat_weight=None,
    data_overflow_source=None,
    zoom_range=None,
    zoom_bounds=(0.10, 0.17, 0.36, 0.33),
):
    """
    Stacked prediction from a GUNDAM output with the data overlaid and a
    Data/MC panel, in the design of the ICARUS selection plots (spineplot).

    Parameters (design)
    -------------------
    title : str, optional
        Header, '$\\bf{ICARUS}$ DATA\\n<second line>'. Default: built
        from is_data, fit_type and sample_label, e.g. 'ICARUS DATA' over
        'sample_label | PREFIT'.
    sample_label : str
        Second line of the default header.
    containment : str, optional
        Muon-containment box above the PPFX text, a bold mathtext string, e.g.
        r'$\\mathbf{Contained\\ \\mu^{\\pm},\\ p_\\mu\\ <\\ 0.8\\ GeV/c}$'.
    genie_label : bool
        Write the GENIE version and tune under the chi^2 lines.
    pot : str
        Exposure label, top right.
    text_block_side : {'right', 'left'}
        Side of the axes where the text block (containment box, PPFX, chi^2, GENIE) goes
        under the legend. Default 'right'.
    text_block_x : float
        Right edge of the text block (containment box, PPFX, chi^2, GENIE), in axes
        fraction. The block starts just below the legend.
    zoom_range : (float, float), optional
        If given, add a zoom inset with the stacked prediction, band and data restricted
        to this x range (e.g. (0.8, 1.0) for cos(theta)), with its own y range.
    zoom_bounds : (x0, y0, width, height)
        Inset position in axes fractions. Keep it clear of the text block.
    text_block_scale : float
        Scale of the text block (font sizes and spacings): 1.0 is the size of the
        spineplot selection plots.
    yrange_factor : float
        The top of the y axis is this factor times the automatic top, to leave
        room for the legend and the text block.
    ylim_ratio : tuple
        y range of the Data/MC panel.
    title_n_lines : ignored (kept so that old calls still run).
    mc_stat_weight : float or None
        Mean event weight sum(w^2)/sum(w) of the MC sample. The errors stored in the
        GUNDAM histograms are sqrt(sum w), not sqrt(sum w^2); if given, they are
        multiplied by sqrt(mc_stat_weight) to get the MC statistical error. None
        keeps the stored errors.

    Returns
    -------
    fig, (ax1, ax2), chi2_info
        chi2_info has keys 'chi2', 'ndof', 'p_value', 'chi2_shape', 'ndof_shape',
        'p_value_shape' and 'mc_stat_source' (where the MC statistical band
        comes from: the Sumw2 of the histograms or sqrt(N)).
    """
    # Default category configuration (colors match the medulla/spineplot
    # scheme: Signal #003087, Other CC #FFD100, nu NC #CC0000,
    # OOFV #2E8B57, Others/Cosmic #FF69B4)
    if categories_config is None:
        categories_config = {
            0: (r'$\nu_\mu$CC0$\pi$ QE', '#003087'),
            1: (r'$\nu_\mu$CC0$\pi$ 2p2h', '#4A7CC7'),
            2: (r'$\nu_\mu$CC0$\pi$ $\pi$ abs.', '#9DC3F7'),
            3: (r'$\nu_\mu$CC0$\pi$ OOFV', '#2E8B57'),
            4: (r'$\nu_\mu$CC1$\pi^\pm$', '#FF8C00'),
            5: ('Other CC', '#FFD100'),
            6: ('Other CC', '#FFD100'),
            7: ('Other CC', '#FFD100'),
            8: (r'$\nu$ NC', '#CC0000'),
            # Others = medulla categories 9 (unmatched MC) and 11 (off-beam + rock); in the
            # GUNDAM trees these are 9 (unmatched MC) and 10 (off-beam, rock). Same label and
            # colour, so _render_gundam_stacked sums them into one legend entry.
            9: ('Others', '#FF69B4'),
            10: ('Others', '#FF69B4'),
            11: ('Others', '#FF69B4'),
        }
    # Default stack order (backgrounds first, signal last)
    if stack_order is None:
        stack_order = [11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1, 0]

    if title is None:
        fit_word = 'PREFIT' if fit_type in ('prefit', 'pre-fit') else 'POSTFIT'
        title = (r'$\bf{ICARUS}$ ' + ('DATA' if is_data else 'MC')
                 + '\n' + sample_label + ' | ' + fit_word)

    inp = _load_gundam_stacked(postfit_file_path, fitterengine_file_path, fit_type, sample_name,
                               variable_name, cov_bin_range, categories_config, is_data)

    # Data events outside the plotted range (overflow bin of the sample binning). Only the
    # "Data (N events)" legend label includes them, as in the medulla plots; the prediction
    # label, the ratio panel and the chi2 use the plotted bins only.
    inp['data_overflow'] = 0
    if data_overflow_source is not None:
        _e = np.asarray(inp['bin_edges'], dtype=float)
        inp['data_overflow'] = count_events_outside_range(
            data_overflow_source['file'], data_overflow_source['tree'],
            data_overflow_source['variable'], (_e[0], _e[-1]), data_overflow_source.get('cuts'))

    if mc_stat_weight is not None:
        _f = float(mc_stat_weight) ** 0.5
        inp['category_err'] = {c: (None if e is None else e * _f)
                               for c, e in inp['category_err'].items()}

    with plt.rc_context(_STYLE_RC):
        if style_file:
            plt.style.use(style_file)
        fig, axes, chi2_info = _render_gundam_stacked(
            inp, categories_config, stack_order, fit_type, is_data, xlabel, ylabel, title,
            containment, sample_label, genie_label, pot, xlim, ylim_top, yrange_factor,
            ylim_ratio, figsize, chi2_stat_source, show_ppfx, text_block_x, text_block_scale, text_block_side,
            zoom_range, zoom_bounds)

        if output_file:
            fig.savefig(output_file, dpi=300)
        if save_dir is not None and save_name is not None:
            os.makedirs(os.path.join(save_dir, 'pdf'), exist_ok=True)
            os.makedirs(os.path.join(save_dir, 'jpeg'), exist_ok=True)
            fig.savefig(os.path.join(save_dir, 'pdf', f'{save_name}.pdf'))
            fig.savefig(os.path.join(save_dir, 'jpeg', f'{save_name}.jpeg'), dpi=300)
        if show_plot:
            # The legend row heights depend on the render dpi (text metrics are rounded
            # to whole pixels), so a figure drawn at the screen dpi has taller legend
            # rows than the saved 300 dpi files. Show the same 300 dpi rendering that is
            # saved, scaled to the nominal size (100 px per inch).
            try:
                import io, base64
                from IPython import get_ipython
                from IPython.display import display, HTML
                if get_ipython() is None:
                    raise ImportError
                buf = io.BytesIO()
                fig.savefig(buf, format='png', dpi=300)
                b64 = base64.b64encode(buf.getvalue()).decode('ascii')
                display(HTML('<img src="data:image/png;base64,%s" width="%d" '
                             'style="width:%dpx; max-width:100%%;">'
                             % (b64, int(fig.get_size_inches()[0] * 100), int(fig.get_size_inches()[0] * 100))))
                plt.close(fig)
            except ImportError:
                plt.show()

    return fig, axes, chi2_info
