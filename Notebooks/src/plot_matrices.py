import uproot
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.colors import TwoSlopeNorm
import re
try:
    from src.plot_gundam_stacked import _STYLE_RC, _mark_header, _header_word
    from src.plot_scatter import _wrap_axis_label
except ImportError:
    from plot_gundam_stacked import _STYLE_RC, _mark_header, _header_word
    from plot_scatter import _wrap_axis_label

plt.style.use(
    "/Users/rvizarreta/Library/CloudStorage/GoogleDrive-rvizarreta14@gmail.com"
    "/My Drive/🏛 PhD Repository/🚀 Research/🤖 Experiments&Projects/ICARUS"
    "/ICARUS_CC0pi_GUNDAM/gundam-icarus/style.mplstyle"
)

# Hardcoded mapping from raw token (e.g. 'var01') in GUNDAM bin labels
# to the human-readable detector-systematic label.
# Hardcoded mapping from raw token in GUNDAM bin labels to the
# human-readable label. Covers detector systematics (var01–var09),
# NuMI beam focusing dials, and hadron-production PCA components (HPC).
DETSYS_LABEL_MAP = {

    # PCA Components of Z Expansion # ────────────────────────────────────
    '#0_ZExpPCAWeighter_myreweighter_b1': 'ZExp_PCA_b1',
    '#1_ZExpPCAWeighter_myreweighter_b2': 'ZExp_PCA_b2',
    '#2_ZExpPCAWeighter_myreweighter_b3': 'ZExp_PCA_b3',
    '#3_ZExpPCAWeighter_myreweighter_b4': 'ZExp_PCA_b4',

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


# ─────────────────────────────────────────────────────────────────────────────
# Internal helpers
# ─────────────────────────────────────────────────────────────────────────────

def _extract_labels(hist, n_params):
    """Extract and clean parameter labels from a TH2D histogram axis."""
    labels = []
    try:
        axis = hist.axis("x")
        if hasattr(axis, "labels"):
            raw_labels = list(axis.labels())
        else:
            raw_labels = []
            for i in range(1, n_params + 1):
                try:
                    raw_labels.append(axis.label(i))
                except Exception:
                    raw_labels.append(f"Param {i}")

        for label in raw_labels:
            if "_multisigma_" in label:
                actual_name = label.split("_multisigma_")[-1]
            elif "hysyst_" in label:
                actual_name = re.sub(r'^#\d+_', '', label)
                actual_name = actual_name.split("hysyst_", 1)[-1]
            else:
                actual_name = label

            # Apply hardcoded detector-systematics remap if a known token
            # (var01..var09) is present. We do NOT use \b boundaries because
            # '_' is a regex word character, so '\bvar01\b' would not match
            # inside '#0_var01'. The (?!\d) lookahead prevents 'var01' from
            # accidentally matching 'var010' if the list is extended later.
            for token, pretty in DETSYS_LABEL_MAP.items():
                if re.search(rf'{re.escape(token)}(?!\d)', actual_name):
                    actual_name = pretty
                    break

            labels.append(actual_name)

    except Exception as e:
        print(f"Could not extract labels: {e}")
        labels = [f"Param {i + 1}" for i in range(n_params)]

    return labels


def _extract_raw_labels(hist, n_params):
    """
    Return the RAW (un-prettified) per-parameter axis labels exactly as
    GUNDAM wrote them, e.g.
        'Cross section Systematics/#4_GENIEReWeight_SBN_v1_multisigma_RPA_CCQE'
        'G4 Proton Fate (contained)/#0_eigen'

    Unlike _extract_labels, nothing is stripped or remapped here -- this is
    only used by the optional group_order reordering below, to recover
    which ParameterSet each parameter in the COMBINED matrix belongs to.
    """
    try:
        axis = hist.axis("x")
        if hasattr(axis, "labels"):
            return list(axis.labels())
        raw = []
        for i in range(1, n_params + 1):
            try:
                raw.append(axis.label(i))
            except Exception:
                raw.append(f"Param {i}")
        return raw
    except Exception as e:
        print(f"Could not extract raw labels: {e}")
        return [f"Param {i + 1}" for i in range(n_params)]


def _group_prefix(raw_label):
    """'Cross section Systematics/#4_...' -> 'Cross section Systematics'.

    A label with no '/' (as in the per-group errors/<Group>/matrices/...
    histograms) is returned unchanged.
    """
    return raw_label.split("/", 1)[0] if "/" in raw_label else raw_label


def _title_color(title_line1):
    """Replicate the title colour logic from plot_fit_constraints."""
    if title_line1 is None:
        return "blue"
    tl = title_line1.lower()
    if "mock" in tl:
        return "black"
    if "data" in tl:
        return "chocolate"
    return "blue"


def _apply_common_style(ax):
    """Apply the same tick / minor-tick style used in plot_fit_constraints."""
    ax.tick_params(
        axis="both", which="major",
        labelsize=8, size=8, width=2, direction="in",
    )
    ax.minorticks_on()
    ax.tick_params(axis="both", which="minor", size=4, width=1, direction="in")
    ax.grid(False)
    for lbl in ax.get_xticklabels() + ax.get_yticklabels():
        lbl.set_fontfamily("sans-serif")


GROUP_LABEL_FONTSIZE = 16.2     # group names of the all-parameters matrix (was 9 pt, shrunk to fit its band)


def _short_group(name):
    """Short band label for a ParameterSet name."""
    n = name
    for key, short in (('Template', 'Template'), ('BackgroundFit', 'Background'),
                       ('Cross section', 'Cross section'), ('Flux', 'Flux'),
                       ('Detector', 'Detector'), ('G4 Proton', 'G4 Proton'),
                       ('G4 Piplus', 'G4 Pi+'), ('G4 Piminus', 'G4 Pi-')):
        if key in n:
            return short
    return re.sub(r';\d+$', '', n).replace('Multisigma ', '').replace(' Systematics', '')


def _matrix_hist_style(matrix, labels, norm, cmap, cb_label, cb_ticks, label_name, title_line1,
                       subtitle, figsize, annotate, annotate_threshold, group_sorted,
                       show_group_boundaries, bin_range):
    """One matrix in the design of the histogram plots. Margins are fixed, in inches, and the
    figure is cut to the size of its content: a square matrix of side 'side', the colour bar
    next to it, and the tick labels, y label and header around it."""
    n = matrix.shape[0]
    W0, H0 = figsize
    fs = 10 if n <= 8 else 9 if n <= 15 else 8 if n <= 30 else 7
    with plt.rc_context(_STYLE_RC):
        fig = plt.figure(figsize=(W0, H0))
        try:
            fig.set_layout_engine('none')
        except AttributeError:
            fig.set_constrained_layout(False)
        renderer = fig.canvas.get_renderer()
        dpi = fig.dpi

        def _text_w_in(txt, size, weight='normal'):
            t = fig.text(0, 0, txt, fontsize=size, weight=weight)
            w = t.get_window_extent(renderer).width / dpi
            t.remove()
            return w

        lab_w = max(_text_w_in(l, fs) for l in labels)
        m_top, pad = 0.53, 0.08
        cb_w, cb_gap, cb_right = 0.20, 0.15, 0.95     # colour bar, its gap, tick labels + title
        lab_h = 0.0
        ylabel = label_name
        n_ylines = 1
        m_left = lab_w + pad + (0.30 if label_name else 0.05)
        m_bottom = lab_w + pad + (0.30 if label_name else 0.05)
        m_right = cb_gap + cb_w + cb_right
        # Group names (all-parameters matrix): a coloured band with the name of each ParameterSet
        # along the left and the bottom of the matrix, outside the tick labels.
        band_w = 0.34 if (show_group_boundaries and group_sorted is not None) else 0.0
        spans, rows_of, centers, n_rows, row_h = [], [], [], 0, 0.0
        if band_w:
            offset0 = bin_range[0] if bin_range is not None else 0
            start = 0
            for k in range(1, n + 1):
                if k == n or group_sorted[offset0 + k] != group_sorted[offset0 + k - 1]:
                    spans.append((start, k, group_sorted[offset0 + start]))
                    start = k
            gfs = GROUP_LABEL_FONTSIZE
            row_h = gfs / 72.0 * 1.45                       # height of one line of 45 pt text, inches
            lens = [_text_w_in(_short_group(g), gfs, 'bold') + 0.25 for _, _, g in spans]  # + box padding
            # Names are written horizontally on the y axis and vertically on the x axis, so along
            # either axis a name takes `row_h` of room and, across, its text length. Names go in
            # rows outside the colour band; each takes the first row where it does not touch
            # the previous one. A row is as thick as its longest name.
            row_th = []
            side_est = min(W0 - m_left - m_right - band_w - 3 * max(lens), H0 - m_top - m_bottom - band_w - 3 * max(lens))
            for _ in range(4):
                unit = side_est / n
                occ = []                                   # occupied intervals (along the axis) of each row
                rows_of, centers, row_th = [0] * len(spans), [0.0] * len(spans), []
                # Longest names first, so a row is as thick as the first (longest) name in it and
                # the shorter ones that join it later add nothing.
                for gi in sorted(range(len(spans)), key=lambda q: -lens[q]):
                    i0, i1, g = spans[gi]; L = lens[gi]
                    c = (i0 + i1 - 1) / 2.0 * unit
                    c = min(max(c, row_h / 2), max(side_est - row_h / 2, row_h / 2))
                    centers[gi] = c / unit
                    lo, hi = c - row_h / 2, c + row_h / 2
                    r = 0
                    while r < len(occ) and any(lo < h_ + 0.05 and hi > l_ - 0.05 for l_, h_ in occ[r]):
                        r += 1
                    if r == len(occ):
                        occ.append([]); row_th.append(L)
                    occ[r].append((lo, hi))
                    rows_of[gi] = r
                last_end = occ
                n_rows = len(last_end)
                tot = sum(row_th)
                side_est = min(W0 - m_left - m_right - band_w - tot, H0 - m_top - m_bottom - band_w - tot)
        rows_w = sum(row_th) if band_w else 0.0
        m_left += band_w + rows_w
        m_bottom += band_w + rows_w
        side = min(W0 - m_left - m_right, H0 - m_top - m_bottom)
        if label_name:
            ylabel, n_ylines = _wrap_axis_label(fig, label_name, 0.95 * side)
            extra = 0.21 * (n_ylines - 1)
            m_left += extra
            side = min(W0 - m_left - m_right, H0 - m_top - m_bottom)
        W = m_left + side + m_right
        H = m_bottom + side + m_top
        fig.set_size_inches(W, H)

        ax = fig.add_axes([m_left / W, m_bottom / H, side / W, side / H])
        ax.set_facecolor('lightgray')
        im = ax.imshow(matrix, cmap=cmap, norm=norm, aspect='equal', origin='upper', alpha=0.85)
        pos = np.arange(n)
        ax.set_xticks(pos)
        ax.set_yticks(pos)
        ax.set_xticklabels(labels, rotation=90, fontsize=fs, ha='center')
        ax.set_yticklabels(labels, fontsize=fs)
        ax.tick_params(axis='both', which='major', size=4, width=1, direction='in',
                       top=True, right=True, pad=3)
        ax.tick_params(axis='both', which='minor', size=0)
        if label_name:
            ax.set_xlabel(ylabel.replace('\n', ' ') if n_ylines > 1 else ylabel,
                          fontsize=12, weight='bold', labelpad=6)
            ax.set_ylabel(ylabel, fontsize=12, weight='bold', labelpad=6)

        cax = fig.add_axes([(m_left + side + cb_gap) / W, m_bottom / H, cb_w / W, side / H])
        cbar = fig.colorbar(im, cax=cax)
        cbar.set_label(cb_label, fontsize=12, weight='bold')
        if cb_ticks is not None:
            cbar.set_ticks(cb_ticks)
        cbar.ax.tick_params(labelsize=10, direction='in', size=4, width=1)

        if annotate:
            for i in range(n):
                for j in range(n):
                    val = matrix[i, j]
                    if abs(val) >= annotate_threshold:
                        ax.text(j, i, f"{val:.2f}", ha='center', va='center', fontsize=5,
                                color='white' if abs(val) > 0.7 else 'black')

        if band_w:
            colors = plt.get_cmap('tab10')
            x_band0 = m_left - lab_w - pad - band_w
            y_band0 = m_bottom - lab_w - pad - band_w
            lb = fig.add_axes([x_band0 / W, m_bottom / H, band_w / W, side / H])
            bb = fig.add_axes([m_left / W, y_band0 / H, side / W, band_w / H])
            lb.set_xlim(0, 1); lb.set_ylim(n - 0.5, -0.5)
            bb.set_xlim(-0.5, n - 0.5); bb.set_ylim(0, 1)
            # Rows with the group names, outside the colour bands (row 0 next to the band).
            lr = fig.add_axes([(x_band0 - rows_w) / W, m_bottom / H, rows_w / W, side / H])
            br = fig.add_axes([m_left / W, (y_band0 - rows_w) / H, side / W, rows_w / H])
            rw = max(rows_w, 1e-6)
            lr.set_xlim(rw, 0); lr.set_ylim(n - 0.5, -0.5)
            br.set_xlim(-0.5, n - 0.5); br.set_ylim(rw, 0)
            for a_ in (lb, bb, lr, br):
                a_.axis('off')
            for gi, ((i0, i1, gname), r, cl) in enumerate(zip(spans, rows_of, centers)):
                col = colors(gi % 10)
                lb.add_patch(plt.Rectangle((0, i0 - 0.5), 1, i1 - i0, fc=col, ec='white', lw=1.0, alpha=0.55))
                bb.add_patch(plt.Rectangle((i0 - 0.5, 0), i1 - i0, 1, fc=col, ec='white', lw=1.0, alpha=0.55))
                short = _short_group(gname)
                c = cl                                   # label centre (data units), kept inside the matrix
                box = None                               # no background box behind the group names
                off = sum(row_th[:r]) + 0.03                  # inner edge of this row, inches from the colour band
                # y axis: horizontal names, right-aligned against the axis side of their row;
                # x axis: vertical names, top-aligned against the axis side of their row.
                lr.text(off, c, short, rotation=0, ha='right', va='center',
                        fontsize=GROUP_LABEL_FONTSIZE, weight='bold', bbox=box)
                br.text(c, off, short, rotation=90, ha='center', va='top',
                        fontsize=GROUP_LABEL_FONTSIZE, weight='bold', bbox=box)

        if show_group_boundaries and group_sorted is not None:
            offset = bin_range[0] if bin_range is not None else 0
            for k in range(1, len(group_sorted)):
                if group_sorted[k] != group_sorted[k - 1]:
                    p_ = k - offset - 0.5
                    if -0.5 < p_ < n - 0.5:
                        ax.axhline(p_, color='black', lw=1.2)
                        ax.axvline(p_, color='black', lw=1.2)

        # Header, same layout and spacing as the other plots: _mark_header positions text in data
        # units of an axes, so it is drawn on a transparent helper axes whose top edge is the
        # top edge of the matrix and whose height (4 in) gives the same 0.1 in offset.
        if title_line1:
            word = _header_word(title_line1)
            title = r'$\bf{ICARUS}$ ' + word + '\n' + (subtitle if subtitle else ' ')
            hh, hw = 4.0, 4.5
            hax = fig.add_axes([m_left / W, (H - m_top - hh) / H, hw / W, hh / H], facecolor='none')
            hax.set_xlim(0, 1)
            hax.set_ylim(0, 1)
            hax.axis('off')
            sub_artist = _mark_header(hax, title, fontsize=10, va='baseline')
            if sub_artist is not None:
                try:
                    fs_h = sub_artist.get_fontsize()
                    right_edge = (m_left + side) * dpi
                    while (fs_h > 7 and sub_artist.get_window_extent(renderer).x1 > right_edge):
                        fs_h -= 0.25
                        sub_artist.set_fontsize(fs_h)
                except Exception:
                    pass

    _draw = fig.draw

    def _draw_in_hist_style(renderer, *args, **kwargs):
        with plt.rc_context(_STYLE_RC):
            return _draw(renderer, *args, **kwargs)

    fig.draw = _draw_in_hist_style
    fig._hist_style = True
    return fig, ax


# ─────────────────────────────────────────────────────────────────────────────
# Main function
# ─────────────────────────────────────────────────────────────────────────────

def plot_both_matrices(
    filename,
    cov_path,
    corr_path,
    bin_range=None,
    title_line1=None,
    figsize=(14, 24),
    cmap="RdBu_r",
    label_name=None,
    annotate=False,
    annotate_threshold=0.3,
    group_order=None,
    show_group_boundaries=False,
    subtitle='__default__',
    hist_style=True,
    tick_labels=None,
):
    """
    Plot the covariance and correlation matrices stacked vertically.

    Parameters
    ----------
    filename : str
        Path to the ROOT file.
    cov_path : str
        Path to the covariance TH2D inside the ROOT file.
        E.g. "FitterEngine/postFit/Hesse/errors/Cross Section Systematics/matrices/Covariance_TH2D;1"
        or   "FitterEngine/postFit/Hesse/hessian/postfitCovariance_TH2D;1"
    corr_path : str
        Path to the correlation TH2D inside the ROOT file.
        E.g. "FitterEngine/postFit/Hesse/errors/Cross Section Systematics/matrices/Correlation_TH2D;1"
        or   "FitterEngine/postFit/Hesse/hessian/postfitCorrelation_TH2D;1"
    bin_range : tuple of int, optional
        (start, stop) indices — Python slice convention, stop is exclusive.
        E.g. (0, 12) plots only the first 12 bins (selection sample).
        E.g. (12, 24) plots the sideband bins.
        If None, all bins are plotted.
    title_line1 : str, optional
        Title text (e.g., "ICARUS · NuMI Asimov").
    figsize : tuple, optional
        Total figure size (width, height). Height is shared between both panels.
    cmap : str, optional
        Matplotlib colormap for both panels. 'RdBu_r' keeps zero = white.
    annotate : bool, optional
        If True, print the correlation value inside each cell whose |rho|
        exceeds annotate_threshold. Recommended only for small submatrices.
    annotate_threshold : float, optional
        Only cells with |rho| >= this value get a text annotation.
    group_order : list of str, optional
        Only meaningful for the COMBINED (all-ParameterSet) matrix, i.e.
        cov_path/corr_path pointing at
        "FitterEngine/postFit/Hesse/hessian/postfit{Covariance,Correlation}_TH2D".
        Each parameter's owning ParameterSet is recovered from the raw axis
        label's 'Group/param' prefix. Rows/columns are then permuted so
        that groups appear in this order, preserving each group's original
        internal parameter order (e.g. used to move BackgroundFit to the
        end, after the G4 groups). Purely a reordering -- no boundary
        lines or group labels are drawn; the plot otherwise looks exactly
        like the ungrouped matrix. Every group actually present in the
        matrix must appear in group_order, or a ValueError is raised
        (rather than silently dropping/misplacing parameters). No-op for
        a per-group matrix (there is only one group to begin with).

    subtitle : str, optional
        Second line of the header (hist_style). Default: 'nu_mu CC0pi | <group>', the group
        taken from the path ('Multisigma ' dropped; 'All Parameters' for the hessian matrices),
        followed by ' | Covariance' / ' | Correlation'. Pass None / '' for a blank line.
    hist_style : bool, optional
        Format of the histogram plots (fonts, fixed margins, header with the DATA box, bold
        colour bar label). The figure is sized to its content: figsize gives the largest
        width and height it may take. Set False for the old format.
    tick_labels : list of str, optional
        Labels for the rows/columns, one per bin of the full matrix (before bin_range).
        Default None: labels taken from the TH2D axis.

    Returns
    -------
    (fig_cov, ax_cov), (fig_corr, ax_corr) : two (figure, axis) tuples,
        one for the covariance matrix and one for the correlation matrix.
    """
    file = uproot.open(filename)

    cov_hist  = file[cov_path]
    corr_hist = file[corr_path]

    cov_full  = cov_hist.values()
    corr_full = corr_hist.values()
    n_full    = cov_full.shape[0]
    print(f"Full matrix size: {n_full}×{n_full}")

    labels_full = _extract_labels(cov_hist, n_full)
    if tick_labels is not None:
        if len(tick_labels) != n_full:
            raise ValueError(f"tick_labels has {len(tick_labels)} entries; the matrix has {n_full} bins.")
        labels_full = list(tick_labels)

    # ── Optional reordering by ParameterSet group (no visual grouping,
    #    just a permutation of rows/columns) ────────────────────────────────
    group_sorted = None
    if group_order is not None:
        raw_labels_full = _extract_raw_labels(cov_hist, n_full)
        group_full = [_group_prefix(rl) for rl in raw_labels_full]
        order_index = {name: i for i, name in enumerate(group_order)}
        present = set(group_full)
        missing = sorted(present - set(group_order))
        if missing:
            raise ValueError(
                f"group_order does not list every ParameterSet group present "
                f"in this matrix. Missing: {missing}. Add them to group_order, "
                f"or pass group_order=None to leave the matrix in its native "
                f"(GUNDAM parameter-index) order."
            )
        # Stable sort: within a group, parameters keep their original order.
        perm = sorted(range(n_full), key=lambda i: (order_index[group_full[i]], i))
        cov_full    = cov_full[np.ix_(perm, perm)]
        corr_full   = corr_full[np.ix_(perm, perm)]
        labels_full = [labels_full[i] for i in perm]
        group_sorted = [group_full[i] for i in perm]

    # ── Apply bin range slice ─────────────────────────────────────────────────
    if bin_range is not None:
        start, stop = bin_range
        if stop > n_full:
            raise ValueError(
                f"bin_range stop ({stop}) exceeds matrix size ({n_full})."
            )
        cov_matrix  = cov_full[start:stop, start:stop]
        corr_matrix = corr_full[start:stop, start:stop]
        labels      = labels_full[start:stop]
        n           = stop - start
        print(f"Plotting bin range [{start}, {stop}) → {n}×{n} submatrix")
    else:
        cov_matrix  = cov_full
        corr_matrix = corr_full
        labels      = labels_full
        n           = n_full

    tick_pos = np.arange(n)

    if hist_style:
        if subtitle == '__default__':
            m = re.search(r'/errors/([^/]+)/', cov_path)
            group = re.sub(r';\d+$', '', m.group(1)).replace('Multisigma ', '') if m else 'All Parameters'
            subtitle = r'$\nu_\mu$CC0$\pi$ | ' + group
        base = subtitle if subtitle else None
        out = []
        for mat, norm, cb_label, cb_ticks, word, ann in (
                (cov_matrix, TwoSlopeNorm(vmin=-np.max(np.abs(cov_matrix)), vcenter=0.0,
                                          vmax=np.max(np.abs(cov_matrix))),
                 r'$\mathbf{Covariance}$', None, 'Covariance', False),
                (corr_matrix, TwoSlopeNorm(vmin=-1.0, vcenter=0.0, vmax=1.0),
                 r'$\mathbf{Correlation\ coefficient}\ \rho_{ij}$',
                 [-1.0, -0.5, 0.0, 0.5, 1.0], 'Correlation', annotate)):
            sub = (base + ' | ' + word) if base else None
            out.append(_matrix_hist_style(mat, labels, norm, cmap, cb_label, cb_ticks, label_name,
                                          title_line1, sub, figsize, ann, annotate_threshold,
                                          group_sorted, show_group_boundaries, bin_range))
        return out[0], out[1]

    fig_cov,  ax_cov  = plt.subplots(1, 1, figsize=figsize,
                                          constrained_layout=True)
    fig_corr, ax_corr = plt.subplots(1, 1, figsize=figsize,
                                          constrained_layout=True)

    # ── Shared axis formatting helper ─────────────────────────────────────────
    def _format_axes(ax, label_name):
        ax.set_xticks(tick_pos)
        ax.set_yticks(tick_pos)
        ax.set_xticklabels(labels, rotation=90, fontsize=7, ha="center")
        ax.set_yticklabels(labels, fontsize=7)
        ax.set_xlabel(
            label_name, fontsize=12, labelpad=8
        )
        ax.set_ylabel(
            label_name, fontsize=12, labelpad=8
        )
        _apply_common_style(ax)

    # ── Covariance panel ──────────────────────────────────────────────────────
    vmax_cov = np.max(np.abs(cov_matrix))
    norm_cov = TwoSlopeNorm(vmin=-vmax_cov, vcenter=0.0, vmax=vmax_cov)
    ax_cov.set_facecolor("lightgray")
    im_cov = ax_cov.imshow(
        cov_matrix, cmap="RdBu_r", norm=norm_cov, aspect="equal", origin="upper",
        alpha=0.85
    )
    cbar_cov = fig_cov.colorbar(im_cov, ax=ax_cov, fraction=0.046, pad=0.04)
    cbar_cov.set_label(r"$\mathbf{Covariance}$", fontsize=11)
    cbar_cov.ax.tick_params(labelsize=9)
    _format_axes(ax_cov, label_name)

    # ── Correlation panel ─────────────────────────────────────────────────────
    norm_corr = TwoSlopeNorm(vmin=-1.0, vcenter=0.0, vmax=1.0)
    ax_corr.set_facecolor("lightgray")
    im_corr = ax_corr.imshow(
        corr_matrix, cmap=cmap, norm=norm_corr, aspect="equal", origin="upper",
        alpha=0.85
    )
    cbar_corr = fig_corr.colorbar(im_corr, ax=ax_corr, fraction=0.046, pad=0.04)
    cbar_corr.set_label(
        r"$\mathbf{Correlation\ coefficient}\ \rho_{ij}$", fontsize=11
    )
    cbar_corr.set_ticks([-1.0, -0.5, 0.0, 0.5, 1.0])
    cbar_corr.ax.tick_params(labelsize=9)

    if annotate:
        for i in range(n):
            for j in range(n):
                val = corr_matrix[i, j]
                if abs(val) >= annotate_threshold:
                    text_color = "white" if abs(val) > 0.7 else "black"
                    ax_corr.text(
                        j, i, f"{val:.2f}",
                        ha="center", va="center",
                        fontsize=5, color=text_color,
                    )

    _format_axes(ax_corr, label_name)

    # ── Optional lines between ParameterSet groups (needs group_order) ──────
    if show_group_boundaries:
        if group_sorted is None:
            print("show_group_boundaries ignored: it needs group_order.")
        else:
            offset = bin_range[0] if bin_range is not None else 0
            for k in range(1, len(group_sorted)):
                if group_sorted[k] != group_sorted[k - 1]:
                    pos = k - offset - 0.5
                    if -0.5 < pos < n - 0.5:
                        for ax in (ax_cov, ax_corr):
                            ax.axhline(pos, color="black", lw=0.8)
                            ax.axvline(pos, color="black", lw=0.8)

    # ── Title on both panels ─────────────────────────────────────────────────
    if title_line1:
        color = _title_color(title_line1)
        for ax in (ax_cov, ax_corr):
            ax.set_title(
                title_line1,
                fontsize=10,
                color=color,
                loc="left",
                pad=6,
            )

    return (fig_cov, ax_cov), (fig_corr, ax_corr)
