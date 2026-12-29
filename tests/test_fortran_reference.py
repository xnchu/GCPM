"""
test_fortran_reference.py — compare electron densities with the output of the
test programs of the original GCPM v2.4 Fortran.

The reference is tests/data/gcpm_v24_fortran_output.csv: a sample of the output
files distributed with GCPM v2.4 (the header of the file says where each part
comes from). The four programs evaluate a radial line, a field line, the
equatorial plane and meridional planes for day 185 of 2002, 12:00 UT.

Exact agreement is not expected, for two reasons:

1. The reference was made with IRI-2007 and this package uses IRI-2026. That
   changes the ionosphere, most of all the height of the F2 peak at night, and
   with it the density along field lines, which GCPM ties to IRI at low altitude.
   The equatorial plane beyond L of about 2 does not depend on IRI.
2. The reference runs contain a defect of the original code that this package
   fixed in 0.2.0: the seasonal and solar cycle term of the inner plasmasphere,
   which depends on L, was calculated for the first point of a run and reused
   for all later ones. Both slice programs start at 10 R_E or beyond, where the
   term is zero, so their output lacks the term everywhere.

The tolerances below are set from the agreement measured when the tests were
written, with the IRI-2020 build (irisub.for 2020.34). They hold unchanged for
IRI-2026, because the densities are identical. They are wide enough for both
effects and narrow enough to catch a wrong IRI option: with the IRI-2020 default
topside instead of NeQuick, points off the equator were 160 to 17,000 times the
reference.
"""
import os

import numpy as np
import pytest

REFERENCE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                              'data', 'gcpm_v24_fortran_output.csv')
TIME = '2002-07-04T12:00'  # day 185 of 2002, 12:00 UT


@pytest.fixture(scope='module')
def reference():
    """The reference points and this package's electron density at them, by program."""
    from GCPM import gcpm_v24
    table = np.genfromtxt(REFERENCE_FILE, delimiter=',', comments='#', encoding='ascii',
                          dtype=[('program', 'U12'), ('r', 'f8'), ('amlt', 'f8'),
                                 ('alatr', 'f8'), ('kp', 'f8'), ('ne', 'f8')])
    ne, _, _, _ = gcpm_v24.native(table['r'], table['amlt'], table['alatr'], TIME, table['kp'])
    assert np.all(np.isfinite(ne)) and np.all(ne > 0)
    return {program: (table[table['program'] == program], ne[table['program'] == program])
            for program in np.unique(table['program'])}


def _within(ratio, tolerance):
    """Fraction of the ratios that are within the relative tolerance of 1."""
    return np.mean(np.abs(ratio - 1.0) < tolerance)


def test_reference_file_is_complete(reference):
    assert {program: len(points) for program, (points, _) in reference.items()} == {
        'radial': 50, 'fieldaligned': 50, 'equatorial': 436, 'meridional': 400}


def test_equatorial_plane_matches_fortran_output(reference):
    # Kp 0.7, all local times, r from 1.4 to 14.1 R_E
    points, ne = reference['equatorial']
    ratio = ne / points['ne']
    r = points['r']

    # Beyond 6 R_E the term the reference lacks is below 2.5%: measured 0.933 to 1.040
    np.testing.assert_allclose(ratio[r > 6], 1.0, rtol=0.08)
    assert _within(ratio[r > 6], 0.01) > 0.95  # measured 0.99

    # Closer in, the reference lacks the seasonal and solar cycle term of the inner
    # plasmasphere (see the module docstring). This is the term as in ne_inner_ps.
    doy, rz12 = 185, 104.5  # Rz12 from ig_rz.dat, between 106.2 for June and 102.7 for July 2002
    phase = np.pi * (doy + 9.0) / 365.0
    factor = 10 ** ((0.15 * (np.cos(2 * phase) - 0.5 * np.cos(4 * phase))
                     + 0.00127 * rz12 - 0.0635) * np.exp(-(r - 2.0) / 1.5))
    assert np.all(factor[r < 2.5] < 0.76)  # the term matters here: a factor of 0.61 to 0.75

    # Well inside the plasmapause the two differ by this factor: measured 0.999 to 1.024.
    inner = (r >= 2.0) & (r <= 3.2)
    assert inner.sum() == 28
    np.testing.assert_allclose(ratio[inner], factor[inner], rtol=0.035)
    # Below 2 R_E the density also depends on IRI: measured 0.998 to 1.097 of the factor.
    np.testing.assert_allclose(ratio[r < 2.0], factor[r < 2.0], rtol=0.13)
    # Towards the plasmapause the plasmasphere gives way to the trough, which does not
    # have the term, so the ratio lies between the factor and 1.
    outer = (r > 3.2) & (r <= 6)
    assert np.all((ratio[outer] > 0.98 * factor[outer]) & (ratio[outer] < 1.02)), ratio[outer]


def test_radial_line_matches_fortran_output(reference):
    # Kp 4, latitude 45 degrees, MLT 16, from 70 km altitude to 9.8 R_E
    points, ne = reference['radial']
    ratio = ne / points['ne']
    # measured: 49 of 50 points within 9%, the one at the plasmapause (L 4.5) at 1.44,
    # where the reference used the seasonal term of L 2, the first point of its run
    assert _within(ratio, 0.10) >= 0.9
    assert np.all((ratio > 0.6) & (ratio < 1.6)), ratio


def test_field_line_matches_fortran_output(reference):
    # Kp 0.7, MLT 23.74, L 1.107: 90 to 680 km altitude, the night-side ionosphere,
    # where the densities come from IRI. Measured: median 0.93, 90% within 25%,
    # extremes 0.33 and 2.7 near the bottom of the F layer.
    points, ne = reference['fieldaligned']
    ratio = ne / points['ne']
    assert 0.85 < np.median(ratio) < 1.15
    assert _within(ratio, 0.25) >= 0.8
    assert np.all((ratio > 0.25) & (ratio < 4.0)), ratio


def test_meridional_planes_match_fortran_output(reference):
    # Kp 1, eight local times, r from 1.4 to 12.7 R_E off the equator.
    # Measured: median 0.97, 89% within 25%, extremes 0.44 and 2.9.
    points, ne = reference['meridional']
    ratio = ne / points['ne']
    assert 0.9 < np.median(ratio) < 1.1
    assert _within(ratio, 0.25) >= 0.8
    assert np.all((ratio > 0.25) & (ratio < 4.0)), ratio
    # day side, where IRI-2020 and IRI-2007 differ less: measured median 0.97, extremes 0.52 and 1.53
    day = (points['amlt'] >= 6) & (points['amlt'] < 18)
    assert np.all((ratio[day] > 0.4) & (ratio[day] < 2.0)), ratio[day]
