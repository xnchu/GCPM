"""
_cuts.py — where a list of points can be divided without changing a density
Author: Xiangning Chu (chuxiangning_at_gmail.com)

A density can depend on the points before it. Two routines keep the fit of an
earlier point and use it again for a point on the same field line:

    ne_iri_ps_trough     (iri_ps_bridge)     same MLT, Kp, time and hemisphere,
                                             and L equal to within 1e-5
    ne_iri_ps_trough_eq  (iri_ps_eq_bridge)  same MLT, Kp and time, L to within 1e-5

The fit depends a little on the altitude of the point that it was made for, so a
point that follows another one of its field line differs, by up to some tenths
of a percent, from the same point calculated on its own. This belongs to the
model. For the same densities as in one process, the points must be divided
where the second part does not use a fit of the first.

Every point is of one of three kinds:

    certain    finite, r > 1.001, L <= tranhigh - 0.05. It uses both fits, and
               makes new ones if those kept are for another field line.
    none       not finite, r < 0.999, or L >= tranhigh + 0.05. It neither uses
               nor replaces them.
    uncertain  all others.

tranhigh, 10.5 to 36.5, is the L up to which gcpm_v24.for calls ne_iri_ps_trough;
beyond it there is only the polar cap model. It depends on MLT and Kp, see
_tranhigh. The margin of 0.05 is for the rounding: the MLT and L calculated here
in float64 differ from the real*4 values in the C code and the Fortran. tranhigh
changes by at most 8.0 per hour of MLT (and 9.0 per unit of Kp, which is the same
number here and there), so an error of 1e-5 h in MLT moves it by less than 1e-4.
The real*4 rounding of L and of tranhigh itself is below 1e-3.

A division is allowed only between two certain points, with nothing or points of
the kind "none" between them, whose field lines, times or Kp clearly differ. The
second one then makes new fits, whatever came before it. The margins (0.001 in r,
L and MLT) are also far above the rounding of real*4.

The part after the division must not find fits for its own field line that its
process kept from other work. So a point on the opposite side of the Earth
(warm_up) is calculated before it.

Nothing else that the Fortran keeps between calls changes a density: it is kept
for equal arguments only and depends on nothing else (the auroral edge in
gcpm_v24, a8 and a9 in pp_profile, the angles in sm_to_geo, the time of rz12 and
f107, the values for recent locations in iri_sm, the maps in iri_sub).
"""
from __future__ import annotations

from typing import List, Sequence, Tuple

import numpy as np

_MARGIN = 1.0e-3
_MARGIN_TRANHIGH = 0.05


# PN of gcpm_v24.for in tenths of a degree: the latitude of the poleward edge of the auroral zone.
# For each Kp from 0 to 9 four lines with the 72 values from 0 to 24 h MLT.
_PN = np.array("""
    736 738 740 742 746 748 750 751 753 754 755 756 755 752 751 749 748 747
    746 745 745 745 745 745 745 749 753 761 768 773 780 785 789 792 795 797
    799 800 801 802 802 802 802 801 801 800 798 797 794 793 791 789 786 783
    781 778 773 769 764 760 755 751 749 746 743 741 739 738 738 737 736 736
    729 730 732 734 737 739 741 744 746 748 750 751 752 753 754 754 754 753
    752 751 750 749 748 747 746 748 750 755 760 765 770 775 780 783 787 789
    790 791 792 792 792 791 790 789 788 787 785 782 780 778 776 774 772 770
    768 764 761 760 758 756 753 751 749 747 744 742 740 738 734 733 731 730
    723 722 723 726 728 730 732 736 739 741 743 748 750 752 753 754 755 754
    753 751 750 749 748 748 749 751 756 760 764 768 772 774 778 779 780 780
    780 779 778 777 776 775 774 772 770 769 768 767 765 764 763 762 761 761
    760 759 758 757 756 754 752 750 748 746 742 740 737 733 730 729 727 724
    728 729 730 732 734 736 738 740 742 744 746 748 749 749 750 750 750 750
    750 750 750 750 750 751 751 752 754 756 758 760 761 762 764 766 767 768
    769 770 770 770 769 768 766 764 762 761 760 759 758 757 756 755 755 755
    755 755 754 754 753 753 752 751 750 749 746 743 740 739 737 734 732 730
    736 738 740 741 742 744 746 747 748 749 750 751 752 752 752 751 750 749
    748 748 747 747 747 748 748 749 750 751 752 753 755 756 757 758 759 759
    760 760 760 760 760 759 758 757 756 755 753 752 751 750 750 749 749 749
    749 749 750 750 750 750 750 750 749 748 747 746 743 741 740 739 738 737
    742 743 744 746 747 748 749 750 751 752 753 754 755 754 752 751 750 748
    746 742 740 739 738 737 736 737 738 739 740 742 745 749 750 751 752 752
    752 752 751 751 750 750 750 749 748 748 747 747 747 747 747 747 747 747
    747 747 747 746 746 746 745 745 745 744 744 743 743 742 742 742 742 742
    750 751 752 753 754 755 756 756 757 757 758 758 758 757 755 753 750 748
    743 740 735 730 727 725 725 726 728 730 732 734 736 738 740 741 742 742
    742 742 742 742 742 742 742 742 742 741 741 741 741 740 740 740 740 740
    740 740 740 740 740 740 740 740 741 742 743 745 746 747 748 749 750 750
    755 755 755 755 755 755 755 754 754 753 752 751 750 750 749 748 747 744
    740 735 730 725 720 717 715 716 718 719 720 722 725 727 728 730 731 732
    733 734 736 736 737 737 737 737 737 738 738 738 738 738 738 738 737 737
    736 736 735 735 735 736 738 739 740 741 743 746 748 749 750 751 753 754
    760 759 758 757 756 755 754 752 750 749 748 745 743 740 736 731 729 724
    720 716 711 708 704 700 700 699 699 700 702 704 708 710 713 718 720 723
    727 730 731 732 734 737 738 738 737 735 732 730 728 726 724 722 721 721
    721 722 723 725 728 729 731 736 740 743 747 750 752 754 758 759 760 760
    760 759 758 757 756 755 754 752 750 749 748 745 743 740 736 731 729 724
    720 716 711 708 704 700 700 699 699 700 702 704 708 710 713 718 720 723
    727 730 731 732 734 737 738 738 737 735 732 730 728 726 724 722 721 721
    721 722 723 725 728 729 731 736 740 743 747 750 752 754 758 759 760 760
""".split(), dtype="float64").reshape(10, 72) / 10.0


