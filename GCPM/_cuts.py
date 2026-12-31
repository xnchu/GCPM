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

    certain    finite, r > 1.001, L <= 10. It uses both fits, and makes new
               ones if those kept are for another field line. gcpm_v24.for calls
               ne_iri_ps_trough up to L = tranhigh, which is at least
               1 / cos(69.9 deg)**2 + 2 = 10.47 (69.9 is the lowest value in PN).
    none       not finite, r < 0.999, or L >= 40. It neither uses nor replaces
               them. tranhigh is at most 1 / cos(80.2 deg)**2 + 2 = 36.5, and
               beyond it gcpm_v24.for calls only the polar cap model.
    uncertain  all others.

A division is allowed only between two certain points, with nothing or points of
the kind "none" between them, whose field lines, times or Kp clearly differ. The
second one then makes new fits, whatever came before it. The margins (0.001 in r,
L and MLT) are far above the rounding of real*4 in the Fortran.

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
        none = ~valid | (r < 1.0 - _MARGIN) | (al >= 40.0)
        certain = valid & (r > 1.0 + _MARGIN) & (al <= 10.0)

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
