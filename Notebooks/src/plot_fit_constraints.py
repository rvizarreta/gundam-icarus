import uproot
import numpy as np
import re
import matplotlib.pyplot as plt
from matplotlib.container import ErrorbarContainer
try:
    from src.plot_gundam_stacked import _STYLE_RC, _mark_header, _header_word
    from src.plot_scatter import _MarkerOnlyErrorbarHandler, _wrap_axis_label
except ImportError:
    from plot_gundam_stacked import _STYLE_RC, _mark_header, _header_word
    from plot_scatter import _MarkerOnlyErrorbarHandler, _wrap_axis_label
plt.style.use("/Users/rvizarreta/Library/CloudStorage/GoogleDrive-rvizarreta14@gmail.com/My Drive/🏛 PhD Repository/🚀 Research/🤖 Experiments&Projects/ICARUS/ICARUS_CC0pi_GUNDAM/gundam-icarus/style.mplstyle")

# Hardcoded mapping from raw token (as it appears in GUNDAM bin labels)
# to the human-readable label we want on the plot.
# Hardcoded mapping from raw token in GUNDAM bin labels to the
# human-readable label. Covers detector systematics (var01–var09),
# NuMI beam focusing dials, and hadron-production PCA components (HPC).
DETSYS_LABEL_MAP = {
    # PCA Components of Z Expansion # ────────────────────────────────────
    'b1' : 'ZExp_PCA_b1',
    'b2' : 'ZExp_PCA_b2',
    'b3' : 'ZExp_PCA_b3',
    'b4' : 'ZExp_PCA_b4',
    # '#0_GENIEReWeight_SBN_v1_multisigma_ZExpA1CCQE' : 'ZExp_PCA_A1',
    # '#1_GENIEReWeight_SBN_v1_multisigma_ZExpA2CCQE' : 'ZExp_PCA_A2',
    # '#2_GENIEReWeight_SBN_v1_multisigma_ZExpA3CCQE' : 'ZExp_PCA_A3',
    # '#3_GENIEReWeight_SBN_v1_multisigma_ZExpA4CCQE' : 'ZExp_PCA_A4',
    # ── Detector systematics ────────────────────────────────────────────
    'var01': 'Induction Gain',
    'var02': 'TPC Coherent Noise',
    'var03': 'TPC Intrinsic Noise',
    'var04': 'Lifetime',
    'var05': 'Scintillation (PMT QE)',
    'var06': 'Induction Gap',
    'var07': 'YZ Uniformity',
    'var08': 'Recombination',
    'var09': 'Cathode Bending',

    # ── NuMI beam focusing dials ────────────────────────────────────────
    'beam_horn_2kA':         r'Horn Current ($\pm$2 kA)',
    'beam_horn1_x_3mm':      r'Horn 1 X Position ($\pm$3 mm)',
    'beam_horn1_y_3mm':      r'Horn 1 Y Position ($\pm$3 mm)',
    'beam_horn2_x_3mm':      r'Horn 2 X Position ($\pm$3 mm)',
    'beam_horn2_y_3mm':      r'Horn 2 Y Position ($\pm$3 mm)',
    'beam_spot_1_3mm':       r'Beam Spot Size (1.3 mm)',
    'beam_spot_1_7mm':       r'Beam Spot Size (1.7 mm)',
    'beam_horns_0mm_water':  r'Horn Water Layer (0 mm)',
    'beam_horns_2mm_water':  r'Horn Water Layer ($\pm$2 mm)',
    'beam_Beam_shift_x_1mm': r'Beam X Shift ($\pm$1 mm)',
    'beam_Beam_shift_y_1mm': r'Beam Y Shift ($\pm$1 mm)',
    'beam_Target_z_7mm':     r'Target Z Position ($\pm$7 mm)',

    # ── Hadron Production PCA components (HPC) ──────────────────────────
    'hpc_0':  'HPC PC 0',
    'hpc_1':  'HPC PC 1',
    'hpc_2':  'HPC PC 2',
    'hpc_3':  'HPC PC 3',
    'hpc_4':  'HPC PC 4',
    'hpc_5':  'HPC PC 5',
    'hpc_6':  'HPC PC 6',
    'hpc_7':  'HPC PC 7',
    'hpc_8':  'HPC PC 8',
    'hpc_9':  'HPC PC 9',
    'hpc_10': 'HPC PC 10',
    'hpc_11': 'HPC PC 11',
    'hpc_12': 'HPC PC 12',
    'hpc_13': 'HPC PC 13',
    'hpc_14': 'HPC PC 14',
}