def _tranhigh(mlt: np.ndarray, kp: np.ndarray) -> np.ndarray:
    """
    The highest L at which gcpm_v24.for calls ne_iri_ps_trough, for MLT from 0 to 24 h.

    Kp must be the float32 that the Fortran gets: just below a whole number,
    kp + 1 is rounded up to the next row of PN while the fraction stays near 1.
    """
    b = mlt * 3.0 + 1.0
    i = b.astype("int64")
    d_mlt = b - i
    i = np.where(i > 72, 1, i)
    j = np.where(i + 1 > 72, 1, i + 1)
    k = np.minimum((kp + np.float32(1.0)).astype("int64"), 10)
    m = np.minimum(k + 1, 10)
    d_kp = kp.astype("float64") - np.trunc(kp)
    lat1 = (_PN[k - 1, j - 1] - _PN[k - 1, i - 1]) * d_mlt + _PN[k - 1, i - 1]
    lat2 = (_PN[m - 1, j - 1] - _PN[m - 1, i - 1]) * d_mlt + _PN[m - 1, i - 1]
    return 1.0 / np.cos(((lat2 - lat1) * d_kp + lat1) * 0.01745329)**2 + 2.0


def _field_lines(inputs: Sequence[np.ndarray], native: bool) -> Tuple[np.ndarray, ...]:
    """r, MLT, L, and whether the C code hands the point to the Fortran, see gcpm_core.c."""
    a, b, c = (v.astype("float64") for v in inputs[:3])
    if native:
        r, mlt = a, b
        cos2 = np.cos(c)**2
    else:
        rho2 = a * a + b * b
        r2 = rho2 + c * c
        r = np.sqrt(r2)
        mlt = np.arctan2(-b, -a) * (12.0 / np.pi)
        mlt[mlt < 0.0] += 24.0
        cos2 = rho2 / r2
    valid = np.isfinite(r) & np.isfinite(cos2) & (mlt >= 0.0) & (mlt <= 24.0)
    return r, mlt, r / np.maximum(cos2, 1.0e-5), valid


def divide(
    inputs: Sequence[np.ndarray], native: bool, parts: int
) -> Tuple[List[int], List[np.ndarray]]:
    """
    Choose the allowed divisions closest to the middles of this many equal parts.

    Parameters
    ----------
    inputs : the seven 1-D arrays from _prepare_inputs
    native : whether the first three are r, MLT and latitude, not x, y and z
    parts : number of equal parts, and so the highest number of divisions

    Returns
    -------
    cuts : list of int
        Increasing. A piece starts at each of them. Empty if there is no allowed division.
    warm_up : list of numpy.ndarray
        For each of the cuts a point in native coordinates, in the order of the
        inputs, to be calculated before the piece that starts there.
    """
    with np.errstate(all="ignore"):
        r, mlt, al, valid = _field_lines(inputs, native)
        tranhigh = _tranhigh(np.where(valid, mlt, 0.0), inputs[6])
        none = ~valid | (r < 1.0 - _MARGIN) | (al >= tranhigh + _MARGIN_TRANHIGH)
        certain = valid & (r > 1.0 + _MARGIN) & (al <= tranhigh - _MARGIN_TRANHIGH)

    # pairs of points with nothing or only "none" between them
    touching = np.flatnonzero(~none)
    touching = touching[:-1], touching[1:]
    both = certain[touching[0]] & certain[touching[1]]
    a, b = touching[0][both], touching[1][both]
    d_mlt = np.abs(mlt[a] - mlt[b])
    differ = (np.minimum(d_mlt, 24.0 - d_mlt) > _MARGIN) | (np.abs(al[a] - al[b]) > _MARGIN)
    for key in inputs[3:]:  # year, day, time of day, Kp
        differ |= key[a] != key[b]
    low, high = a[differ] + 1, b[differ]  # every division from low to high is allowed
    if low.size == 0:
        return [], []

    # nearest to each wanted place: in or after it, or the end of the interval before
    n = r.size
    wanted = ((np.arange(parts) + 0.5) * n / parts).astype(low.dtype)
    after = np.searchsorted(high, wanted)
    before = np.maximum(after - 1, 0)
    after = np.minimum(after, low.size - 1)
    cut_after = np.clip(wanted, low[after], high[after])
    cut_before = np.clip(wanted, low[before], high[before])
    use_before = np.abs(cut_before - wanted) < np.abs(cut_after - wanted)
    cuts, index = np.unique(np.where(use_before, cut_before, cut_after), return_index=True)
    first = high[np.where(use_before, before, after)[index]]  # first certain point of each piece

    warm_up = [np.full(cuts.size, 2.0, dtype="float32"),
               ((mlt[first] + 12.0) % 24.0).astype("float32"),
               np.full(cuts.size, 0.3, dtype="float32"),
               *(key[first] for key in inputs[3:])]
    return cuts.tolist(), warm_up
