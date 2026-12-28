import uproot
import matplotlib.pyplot as plt
import numpy as np
import re
from matplotlib.legend_handler import HandlerErrorbar
from matplotlib.container import ErrorbarContainer

# Design of the histogram plots (plot_gundam_stacked): same rcParams and same header.
try:
    from src.plot_gundam_stacked import _STYLE_RC, _mark_header, _header_word
except ImportError:
    from plot_gundam_stacked import _STYLE_RC, _mark_header, _header_word


class _MarkerOnlyErrorbarHandler(HandlerErrorbar):
    """Legend handle for data points drawn with ax.errorbar: thin cross (error bars) with
    the marker on top, so the marker shape is not hidden by thick bars and caps.
    `ms`, `cap` (cap length) and `lw` set the size of the marker, caps and lines (pt);
    `xerr_size` / `yerr_size` (in font sizes) the length of the bars."""
    def __init__(self, ms=6, cap=6, lw=1.5, **kwargs):
        super().__init__(**kwargs)
        self._ms, self._cap, self._lw = ms, cap, lw

    def create_artists(self, *args, **kwargs):
        arts = list(super().create_artists(*args, **kwargs))
        is_dot = lambda a: hasattr(a, 'get_marker') and a.get_marker() == 'o'
        for a in arts:
            if is_dot(a):
                a.set_markersize(self._ms)
                continue
            if hasattr(a, 'set_markersize'):      # caps
                a.set_markersize(self._cap)
                a.set_markeredgewidth(self._lw)
            if hasattr(a, 'set_linewidth'):
                a.set_linewidth(self._lw)
        return [a for a in arts if not is_dot(a)] + [a for a in arts if is_dot(a)]


def _wrap_axis_label(fig, label, max_len_in, fontsize=12, weight='bold'):
    """
    Split an axis label into lines no longer than max_len_in inches (greedy, at the spaces).
    Handles plain labels and labels of the form r'$\mathbf{A\ B\ C}$' (each line is wrapped
    in its own $\mathbf{...}$). Any other label is returned unchanged.
    Returns (label, number_of_lines).
    """
    m = re.fullmatch(r'\$\\mathbf\{([^$]*)\}\$', label)
    if m is not None:
        words = m.group(1).split('\\ ')
        make = lambda ws: '$\\mathbf{' + '\\ '.join(ws) + '}$'
    elif '$' not in label and '\n' not in label:
        words = label.split(' ')
        make = lambda ws: ' '.join(ws)
    else:
        return label, label.count('\n') + 1
    renderer = fig.canvas.get_renderer()

    def width_in(txt):
        t = fig.text(0, 0, txt, fontsize=fontsize, fontweight=weight)
        w = t.get_window_extent(renderer).width / fig.dpi
        t.remove()
        return w

    lines, cur = [], []
    for w in words:
        trial = cur + [w]
        if cur and width_in(make(trial)) > max_len_in:
            lines.append(make(cur))
            cur = [w]
        else:
            cur = trial
    if cur:
        lines.append(make(cur))
    return '\n'.join(lines), len(lines)