def plot_fit_constraints(filename, directory_path,
                        title_line1=None,
                        y_label=None,
                        figsize=(10, 14),
                        hist_style=True,
                        subtitle=None,
                        margins=None,
                        row_height=0.16):
    """
    Plot pre-fit and post-fit parameter constraints from GUNDAM ROOT file.

    Parameters
    ----------
    filename : str
        Path to the ROOT file
    directory_path : str
        Path to the directory containing the histograms
    title_line1 : str, optional
        Title text (e.g., "ICARUS · NuMI Data")
    figsize : tuple, optional
        Figure size (width, height). Default is (10, 14)
    hist_style : bool, optional
        Draw the plot in the design of the histogram plots (plot_gundam_stacked): DejaVu
        Sans, fixed margins in inches, ICARUS header with the DATA (or MC) box, dashed grid,
        ticks on all sides. Default True; False gives the previous design.
    subtitle : str, optional
        Second line of the header (hist_style). Default: 'nu_mu CC0pi | <parameter group>',
        the group being the directory in directory_path (e.g. 'Cross section Systematics';
        'Multisigma Flux Systematics' is shown as 'Flux Systematics').
    row_height : float or None, optional
        Height in inches of one parameter row (hist_style), so that plots with few parameters
        (e.g. the G4 ones) do not get rows much taller than the others. The figure height is
        computed from it (the height in figsize is ignored; axes at least 1 in tall). None:
        use the height of figsize. Default 0.16.
    margins : tuple, optional
        (left, right, top, bottom) in inches (hist_style). Default: the left margin fits
        the parameter names, the others are 0.3, 0.55 and 0.6.

    Returns
    -------
    fig, ax : matplotlib figure and axis objects
    """

    # Open the ROOT file
    file = uproot.open(filename)

    # Get the pre-fit and post-fit histograms
    prefit_hist = file[f"{directory_path}/preFitErrors_TH1D"]
    postfit_hist = file[f"{directory_path}/postFitErrors_TH1D"]

    # Extract data
    prefit_values = np.array(prefit_hist.values())
    prefit_errors = np.array(prefit_hist.errors())
    postfit_values = np.array(postfit_hist.values())
    postfit_errors = np.array(postfit_hist.errors())

    n_params = len(prefit_values)
    print(f"Number of parameters: {n_params}")

    # Get parameter names from bin labels
    labels = []
    try:
        axis = prefit_hist.axis()
        if hasattr(axis, 'labels'):
            raw_labels = list(axis.labels())
        else:
            raw_labels = []
            for i in range(1, n_params + 1):
                try:
                    label = axis.label(i)
                    raw_labels.append(label)
                except:
                    raw_labels.append(f"Param {i}")

        # Clean up labels: extract actual name from {string}_multisigma_{actual name}
        for label in raw_labels:
            if '_multisigma_' in label:
                actual_name = label.split('_multisigma_')[-1]
            elif 'hysyst_' in label:
                # Strip leading "#N_" index and everything up to and including "hysyst_"
                actual_name = re.sub(r'^#\d+_', '', label)  # remove "#0_", "#23_", etc.
                actual_name = actual_name.split('hysyst_', 1)[-1]  # remove "hysyst_" prefix
            else:
                actual_name = label

            # Apply hardcoded detector-systematics remap if a known token is present.
            # NOTE: We don't use \b boundaries because '_' is a word character,
            # so '\bvar01\b' would NOT match inside '#0_var01'. Instead, require
            # that the token is not followed by another digit, so 'var01' won't
            # accidentally match 'var010' if you extend the list later.
            for token, pretty in DETSYS_LABEL_MAP.items():
                if re.search(rf'{re.escape(token)}(?!\d)', actual_name):
                    actual_name = pretty
                    break

            labels.append(actual_name)

    except Exception as e:
        print(f"Could not extract labels: {e}")
        labels = [f"Param {i+1}" for i in range(n_params)]

    if hist_style:
        if subtitle is None:
            parts = directory_path.strip('/').split('/')
            group = parts[-2] if len(parts) >= 2 and parts[-1] == 'values' else parts[-1]
            group = group.replace('Multisigma ', '')
            subtitle = r'$\nu_\mu$CC0$\pi$ | ' + group
        return _fit_constraints_hist_style(
            prefit_values, prefit_errors, postfit_values, postfit_errors, labels,
            title_line1, subtitle, y_label, figsize, margins, row_height)

    # Create the plot
    fig, ax = plt.subplots(figsize=figsize)

    y_positions = np.arange(n_params) + 1.5

    # Plot pre-fit uncertainties as bars - capture first bar for legend
    prefit_bar = None
    for i in range(n_params):
        bar = ax.barh(y_positions[i],
                      2 * prefit_errors[i],
                      left=prefit_values[i] - prefit_errors[i],
                      height=1,
                      color='salmon',
                      alpha=0.6)
        if i == 0:  # Save first bar for legend
            prefit_bar = bar

    # Plot post-fit values as points with error bars
    postfit_points = ax.errorbar(postfit_values, y_positions,
                                  xerr=postfit_errors,
                                  yerr=0.475,
                                  fmt='o',
                                  color='black',
                                  markersize=4,
                                  capsize=3,
                                  elinewidth=1,
                                  linewidth=0)

    # Set axis labels
    ax.set_ylabel(y_label, fontsize=12, labelpad=100)
    ax.set_xlabel(r'$\mathbf{Parameter\ values}$ (a.u.)', fontsize=12)

    # Set y-axis with major ticks at integer positions (grid lines)
    ax.set_ylim(n_params+2, 0)
    ax.set_yticks(np.arange(n_params + 1))  # Grid lines at 0, 1, 2, ..., n_params
    ax.set_yticklabels([])  # No labels on primary axis

    # Manually add labels at the shifted positions (between grid lines)
    for i, label in enumerate(labels):
        ax.text(-0.02, y_positions[i], label,
                transform=ax.get_yaxis_transform(),
                ha='right', va='center', fontsize=8)

    # Set x-axis limits: force symmetric around the group's own nominal
    # value, rather than relying on matplotlib's plain autoscale (which
    # only looks symmetric when every plotted value happens to fall exactly
    # on that nominal by coincidence). The nominal isn't always 1.0 -- e.g.
    # "G4 ..." categories use a fractional convention centered at 1.0, but
    # "Multisigma Flux Systematics" is centered at 0.0 (unit-sigma priors).
    # Read it from the data itself instead of assuming either one.
    center = np.mean(prefit_values)
    max_dev = max(
        np.max(np.abs(prefit_values - center) + prefit_errors),
        np.max(np.abs(postfit_values - center) + postfit_errors),
    )
    half_width = 1.1 * max_dev  # matches matplotlib's default 5% margin
    ax.set_xlim(center - half_width, center + half_width)

    # Set tick parameters
    ax.tick_params(axis='both', which='major',
                   labelsize=12,
                   size=8,
                   width=2,
                   direction='in')

    # Enable minor ticks
    ax.minorticks_on()
    ax.tick_params(axis='x', which='minor',
                   size=4,
                   width=1,
                   direction='in')
    ax.tick_params(axis='y', which='minor',
                   size=4,
                   width=1,
                   direction='in')

    # Add title if provided - place ABOVE the plot on the LEFT
    if title_line1:
        color = 'black' if 'mock' in title_line1.lower() else ('chocolate' if 'data' in title_line1.lower() else 'blue')
        ax.text(0.01, 1.01, title_line1,
                transform=ax.transAxes,
                fontsize=10, color=color,
                ha='left', va='bottom')

    # Force font family on tick labels
    for label in ax.get_xticklabels() + ax.get_yticklabels():
        label.set_fontfamily('sans-serif')

    # Grid
    ax.grid(True, alpha=1)

    ax.legend([prefit_bar, postfit_points],
              ['Pre-fit value', 'Post-fit value'],
              loc='lower right',
              bbox_to_anchor=(1.0, 1.01),
              fontsize=10,
              framealpha=0.9,
              ncol=2,
              columnspacing=1)

    return fig, ax