def _plot_scatter_hist_style(bin_centers, bin_widths, bin_edges_array, bin_values, bin_errors,
                             is_y_errors, xlabel, ylabel, title_line1, label, hline_nuisance,
                             figsize, pot, prior, margins, subtitle=None, strip_true=True,
                             legend_in_header=False, ylim_factor=1.6, show_grid=True, hline_value=None):
    """
    Scatter / cross-section plot in the design of the histogram plots
    (plot_gundam_stacked): DejaVu Sans, fixed margins in inches, ticks on all four
    sides, no grid, header with the green DATA box, POT at the top right, frameless
    legend and the same marker and error bar sizes as the data points of the histograms.
    """
    if figsize is None:
        figsize = (5.4, 4.5)
    # every extra line of the x label (12 pt bold) needs its own height: the figure grows
    # by that much so the axes keep their size
    extra_h = 0.21 * xlabel.count('\n')
    figsize = (figsize[0], figsize[1] + extra_h)
    with plt.rc_context(_STYLE_RC):
        fig = plt.figure(figsize=figsize)
        try:
            fig.set_layout_engine('none')
        except AttributeError:
            fig.set_constrained_layout(False)
        W, H = figsize
        m_left, m_right, m_top, m_bottom = margins
        m_bottom += extra_h
        # The y label is split into lines when it is longer than the axes are tall; every
        # extra line widens the left margin (and the figure, so the axes keep their width).
        ylabel, n_ylines = _wrap_axis_label(fig, ylabel, 0.95 * (H - m_top - m_bottom))
        extra_w = 0.21 * (n_ylines - 1)
        if extra_w:
            W += extra_w
            m_left += extra_w
            fig.set_size_inches(W, H)
        ax = fig.add_axes([m_left / W, m_bottom / H,
                           1 - (m_left + m_right) / W, 1 - (m_top + m_bottom) / H])

        prior_bar = None
        if prior is not None:
            prior_values, prior_errors, prior_label, prior_color, prior_alpha = prior
            prior_bar = ax.bar(bin_centers, height=2 * prior_errors,
                               bottom=prior_values - prior_errors, width=bin_widths,
                               color=prior_color, alpha=prior_alpha, zorder=1, label=prior_label)

        data_points = ax.errorbar(bin_centers, bin_values,
                                  xerr=bin_widths / 2,
                                  yerr=bin_errors if is_y_errors else None,
                                  fmt='o', markersize=6, markerfacecolor='black',
                                  markeredgecolor='black', color='black', capsize=3,
                                  capthick=1.5, elinewidth=1.5, label=label, zorder=3)

        # cross sections are plotted vs the true variable: the label has no 'True' prefix
        if strip_true:
            xlabel = re.sub(r'\$\\mathbf\{True\}\$\s*', '', xlabel)
        # A two-line label with a \mathbf first line (bin variable) keeps its second line
        # (explanation) in regular weight, as before; any other label is bold.
        multi = '\n' in xlabel and '\\mathbf' in xlabel
        ax.set_xlabel(xlabel, fontsize=12, weight='normal' if multi else 'bold')
        ax.set_ylabel(ylabel, fontsize=12, weight='bold')
        ax.set_xlim(bin_edges_array[0], bin_edges_array[-1])
        y_max_candidates = [np.max(bin_values + bin_errors)]
        if prior is not None:
            y_max_candidates.append(np.max(prior_values + prior_errors))
        ax.set_ylim(0, np.max(y_max_candidates) * ylim_factor)

        if hline_nuisance and hline_value is not None:
            # Reference line at hline_value (e.g. 0 for log-normal parameters) and a y range
            # symmetric around it that holds every point with its error, negative values included.
            ax.axhline(y=hline_value, color='black', linestyle='--', linewidth=1.0, alpha=0.8)
            dev = [np.max(np.abs(bin_values + s * bin_errors - hline_value)) for s in (-1, 1)]
            if prior is not None:
                dev += [np.max(np.abs(prior_values + s * prior_errors - hline_value)) for s in (-1, 1)]
            half = max(dev) * ylim_factor
            ax.set_ylim(hline_value - half, hline_value + half)
        elif hline_nuisance:
            ax.axhline(y=1, color='black', linestyle='--', linewidth=1.0, alpha=0.8)
            # Centre the line at y = 1 vertically: symmetric range around 1 that contains
            # the range used so far (0 to 1.6 x the tallest point).
            lo, hi = ax.get_ylim()
            half = max(hi - 1.0, 1.0 - lo)
            ax.set_ylim(1.0 - half, 1.0 + half)

        ax.grid(show_grid)     # dashed light-gray lines from the histogram style (_STYLE_RC)
        ax.set_axisbelow(True)
        ax.minorticks_on()
        ax.tick_params(axis='both', which='major', labelsize=12, size=8, width=2,
                       direction='in', top=True, right=True)
        ax.tick_params(axis='both', which='minor', direction='in', top=True, right=True)

        handles, labels = [], []
        if prior_bar is not None and prior_label:
            handles.append(prior_bar)
            labels.append(prior_label)
        if label:
            handles.append(data_points)
            labels.append(label)
        header_legend = None
        if handles:
            hmap = {ErrorbarContainer: (
                _MarkerOnlyErrorbarHandler(ms=4.5, cap=4, lw=1.0, xerr_size=0.6, yerr_size=0.45)
                if prior is not None else
                _MarkerOnlyErrorbarHandler(xerr_size=1.0, yerr_size=1.0))}
            if legend_in_header:
                # Same place and look as in plot_fit_constraints: one row above the axes,
                # top right, where the POT text goes in the other plots.
                header_legend = ax.legend(handles, labels, fontsize=10, loc='lower right',
                                          bbox_to_anchor=(1.0, 1.01), ncol=2, columnspacing=1,
                                          borderaxespad=0.2, handlelength=1.6, handler_map=hmap)
            else:
                ax.legend(handles, labels, fontsize=10, loc='upper right', borderaxespad=1.2,
                          handler_map=hmap)

        # POT (top right) and header (top left), above the axes, as in the histograms.
        if title_line1:
            # Same header as the histograms: 'ICARUS' in bold and the DATA box (MC box if the
            # given title is not a data one) on the first line, the sample name on the second
            # (e.g. 'nu_mu CC0pi | Cross Section'). The rest of title_line1 (experiment tag,
            # 'Work-in-Progress') is not drawn.
            word = _header_word(title_line1)
            title = r'$\bf{ICARUS}$ ' + word + '\n' + (subtitle if subtitle else ' ')
            yr, xr = ax.get_ylim(), ax.get_xlim()
            usey = yr[1] + 0.025 * (yr[1] - yr[0])
            if legend_in_header:
                pot_artist = header_legend     # no POT text; the legend takes its place
            else:
                pot_artist = ax.text(x=xr[1] - 0.02 * (xr[1] - xr[0]), y=usey, s=pot, fontsize=10,
                                     color='black', horizontalalignment='right')
            sub_artist = _mark_header(ax, title, fontsize=10, va='baseline')
            # A long second line must not run into the POT label (same rule as the histograms).
            if sub_artist is not None and pot_artist is not None:
                try:
                    renderer = fig.canvas.get_renderer()
                    fs = sub_artist.get_fontsize()
                    while (fs > 8 and sub_artist.get_window_extent(renderer).x1 + 8
                           > pot_artist.get_window_extent(renderer).x0):
                        fs -= 0.25
                        sub_artist.set_fontsize(fs)
                except Exception:
                    pass

    # The font file is chosen when the figure is drawn, not when the text is created, and the
    # figure is drawn (displayed / saved) after the 'with' block above has ended, so it would
    # fall back to the font of the global style file (different glyphs, bold may be missing).
    # The histogram plots avoid this by saving inside the block; here the figure draws itself
    # inside the histogram style every time.
    _draw = fig.draw

    def _draw_in_hist_style(renderer, *args, **kwargs):
        with plt.rc_context(_STYLE_RC):
            return _draw(renderer, *args, **kwargs)

    fig.draw = _draw_in_hist_style
    fig._hist_style = True      # lets overlay_genie_nuisance_xsec measure text in the same style
    return fig, ax


def plot_scatter(filename, is_cross_section, hist_path, xlabel, ylabel, bin_edges_labels, is_y_errors,
                       title_line1=None, label=None, hline_nuisance=False,
                       figsize=None, pot='POT', remove_last_bin=True, scaling_power_of_10=1.0,
                       show_prior=False, prior_hist_path=None, prior_label='Pre-fit value',
                       prior_color='salmon', prior_alpha=0.6,
                       hist_style=None, margins=(0.75, 0.20, 0.53, 0.50),
                       subtitle='__default__', legend_in_header=False,
                       binary_grid_files=None, binary_grid_hist_path=None, ylim_factor=1.6,
                       show_grid=True, hline_value=None):
    """
    Plot cross-section data from a ROOT file with error bars.

    Parameters
    ----------
    filename : str
        Path to the ROOT file
    hist_path : str
        Path to the histogram within the ROOT file (e.g., "gundam/calcXsec/throws/histograms/TrueDeltaPT_XS_TH1D;1")
    xlabel : str
        Label for the x-axis (use raw string with LaTeX, e.g., r'True $\delta_{pT}$ [GeV]')
    ylabel : str
        Label for the y-axis (use raw string with LaTeX, e.g., r'$\frac{d\sigma}{dp_T}$ $\left[\frac{cm^2}{GeV/c^2}\right]$')
    bin_edges_labels : list
        List of bin edge values to display on x-axis (e.g., [0.0, 0.2, 0.4, 0.6, 0.8, 1.0])
    title_line1 : str, optional
        First line of title (e.g., "ICARUS · NuMI Data (10% Run 2)")
    figsize : tuple, optional
        Figure size (width, height). Default is (5, 4)
    scaling_power_of_10 : float, optional
        Scaling factor for cross-section values (e.g., 1e40). Default is 1.0
    pot : str, optional
        POT label to display. Default is 'POT'
    remove_last_bin : bool, optional
        Whether to remove the last (overflow) bin. Default is True
    is_cross_section : bool
        Whether the data is a cross-section (applies scaling)
    is_y_errors : bool
        Whether to plot y-error bars
    label : str, optional
        Legend label for the data points
    hline_nuisance : bool, optional
        Whether to add a horizontal line at y=1. Default is False
    show_prior : bool, optional
        Whether to draw a shaded pre-fit (prior) band behind the post-fit points, the
        same way plot_fit_constraints does for nuisance parameters. Default is False.
    prior_hist_path : str, optional
        Path to the pre-fit histogram within the ROOT file. If None (default) and
        show_prior is True, it is derived from hist_path by replacing
        "postFitErrors_TH1D" with "preFitErrors_TH1D" -- the convention GUNDAM uses
        for every parameterSet (both histograms live side by side in the same
        directory, e.g. ".../BackgroundFit true_generator_q2/values/"). Pass this
        explicitly if hist_path doesn't follow that convention.
    prior_label : str, optional
        Legend label for the prior band. Default is 'Pre-fit value' (matches
        plot_fit_constraints' legend wording). Pass None to omit it from the legend.
    prior_color : str, optional
        Color of the prior band. Default is 'salmon' (matches plot_fit_constraints).
    prior_alpha : float, optional
        Alpha of the prior band. Default is 0.6 (matches plot_fit_constraints).

    hist_style : bool, optional
        Draw the plot in the design of the histogram plots (plot_gundam_stacked): axes,
        fonts, ticks, header and legend. Default None: on for cross sections
        (is_cross_section=True), off otherwise. Pass False for the previous design.
    margins : tuple, optional
        (left, right, top, bottom) margins in inches, hist_style only. The left margin
        is wider than in the histograms (0.52) to fit the d(sigma)/d(delta pT) label.
    subtitle : str, optional
        Second line of the header with hist_style (sample name, as in the histograms).
        Default 'nu_mu CC0pi | Cross Section'. Pass None for an empty second line.
    figsize : tuple, optional
        Figure size. Default (5.4, 4.5) with hist_style, (5, 4) otherwise.

    binary_grid_files : list of str, optional
        calcXsec outputs of the discrete binary-dial grid (VecFFCCQEshape, DecayAngMEC,
        Theta_Delta2Npi each fixed at 0 or 1: 8 files, made by run_binary_grid.sh). If given,
        the model systematic sigma_grid = (max - min)/2 of the best-fit cross section across
        the files is added in quadrature to the error of each bin:
            sigma_total = sqrt(sigma_fit**2 + sigma_grid**2).
        The central value is NOT changed: it stays the one in `filename`. The returned
        bin_errors_raw are the combined errors, so chi2s computed downstream from them
        include the grid term. Default None: no change.
    binary_grid_hist_path : str, optional
        Histogram path inside the grid files. Default: same as hist_path.
    ylim_factor : float, optional
        Top of the y axis, as a multiple of the tallest point plus its error (hist_style only).
        Default 1.6. Raise it to leave more room for the legend table.
    show_grid : bool, optional
        Draw the dashed background grid (hist_style only). Default True.
    hline_value : float, optional
        With hline_nuisance, draw the reference line at this value, with a y range symmetric
        around it that holds every point and its error (hist_style only); e.g. 0.0 for
        log-normal parameters. Default None: line at 1, as before.

    Returns
    -------
    fig, ax : matplotlib figure and axis objects
    bin_values_raw : np.ndarray
        Raw bin values (before scaling_power_of_10 applied)
    bin_errors_raw : np.ndarray
        Raw bin errors (before scaling_power_of_10 applied); fit error combined with the
        binary-grid half-spread when binary_grid_files is given
    """
    # Open the ROOT file
    file = uproot.open(filename)

    # Navigate to the histogram
    hist = file[hist_path]

    # Extract bin values and errors (raw, unscaled)
    if remove_last_bin:
        bin_values_raw = hist.values()[:-1]
        bin_errors_raw = hist.errors()[:-1]
    else:
        bin_values_raw = hist.values()
        bin_errors_raw = hist.errors()

    # Binary-dial grid: half-spread of the best-fit cross section across the grid files,
    # added in quadrature to the fit error. Central value unchanged.
    if binary_grid_files is not None:
        if len(binary_grid_files) != 8:
            raise ValueError(f"binary_grid_files should hold the 8 grid points, got {len(binary_grid_files)}")
        grid_path = hist_path if binary_grid_hist_path is None else binary_grid_hist_path
        grid = []
        for gf in binary_grid_files:
            gv = uproot.open(gf)[grid_path].values()
            grid.append(gv[:-1] if remove_last_bin else gv)
        grid = np.array(grid)
        if grid.shape[1] != len(bin_values_raw):
            raise ValueError("binary-grid histograms have a different number of bins than the nominal one")
        sigma_fit = bin_errors_raw
        sigma_grid = (grid.max(axis=0) - grid.min(axis=0)) / 2
        bin_errors_raw = np.sqrt(sigma_fit**2 + sigma_grid**2)
        print("Binary-dial grid (half-spread of 8 fits, added in quadrature; central value unchanged)")
        print(f"{'bin':>4} {'fit err %':>10} {'grid %':>8} {'total %':>8} {'growth %':>9}")
        for i, (v, a, g, t) in enumerate(zip(bin_values_raw, sigma_fit, sigma_grid, bin_errors_raw)):
            print(f"{i+1:>4} {100*a/v:>10.2f} {100*g/v:>8.2f} {100*t/v:>8.2f} {100*(t/a-1):>9.2f}")

    # Apply scaling for plotting
    if is_cross_section:
        bin_values = bin_values_raw * scaling_power_of_10
        bin_errors = bin_errors_raw * scaling_power_of_10
    else:
        bin_values = bin_values_raw
        bin_errors = bin_errors_raw

    # Optionally fetch the pre-fit (prior) histogram, same bin-removal/scaling treatment
    # as the post-fit one above, so the two are directly comparable bin-for-bin.
    if show_prior:
        if prior_hist_path is None:
            if "postFitErrors_TH1D" not in hist_path:
                raise ValueError(
                    "show_prior=True but prior_hist_path was not given and hist_path "
                    "does not contain 'postFitErrors_TH1D', so the pre-fit histogram "
                    "path can't be derived automatically. Pass prior_hist_path explicitly."
                )
            prior_hist_path = hist_path.replace("postFitErrors_TH1D", "preFitErrors_TH1D")
        prior_hist = file[prior_hist_path]

        if remove_last_bin:
            prior_values_raw = prior_hist.values()[:-1]
            prior_errors_raw = prior_hist.errors()[:-1]
        else:
            prior_values_raw = prior_hist.values()
            prior_errors_raw = prior_hist.errors()

        if is_cross_section:
            prior_values = prior_values_raw * scaling_power_of_10
            prior_errors = prior_errors_raw * scaling_power_of_10
        else:
            prior_values = prior_values_raw
            prior_errors = prior_errors_raw

    # Calculate bin centers from provided bin edges
    bin_edges_array = np.array(bin_edges_labels)
    bin_centers = (bin_edges_array[:-1] + bin_edges_array[1:]) / 2
    bin_widths = np.diff(bin_edges_array)

    use_hist_style = True if hist_style is None else hist_style
    if subtitle == '__default__':
        subtitle = r'$\nu_\mu$CC0$\pi$ | Cross Section' if is_cross_section else None
    if use_hist_style:
        if show_prior and label is None:
            label = 'Post-fit value'
        prior = (prior_values, prior_errors, prior_label, prior_color, prior_alpha) if show_prior else None
        fig, ax = _plot_scatter_hist_style(bin_centers, bin_widths, bin_edges_array, bin_values,
                                           bin_errors, is_y_errors, xlabel, ylabel, title_line1,
                                           label, hline_nuisance, figsize, pot, prior, margins, subtitle,
                                           strip_true=True, legend_in_header=legend_in_header,
                                           ylim_factor=ylim_factor, show_grid=show_grid,
                                           hline_value=hline_value)
        return fig, ax, bin_values_raw, bin_errors_raw

    # Create the plot
    if figsize is None:
        figsize = (5, 4)
    fig, ax = plt.subplots(figsize=figsize)

    # Default the data-point legend label to match plot_fit_constraints' wording
    # ('Post-fit value') whenever the prior band is shown, so the two legend entries
    # are consistent with the knob-pulling plots. Only kicks in when show_prior=True
    # and the caller didn't already ask for a specific label.
    if show_prior and label is None:
        label = 'Post-fit value'

    # Draw the prior band first (zorder=1) so the post-fit points (zorder=3) sit on top
    prior_bar = None
    if show_prior:
        prior_bar = ax.bar(bin_centers,
                            height=2 * prior_errors,
                            bottom=prior_values - prior_errors,
                            width=bin_widths,
                            color=prior_color,
                            alpha=prior_alpha,
                            zorder=1,
                            label=prior_label)

    # Plot using errorbar
    data_points = ax.errorbar(bin_centers,
                bin_values,
                xerr=bin_widths / 2,  # Half bin width for symmetric error bars
                yerr=bin_errors if is_y_errors else None,
                fmt='o',
                markersize=7,
                markerfacecolor='black',
                markeredgecolor='black',
                color='black',
                capsize=4,
                capthick=1.5,
                elinewidth=1.75,
                label=label,
                zorder=3,
                linewidth=2)

    # Set axis labels
    ax.set_xlabel(xlabel, fontsize=12, weight='bold')
    ax.set_ylabel(ylabel, fontsize=12, weight='bold')

    # Set axis limits
    ax.set_xlim(bin_edges_array[0], bin_edges_array[-1])
    y_min = 0
    y_max_candidates = [np.max(bin_values + bin_errors)]
    if show_prior:
        y_max_candidates.append(np.max(prior_values + prior_errors))
    y_max = np.max(y_max_candidates) * 1.6
    ax.set_ylim(y_min, y_max)

    if hline_nuisance:
        ax.axhline(y=1, color='black', linestyle='--', linewidth=1.0, alpha=0.8)

    # Set tick parameters
    ax.tick_params(axis='both', which='major',
                   labelsize=12,
                   size=8,
                   width=2,
                   direction='in')

    # Enable minor ticks
    ax.minorticks_on()
    ax.tick_params(axis='y', which='minor',
                   size=4,
                   width=1,
                   direction='in')
    ax.tick_params(axis='x', which='minor',
                   size=4,
                   width=1,
                   direction='in')

    # Add two-line title if provided
    if title_line1:
        yrange = ax.get_ylim()
        usey = yrange[1] + 0.01*(yrange[1] - yrange[0])
        xrange = ax.get_xlim()
        usex = xrange[0] + 0.01*(xrange[1] - xrange[0])
        color = 'black' if 'mock' in title_line1.lower() else ('chocolate' if 'data' in title_line1.lower() else 'blue')
        ax.text(x=usex, y=usey, s=title_line1, fontsize=10, color=color, verticalalignment='bottom')
        usex_right = xrange[1] - 0.025*(xrange[1] - xrange[0])
        ax.text(x=usex_right, y=usey, s=pot, fontsize=10, color="black",
                verticalalignment='bottom', horizontalalignment='right')

    # Force font family on tick labels
    # (named label_tick, not label, so it doesn't shadow the "label" parameter --
    # we still need the original legend-label string below)
    for label_tick in ax.get_xticklabels() + ax.get_yticklabels():
        label_tick.set_fontfamily('sans-serif')

    ax.yaxis.get_offset_text().set_fontfamily('sans-serif')
    ax.xaxis.get_offset_text().set_fontfamily('sans-serif')

    # Grid
    ax.grid(True, alpha=0.3)

    # Legend: only draw one if there's something to label (prior band and/or data points)
    legend_handles, legend_labels = [], []
    if show_prior and prior_bar is not None and prior_label:
        legend_handles.append(prior_bar)
        legend_labels.append(prior_label)
    if label:
        legend_handles.append(data_points)
        legend_labels.append(label)
    if legend_handles:
        # Same legend styling as plot_fit_constraints (fontsize, framealpha, two
        # columns) so the two plot types read consistently; placed inside the
        # axes' upper-right corner rather than plot_fit_constraints' above-the-frame
        # bbox_to_anchor, since that spot is already used here by the pot/title text.
        ax.legend(legend_handles, legend_labels,
                  loc='upper right',
                  fontsize=10,
                  framealpha=0.9,
                  ncol=2,
                  columnspacing=1)

    # Return the plot AND the raw (unscaled) values for reuse
    return fig, ax, bin_values_raw, bin_errors_raw