def _fit_constraints_hist_style(prefit_values, prefit_errors, postfit_values, postfit_errors,
                                labels, title_line1, subtitle, y_label, figsize, margins, row_height=None):
    """Parameter constraints plot in the design of the histogram plots (see plot_scatter)."""
    n_params = len(prefit_values)
    with plt.rc_context(_STYLE_RC):
        fig = plt.figure(figsize=figsize)
        try:
            fig.set_layout_engine('none')
        except AttributeError:
            fig.set_constrained_layout(False)
        W, H = figsize

        # Left margin: wide enough for the longest parameter name (8 pt text, drawn left of
        # the axes) plus the tick, and for the y label if there is one.
        renderer = fig.canvas.get_renderer()
        name_w_in = 0.0
        for lab in labels:
            t = fig.text(0, 0, lab, fontsize=8)
            name_w_in = max(name_w_in, t.get_window_extent(renderer).width / fig.dpi)
            t.remove()
        m_top, m_bottom = (0.55, 0.60) if margins is None else (margins[2], margins[3])
        if row_height:
            H = m_top + m_bottom + max(1.0, (n_params + 2) * row_height)
            fig.set_size_inches(W, H)
        # The y label is split into lines when it is longer than the axes are tall.
        n_ylines = 0
        if y_label:
            y_label, n_ylines = _wrap_axis_label(fig, y_label, 0.95 * (H - m_top - m_bottom))
        if margins is None:
            margins = (max(0.75, name_w_in + 0.2 + (0.05 + 0.21 * n_ylines if y_label else 0.0)),
                       0.30, m_top, m_bottom)
        m_left, m_right, m_top, m_bottom = margins
        ax = fig.add_axes([m_left / W, m_bottom / H,
                           1 - (m_left + m_right) / W, 1 - (m_top + m_bottom) / H])

        y_positions = np.arange(n_params) + 1.5
        prefit_bar = None
        for i in range(n_params):
            bar = ax.barh(y_positions[i], 2 * prefit_errors[i],
                          left=prefit_values[i] - prefit_errors[i], height=1,
                          color='salmon', alpha=0.6)
            if i == 0:
                prefit_bar = bar
        postfit_points = ax.errorbar(postfit_values, y_positions, xerr=postfit_errors,
                                     yerr=0.475, fmt='o', color='black', markersize=4,
                                     capsize=3, elinewidth=1, linewidth=0)

        if y_label:
            ax.set_ylabel(y_label, fontsize=12, weight='bold', labelpad=name_w_in * 72 + 6)
        ax.set_xlabel(r'$\mathbf{Parameter\ values}$ (a.u.)', fontsize=12)

        ax.set_ylim(n_params + 2, 0)
        ax.set_yticks(np.arange(n_params + 1))
        ax.set_yticklabels([])
        for i, lab in enumerate(labels):
            ax.text(-0.02, y_positions[i], lab, transform=ax.get_yaxis_transform(),
                    ha='right', va='center', fontsize=8)

        center = np.mean(prefit_values)
        max_dev = max(np.max(np.abs(prefit_values - center) + prefit_errors),
                      np.max(np.abs(postfit_values - center) + postfit_errors))
        half_width = 1.1 * max_dev
        ax.set_xlim(center - half_width, center + half_width)

        ax.grid(True)
        ax.set_axisbelow(True)
        ax.minorticks_on()
        ax.tick_params(axis='both', which='major', labelsize=12, size=8, width=2,
                       direction='in', top=True, right=True)
        ax.tick_params(axis='x', which='minor', direction='in', top=True)
        ax.tick_params(axis='y', which='minor', left=False, right=False)

        # Legend above the axes, top right (as before), as large as the header allows.
        legend = ax.legend([prefit_bar, postfit_points], ['Pre-fit value', 'Post-fit value'],
                           loc='lower right', bbox_to_anchor=(1.0, 1.01), fontsize=10,
                           ncol=2, columnspacing=1, borderaxespad=0.2, handlelength=1.6,
                           handler_map={ErrorbarContainer: _MarkerOnlyErrorbarHandler(
                               ms=4.5, cap=4, lw=1.0, xerr_size=0.6, yerr_size=0.45)})

        if title_line1:
            word = _header_word(title_line1)
            title = r'$\bf{ICARUS}$ ' + word + '\n' + (subtitle if subtitle else ' ')
            sub_artist = _mark_header(ax, title, fontsize=10, va='baseline')
            # The second line of the header must not run into the legend.
            if sub_artist is not None:
                try:
                    fs = sub_artist.get_fontsize()
                    while (fs > 8 and sub_artist.get_window_extent(renderer).x1 + 8
                           > legend.get_window_extent(renderer).x0):
                        fs -= 0.25
                        sub_artist.set_fontsize(fs)
                except Exception:
                    pass

    # The font is chosen at draw time: draw inside the histogram style (see plot_scatter).
    _draw = fig.draw

    def _draw_in_hist_style(renderer, *args, **kwargs):
        with plt.rc_context(_STYLE_RC):
            return _draw(renderer, *args, **kwargs)

    fig.draw = _draw_in_hist_style
    fig._hist_style = True
    return fig, ax
