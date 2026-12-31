"""
test_gcpm.py — pytest suite for GCPM package
Author: Xiangning Chu (chuxiangning_at_gmail.com)
"""
import calendar
import datetime
import importlib.util
import os
import platform
import subprocess
import sys
import warnings

import numpy as np
import pytest

TIME = np.datetime64('2015-06-01T12:00')
KP   = 1.0

PACKAGE_DIR = os.path.abspath(importlib.util.find_spec('GCPM').submodule_search_locations[0])
IRI_DIR = os.path.join(PACKAGE_DIR, '_native', 'iri-2026')


def _read_index_files():
    """
    Records of the shipped IRI index files, read here without the package.

    Returns (first month, last month) of ig_rz.dat as (year, month), its IG12
    and Rz12 values, and the lines of apf107.dat.
    """
    with open(os.path.join(IRI_DIR, 'ig_rz.dat')) as f:
        lines = [line for line in f.read().splitlines() if line.strip()]
    m0, y0, m1, y1 = (int(v) for v in lines[1].split(',')[:4])
    values = [float(v) for line in lines[2:] for v in line.split(',') if v.strip()]
    with open(os.path.join(IRI_DIR, 'apf107.dat')) as f:
        records = f.read().splitlines()
    return ((y0, m0), (y1, m1)), values, records


def _record_date(record):
    """Date of an apf107.dat record (two-digit year, the file starts in 1958)."""
    yy, month, day = int(record[0:3]), int(record[3:6]), int(record[6:9])
    return datetime.date(yy + (1900 if yy >= 58 else 2000), month, day)


# The dates the package must report for the shipped files. They change when the
# files are refreshed, so the tests take them from the files.
_months, _, _records = _read_index_files()
FIRST_DAY = datetime.date(*_months[0], 1)
LAST_DAY = datetime.date(*_months[1], calendar.monthrange(*_months[1])[1])
LAST_MEASURED = _record_date(_records[-1])
SUPPORTED_RANGE = f"{FIRST_DAY} to {LAST_DAY}"


def _days_after(date, days):
    return str(date + datetime.timedelta(days=days))


def test_import():
    import GCPM
    assert hasattr(GCPM, '__version__')


def test_library_loads():
    from GCPM._loader import _lib_gcpm_v24, _lib_gcpm_v24_native
    assert _lib_gcpm_v24 is not None
    assert _lib_gcpm_v24_native is not None


def test_scalar_input():
    from GCPM import gcpm_v24
    ne, nH, nHe, nO = gcpm_v24(3.0, 0.0, 0.0, TIME, kp=KP)
    assert ne.shape == (1,)
    assert ne.dtype == np.float32
    assert float(ne[0]) > 0
    assert np.isfinite(ne[0])


def test_array_input_shape():
    from GCPM import gcpm_v24
    x = np.array([2.0, 3.0, 4.0, 5.0, 6.0], dtype='float32')
    ne, nH, nHe, nO = gcpm_v24(x, 0*x, 0*x, TIME, kp=KP)
    assert ne.shape == (5,)


def test_radial_decrease():
    from GCPM import gcpm_v24
    ne2, *_ = gcpm_v24(2.0, 0.0, 0.0, TIME, kp=KP)
    ne6, *_ = gcpm_v24(6.0, 0.0, 0.0, TIME, kp=KP)
    assert float(ne2[0]) > float(ne6[0])


def test_quasi_neutrality():
    from GCPM import gcpm_v24
    ne, nH, nHe, nO = gcpm_v24(3.0, 0.0, 0.0, TIME, kp=KP)
    total_ions = float(nH[0]) + float(nHe[0]) + float(nO[0])
    assert abs(float(ne[0]) - total_ions) / float(ne[0]) < 0.05


def test_kp_dependence():
    from GCPM import gcpm_v24
    ne_low, *_ = gcpm_v24(5.0, 0.0, 0.0, TIME, kp=1.0)
    ne_high,*_ = gcpm_v24(5.0, 0.0, 0.0, TIME, kp=6.0)
    assert float(ne_low[0]) >= float(ne_high[0])


def test_physical_range():
    from GCPM import gcpm_v24
    ne, *_ = gcpm_v24(3.0, 0.0, 0.0, TIME, kp=KP)
    assert 10.0 <= float(ne[0]) <= 10000.0


def test_post_2010_data():
    from GCPM import gcpm_v24
    ne, *_ = gcpm_v24(3.0, 0.0, 0.0, '2022-06-01T12:00', kp=KP)
    assert np.isfinite(ne[0]) and float(ne[0]) > 0


def test_native_interface():
    from GCPM import gcpm_v24

    # x=3, y=0, z=0 in SM → r=3, amlt=12 (noon), alatr=0
    ne_sm, *_ = gcpm_v24(3.0, 0.0, 0.0, TIME, kp=KP)
    ne_nat, *_ = gcpm_v24.native(3.0, 12.0, 0.0, TIME, kp=KP)
    # Should agree within 1%
    assert abs(float(ne_sm[0]) - float(ne_nat[0])) / float(ne_sm[0]) < 0.01


def test_invalid_date_raises():
    from GCPM import gcpm_v24
    with pytest.raises(ValueError, match="outside the supported range"):
        gcpm_v24(3.0, 0.0, 0.0, '1944-06-01T12:00')


def test_invalid_kp_raises():
    from GCPM import gcpm_v24
    with pytest.raises(ValueError, match="Kp must be"):
        gcpm_v24(3.0, 0.0, 0.0, TIME, kp=15.0)


def test_invalid_time_type_raises():
    from GCPM import gcpm_v24
    with pytest.raises(TypeError, match="time must be"):
        gcpm_v24(3.0, 0.0, 0.0, 20150601)


def test_string_time_input():
    from GCPM import gcpm_v24
    ne, *_ = gcpm_v24(3.0, 0.0, 0.0, '2015-06-01T12:00', kp=KP)
    assert float(ne[0]) > 0


def test_datetime_input():
    import datetime
    from GCPM import gcpm_v24
    t = datetime.datetime(2015, 6, 1, 12, 0)
    ne, *_ = gcpm_v24(3.0, 0.0, 0.0, t, kp=KP)
    assert float(ne[0]) > 0


def test_inside_earth_warns():
    from GCPM import gcpm_v24
    import warnings
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        gcpm_v24(0.5, 0.0, 0.0, TIME)
        assert any("inside Earth" in str(warning.message) for warning in w)


T0 = '2015-03-17T12:00'

# (r, mlt, lat_deg, time, kp) -> (ne, nH, nHe, nO). Each row was computed one point
# per fresh process, so the values do not contain any effect of an earlier evaluation.
# Rows without a remark are the values of the library as released in 0.1.0. Rows
# marked "NeQuick" were recomputed on 2026-12-29, after iri_sm.for was changed to
# select the NeQuick topside as the GCPM v2.4 distribution does: the IRI-2020 default
# topside used until then made the field-aligned bridge too shallow, and the 0.1.0
# values of these rows were higher by 0.3% to a factor of 25.
# All values were generated with the IRI-2020 build (irisub.for 2020.34). The IRI-2026
# build gives the same densities as that build to the last bit, checked on 2026-12-29
# (16,808 points in all regions, 11 dates, 0 values differing), so they are IRI-2026
# values as well.
PINNED = {
    'inner plasmasphere, noon':     ((2.0, 12, 0, T0, 2.0), (5307.956, 4901.953, 379.4613, 26.54219)),  # NeQuick
    'inner plasmasphere, midnight': ((2.5, 0, 0, T0, 2.0), (2012.648, 1883.518, 119.0668, 10.06331)),
    'inner plasmasphere, L=4':      ((4.0, 12, 0, T0, 2.0), (118.5045, 113.9884, 3.923571, 0.5925225)),
    'plasmapause, dusk':            ((5.0, 18, 0, T0, 2.0), (24.23172, 23.56959, 0.5409695, 0.1211586)),
    'trough, night':                ((6.0, 1, 0, T0, 5.0), (0.3164465, 0.310118, 0.004746218, 0.001582232)),
    'polar cap, north':             ((4.0, 12, 80, T0, 2.0), (2.981622, 2.966714, 0.0, 0.01490811)),  # NeQuick
    'polar cap, south':             ((3.0, 3, -80, T0, 4.0), (6.914639, 6.880065, 0.0, 0.03457323)),  # NeQuick
    'trough to cap transition':     ((2.0, 12, 72, T0, 2.0), (158.6089, 146.4824, 11.33334, 0.7931165)),  # NeQuick
    '300 km, equator':              ((1.047, 12, 0, T0, 2.0), (1533310., 40859.5, 0.0, 1492451.)),
    '600 km, night':                ((1.094, 22, 40, T0, 2.0), (126336.9, 54913.91, 1602.808, 69820.15)),  # NeQuick
    '800 km, south':                ((1.1256, 8, -50, T0, 2.0), (39385.0, 29971.79, 1523.396, 7889.823)),  # NeQuick
    'mid latitude, south':          ((2.0, 15, -35, T0, 2.0), (1000.389, 923.8693, 71.51694, 5.002398)),  # NeQuick
    'field line, night':            ((2.2, 23, 30, T0, 2.0), (1480.558, 1374.998, 98.15678, 7.403004)),  # NeQuick
    'solar minimum, south night':   ((1.8, 2, -40, '2009-01-10T03:00', 1.0),
                                     (828.058, 787.9211, 35.99508, 4.141834)),  # NeQuick
    'storm':                        ((4.0, 20, 0, '2003-10-30T03:00', 8.0),
                                     (1.743686, 1.576984, 0.157983, 0.00871843)),
}


def _native(r, mlt, lat_deg, time, kp):
    from GCPM import gcpm_v24
    return np.array(gcpm_v24.native(r, mlt, np.radians(lat_deg), time, kp=kp))


def _run_python(code, package_root=None, cwd=None):
    """
    Run code in a new interpreter, so that a crash cannot take pytest down.

    GCPM is the package that this process tests, which may be an installed one,
    or the one in package_root. The working directory comes first on the path of
    the new interpreter, so by default it is this directory, which has no GCPM.
    """
    env = dict(os.environ)
    root = package_root or os.path.dirname(PACKAGE_DIR)
    cwd = cwd or os.path.dirname(os.path.abspath(__file__))
    env['PYTHONPATH'] = os.pathsep.join([root, env.get('PYTHONPATH', '')])
    return subprocess.run([sys.executable, '-c', code], env=env, timeout=120, cwd=cwd,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)


def test_new_interpreter_imports_the_package_under_test(tmp_path, monkeypatch):
    import GCPM
    decoy = tmp_path / 'GCPM'
    decoy.mkdir()
    (decoy / '__init__.py').write_text('')
    monkeypatch.chdir(tmp_path)
    code = "import GCPM; print(GCPM.__file__)"
    for package_root, expected in ((None, GCPM.__file__), (str(tmp_path), decoy / '__init__.py')):
        result = _run_python(code, package_root=package_root)
        assert result.returncode == 0, result.stderr
        assert os.path.samefile(result.stdout.strip(), expected)


@pytest.mark.parametrize('version, found', [(None, 'no interface version'), (1, 'interface version 1')])
def test_library_from_other_sources_is_refused(version, found):
    # stands in for an old gcpm_v24.so: the same function names, None for 0.2.0 without a version
    result = _run_python(f"""
import ctypes
import numpy
version = {version}

class OldLibrary:
    def __init__(self, path):
        def called(*args):
            print('native code called')
        self.setlibpath = self.GCPM_v24 = self.GCPM_v24_native = called
        if version is not None:
            def gcpm_abi_version():
                return version
            self.gcpm_abi_version = gcpm_abi_version

ctypes.CDLL = OldLibrary
try:
    import GCPM
except ImportError as error:
    print(error)
""")
    assert result.returncode == 0 and 'SyntaxWarning' not in result.stderr, result.stderr
    assert 'native code called' not in result.stdout
    assert found in result.stdout and 'make -C' in result.stdout and 'pip install' in result.stdout


def test_storm_indices_at_the_start_of_the_index_file():
    # IRI's storm model needs the ap of the current 3 hours and the 12 before
    import ctypes as ct
    from GCPM import gcpm_v24
    from GCPM._loader import _lib
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        gcpm_v24(1.05, 0.0, 0.0, T0)  # IRI reads the file at the first evaluation
    ap = [int(record[i:i + 3]) for record in _records[:4] for i in range(9, 33, 3)]
    for day in range(1, 5):
        for hour in (0.0, 2.99, 3.0, 9.0, 11.99, 12.0, 15.0, 21.0, 23.99):
            iap = (ct.c_int * 13)()
            _lib.apf_(ct.byref(ct.c_int(day)), ct.byref(ct.c_float(hour)), iap)
            available = (day - 1) * 8 + int(hour // 3) + 1
            if available < 13:
                assert iap[0] == -5, (day, hour)
            else:
                assert list(iap) == ap[available - 13:available], (day, hour)


@pytest.mark.parametrize('seed', [None, 0, 1])
def test_pinned_values_in_any_order(seed):
    names = list(PINNED)
    if seed is not None:
        np.random.default_rng(seed).shuffle(names)
    for name in names:
        point, expected = PINNED[name]
        np.testing.assert_allclose(_native(*point)[:, 0], expected, rtol=1e-3, err_msg=name)


def test_radial_profile_is_order_independent():
    from GCPM import gcpm_v24
    r = np.arange(1.25, 8.1, 0.25)
    zero = np.zeros_like(r)

    def profile(order):
        # another time first, so that nothing cached for T0 is shared between orders
        gcpm_v24(3.0, 0.0, 0.0, '2015-03-18T12:00')
        out = np.empty((4, r.size))
        out[:, order] = gcpm_v24(r[order], zero, zero, T0, kp=2.0)
        return out

    forward = profile(np.arange(r.size))
    shuffled = np.random.default_rng(0).permutation(r.size)
    for order in (np.arange(r.size)[::-1], shuffled):
        np.testing.assert_allclose(profile(order), forward, rtol=1e-3)


@pytest.mark.parametrize('previous_x', [1.3, 9.0])
def test_previous_call_at_other_l_has_no_effect(previous_x):
    from GCPM import gcpm_v24
    gcpm_v24(previous_x, 0.0, 0.0, T0, kp=2.0)
    ne, *_ = gcpm_v24(4.0, 0.0, 0.0, T0, kp=2.0)
    np.testing.assert_allclose(ne, 118.504486, rtol=1e-3)


def test_bridge_offset_is_not_kept_from_previous_point():
    # low L near solar minimum takes the bridge branch that does not use the offset
    point = (1.1846978741418568, 18.455952092416933, 7.00282747426646, '2009-01-10T03:00', 1.0)
    _native(2.0, 12, 0, T0, 2.0)
    # 23402.47 is the value with the NeQuick topside and with the exponent of this branch
    # corrected (10018.78 before the correction, 5150.83 with the IRI-2020 default
    # topside). The equatorial density on this field line is 24188.
    np.testing.assert_allclose(_native(*point)[0], 23402.47, rtol=1e-3)


@pytest.mark.filterwarnings('ignore')
def test_plasmapause_search_converges_at_low_l_near_june_solstice():
    # check_crossing searched for the plasmapause with the seasonal and solar cycle term
    # of the point's own L-shell, which is too large at low L. Near the June solstice at
    # low solar activity it found no crossing and the point was NaN (110 of the 900
    # points of a grid like the one below, at L up to 1.7).
    out = _native(1.2, 21.5, 0.0, '1986-06-21T00:00', 0.0)[:, 0]
    np.testing.assert_allclose(out, (6284.926, 5895.681, 262.7693, 126.476), rtol=1e-3)
    al = np.array([1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8])
    for date, kp in (('1986-06-21T00:00', 0.0), ('2019-06-21T12:00', 1.0)):
        for mlt in (16.0, 18.0, 20.0, 21.5, 23.0):
            ne = _native(al, np.full(al.size, mlt), np.zeros(al.size), date, kp)[0]
            assert np.all(np.isfinite(ne)) and np.all(np.diff(ne) < 0), (date, kp, mlt, ne)
    # on the same L-shells away from the equator
    ne = _native([1.1, 1.1], [21.5, 21.5], [30.0, -30.0], '1986-06-21T00:00', 0.0)[0]
    assert np.all(np.isfinite(ne)) and np.all(ne > 0), ne


# (r, mlt, lat_deg, time, kp) -> (ne, nH, nHe, nO), one point per fresh process. On these
# field lines the equatorial density is just below the IRI density at the foot of the
# bridge, and the power law fitted between them has an exponent of 14 to 34. Its
# coefficient overflowed single precision and the densities were inf or NaN (5 of 1,500
# sample points at L 1.06 to 1.35). The last row is the point where this was first seen,
# with the IRI-2020 default topside.
STEEP_BRIDGE = [
    ((1.09278046, 17.51592307, 21.00059283, '2009-01-10T03:00', 4.9),
     (17679.29, 7460.711, 118.6236, 10099.96)),
    ((1.20797867, 19.22810311, 13.88202028, '2009-01-10T03:00', 4.9),
     (16851.96, 15853.19, 714.9954, 283.7789)),
    ((1.05934772, 4.82270694, 12.55813916, '2020-09-10T22:00', 4.3),
     (20322.1, 169.4141, 0.0, 20152.68)),
    ((1.0579, 7.756, -13.458, '2019-12-20T20:00', 7.0), (308092.7, 1162.656, 0.0, 306930.0)),
]


@pytest.mark.parametrize('point, expected', STEEP_BRIDGE)
def test_steep_field_aligned_bridge_is_finite(point, expected):
    np.testing.assert_allclose(_native(*point)[:, 0], expected, rtol=1e-3)


def test_bridge_reaches_equatorial_density_where_it_rises_with_height():
    # After sunset near solar minimum the equatorial density at the top of field lines
    # below about L 1.17 is above the IRI density at their foot. The power law fitted for
    # that case had the wrong sign of its exponent: it fell with height to
    # antransh**2/eq at the equator instead of rising to eq, and the equatorial profile
    # had a dip (12,100 cm-3 at L 1.16 between 17,800 at L 1.25 and 38,000 at L 1.10).
    al = np.array([1.06, 1.08, 1.10, 1.12, 1.14, 1.16, 1.18, 1.20, 1.25])
    ne = _native(al, np.full(al.size, 19.5), np.zeros(al.size), '2009-01-10T03:00', 4.9)[0]
    assert np.all(np.diff(ne) < 0), ne
    np.testing.assert_allclose(ne[[2, 5]], (101546.0, 34585.0), rtol=1e-3)
    # one point per fresh process; 14232 cm-3 with the wrong sign
    out = _native(1.1295, 19.36, 4.8, '2009-01-10T03:00', 4.9)[:, 0]
    np.testing.assert_allclose(out, (47952.95, 38427.98, 1136.201, 8388.763), rtol=1e-3)


def test_points_below_f2_peak_do_not_depend_on_cached_field_line():
    # A point below the F2 peak that follows a point higher on the same field line reuses
    # the bridge fit of that field line and is then recognised by r <= rf2. rf2 was
    # declared real*8 in the caller and real in the routine that sets it.
    from GCPM import gcpm_v24
    for al, mlt in ((1.3, 14.0), (2.0, 3.0), (4.0, 12.0)):
        r = 1.0 + np.array([800.0, 150.0, 200.0, 240.0, 300.0]) / 6371.0
        lat = np.degrees(np.arccos(np.sqrt(r / al)))
        together = _native(r, np.full(r.size, mlt), lat, T0, 2.0)
        for i in range(r.size):
            gcpm_v24(3.0, 0.0, 0.0, '2015-03-18T12:00')  # another time, so nothing is cached
            np.testing.assert_array_equal(_native(r[i], mlt, lat[i], T0, 2.0)[:, 0], together[:, i])


def test_polar_cap_call_at_other_time_has_no_effect():
    point = (4.0, 12, 0, '2014-03-17T12:00', 2.0)
    before = _native(*point)
    _native(5.0, 12, 80, '2009-01-10T03:00', 2.0)
    after = _native(*point)
    np.testing.assert_array_equal(after, before)
    np.testing.assert_allclose(after[2], 5.076010, rtol=1e-3)


# Electron density from the test output shipped with the GCPM v2.4 Fortran distribution
# (gcpm_v24_meridian_00h_12h_kp1p0.bin, made by test2D_gcpm_V24_meridianal_slice.for with
# IRI-2007: 2002 day 185, 12 UT, Kp 1; read from the copy in PyGCPM, commit 79c36ed).
# (x, z) in Earth radii -> ne in cm-3, where x >= 0 is the MLT 12 half plane and x < 0
# the MLT 0 half plane. IRI-2026 differs from IRI-2007, most of all in the height of
# the F2 peak at night, so only rough agreement is expected.
GCPM_V24_REFERENCE = {
    (5, 2): 8.718, (5, 4): 6.305, (5, 6): 5.416, (3, 2): 34.810, (3, 3): 25.060,
    (2, 2): 98.349, (8, 4): 1.639,
    (-5, 2): 5.646, (-5, 4): 3.331, (-3, 2): 34.214, (-3, 3): 15.500, (-2, 2): 87.343,
    (-8, 4): 0.781,
}


def test_field_aligned_density_matches_gcpm_v24_reference_output():
    # With the IRI-2020 default topside (jf(29) true in iri_sm.for) these points were
    # 160 to 17,000 times the reference. With NeQuick the day side is within 7% and the
    # night side within a factor of 3.1.
    xz = np.array(list(GCPM_V24_REFERENCE), dtype=float)
    reference = np.array(list(GCPM_V24_REFERENCE.values()))
    x, z = xz.T
    ne = _native(np.hypot(x, z), np.where(x >= 0, 12.0, 0.0), np.degrees(np.arctan2(z, abs(x))),
                 '2002-07-04T12:00', 1.0)[0]
    ratio = ne / reference
    assert np.all((ratio > 0.25) & (ratio < 4.0)), ratio
    np.testing.assert_allclose(ne[x > 0], reference[x > 0], rtol=0.15)


def test_density_falls_with_latitude_at_fixed_equatorial_distance():
    # the tutorial meridional slice: no high-latitude lobes denser than the equator
    from GCPM import gcpm_v24
    for x in (5.0, -5.0):
        ne, *_ = gcpm_v24([x] * 4, [0.0] * 4, [0.0, 2.0, 4.0, 6.0], T0, kp=2.0)
        assert ne[0] > ne[2] > ne[3], ne
        assert ne[1] < 1.5 * ne[0], ne


def test_shipped_index_files_have_the_layout_iri_reads():
    # so that a refreshed file with another layout fails here and not inside IRI
    from GCPM.gcpm_v24 import _last_measured_date, _supported_date_range
    months, values, records = _read_index_files()
    assert months[0] == (1958, 1)
    # one value per month and one more month at each end, for IG12 and then for Rz12
    n = (months[1][0] - months[0][0]) * 12 + months[1][1] - months[0][1] + 3
    assert len(values) == 2 * n
    assert n <= 1600  # the size of IRI's arrays in read_ig_rz
    # one record of 54 characters per day from 1958-01-01, without gaps
    assert len(records) <= 27000  # the size of IRI's arrays in readapf107
    assert all(len(record) == 54 for record in records)
    assert _record_date(records[0]) == datetime.date(1958, 1, 1)
    assert LAST_MEASURED == _record_date(records[0]) + datetime.timedelta(days=len(records) - 1)
    for i in range(0, len(records), 365):
        assert _record_date(records[i]) == datetime.date(1958, 1, 1) + datetime.timedelta(days=i)
    assert FIRST_DAY < LAST_MEASURED < LAST_DAY

    assert _supported_date_range() == (np.datetime64(FIRST_DAY), np.datetime64(LAST_DAY))
    assert _last_measured_date() == np.datetime64(LAST_MEASURED)


@pytest.mark.parametrize('date', ['1946-06-01T12:00', _days_after(FIRST_DAY, -1) + 'T23:59',
                                  _days_after(LAST_DAY, 1) + 'T00:00',
                                  _days_after(LAST_DAY, 2750) + 'T12:00'])
def test_out_of_range_date_raises_and_leaves_later_calls_alone(date):
    from GCPM import gcpm_v24
    with pytest.raises(ValueError, match=SUPPORTED_RANGE):
        gcpm_v24(3.0, 0.0, 0.0, date)
    with pytest.raises(ValueError, match=SUPPORTED_RANGE):
        gcpm_v24.native(3.0, 12.0, 0.0, date)
    ne, *_ = gcpm_v24(4.0, 0.0, 0.0, T0, kp=2.0)
    np.testing.assert_allclose(ne, 118.504486, rtol=1e-3)


@pytest.mark.filterwarnings('ignore')
@pytest.mark.parametrize('date', [f'{FIRST_DAY}T00:00', f'{LAST_DAY}T23:59:59.999'])
def test_first_and_last_supported_dates_are_finite(date):
    out = _native([3.0, 3.0, 1.05, 4.0], [0, 12, 6, 12], [0, 0, 30, 80], date, 2.0)
    assert np.all(np.isfinite(out)) and np.all(out[0] > 0)


def test_date_after_measured_indices_warns_once():
    from GCPM import gcpm_v24
    for call in (gcpm_v24, gcpm_v24.native):
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            call([3.0, 4.0], [0.0, 0.0], [0.0, 0.0], _days_after(LAST_MEASURED, 1) + 'T00:00')
        assert len(w) == 1
        assert issubclass(w[0].category, UserWarning)
        assert str(LAST_MEASURED) in str(w[0].message)
        assert w[0].filename == __file__


def test_last_measured_date_does_not_warn():
    from GCPM import gcpm_v24
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        gcpm_v24(3.0, 0.0, 0.0, f'{LAST_MEASURED}T23:59:59.999')


def test_native_amlt_is_periodic():
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        wrapped = _native([3.0] * 4, [-6.0, 30.0, 24.0, -1e-9], [0.0] * 4, T0, 2.0)
    expected = _native([3.0] * 4, [18.0, 6.0, 0.0, 0.0], [0.0] * 4, T0, 2.0)
    np.testing.assert_array_equal(wrapped, expected)


def test_nonfinite_positions_give_nan_without_crashing():
    result = _run_python("""
import numpy as np
from GCPM import gcpm_v24
nan, inf = np.nan, np.inf
r    = [nan, 3.0, 3.0, inf, 3.0,  3.0, 3.0]
amlt = [12., nan, 12., 12., inf, -inf, 12.]
lat  = [0.0, 0.0, nan, 0.0, 0.0,  0.0, 0.0]
out = np.array(gcpm_v24.native(r, amlt, lat, '2015-03-17T12:00'))
assert np.isnan(out[:, :6]).all() and np.isfinite(out[:, 6]).all(), out
out = np.array(gcpm_v24([nan, inf, 0.0, 3.0], [0.0] * 4, [0.0] * 4, '2015-03-17T12:00'))
assert np.isnan(out[:, :3]).all() and np.isfinite(out[:, 3]).all(), out
print('completed')
""")
    # Fortran STOP exits with status 0, so also require the final print
    assert result.returncode == 0 and 'completed' in result.stdout, result.stderr


def test_far_out_of_range_amlt_does_not_exit():
    result = _run_python("""
import numpy as np
from GCPM import gcpm_v24
a = np.array(gcpm_v24.native(3.0, -2000.0, 0.0, '2015-03-17T12:00'))
b = np.array(gcpm_v24.native(3.0, 16.0, 0.0, '2015-03-17T12:00'))
assert np.array_equal(a, b) and np.isfinite(a).all(), (a, b)
print('completed')
""")
    assert result.returncode == 0 and 'completed' in result.stdout, result.stderr


def test_threads_match_serial():
    result = _run_python("""
import threading
import numpy as np
from GCPM import gcpm_v24
r = np.linspace(1.2, 6, 40)
jobs = [((r, 0*r, 0*r, '2015-03-17T12:00'), 2.0), ((0*r, r, 0*r, '2003-10-30T03:00'), 7.0)]
def run(i):
    args, kp = jobs[i]
    return np.array([gcpm_v24(*(a if isinstance(a, str) else a[k::4] for a in args), kp=kp)
                     for k in range(4)])
serial = [run(i) for i in range(2)]
threaded = [None, None]
def worker(i):
    threaded[i] = run(i)
threads = [threading.Thread(target=worker, args=(i,)) for i in range(2)]
for t in threads: t.start()
for t in threads: t.join()
for a, b in zip(serial, threaded):
    np.testing.assert_array_equal(a, b)
print('completed')
""")
    assert result.returncode == 0 and 'completed' in result.stdout, result.stderr


# A satellite track: (r, mlt, lat_deg, time, kp), all different at every point.
TRACK = [
    (1.094, 22.0, 40.0, '2015-03-17T12:00', 2.0),     # 600 km altitude
    (1.047, 12.0, 0.0, '2015-03-17T12:01', 2.3),      # 300 km altitude
    (1.8, 2.0, -40.0, '2009-01-10T03:00', 1.0),
    (2.5, 0.0, 0.0, '2015-03-18T00:00', 2.0),         # plasmasphere
    (2.5, 0.0, 0.0, '2015-03-18T00:00', 5.0),         # the same point and time, other Kp
    (2.5, 0.0, 0.0, '2015-06-18T00:00', 5.0),         # the same point and Kp, other day
    (4.0, 12.0, 80.0, '2014-12-31T23:59:59.999', 2.7),  # polar cap
    (6.0, 1.0, 0.0, '2003-10-30T03:00', 5.0),         # trough
    (4.0, 20.0, 0.0, '2003-10-30T03:00:00.001', 8.0),
    (5.0, 18.0, 10.0, '2020-02-29T18:30', 0.3),       # plasmapause
    (3.0, 3.0, -80.0, '2012-07-15T06:00', 4.0),       # polar cap, south
    (3.0, 9.0, 25.0, '2024-05-11T09:45', 9.0),
]


def _to_cartesian(r, mlt, lat_deg):
    phi, lat = (np.asarray(mlt) - 12.0) * np.pi / 12.0, np.radians(lat_deg)
    return r * np.cos(lat) * np.cos(phi), r * np.cos(lat) * np.sin(phi), r * np.sin(lat)


@pytest.mark.parametrize('interface', ['cartesian', 'native'])
def test_track_equals_point_by_point_calls(interface):
    from GCPM import gcpm_v24
    r, mlt, lat, time, kp = (np.array(column) for column in zip(*TRACK))
    if interface == 'native':
        call, position = gcpm_v24.native, (r, mlt, np.radians(lat))
    else:
        call, position = gcpm_v24, _to_cartesian(r, mlt, lat)
    track = np.array(call(*position, time.astype('datetime64[ms]'), kp))
    assert track.shape == (4, len(TRACK)) and np.all(np.isfinite(track))
    # in reverse order, so that every point follows another one than in the track
    for i in reversed(range(len(TRACK))):
        single = np.array(call(*(p[i] for p in position), TRACK[i][3], TRACK[i][4]))
        np.testing.assert_array_equal(track[:, i], single[:, 0], err_msg=str(TRACK[i]))


def test_output_has_the_broadcast_shape():
    from GCPM import gcpm_v24

    def check(shape, *args, call=gcpm_v24):
        out = call(*args)
        for a in out:
            assert a.shape == shape and a.dtype == np.float32
            assert a.flags.c_contiguous and a.flags.writeable
        return out[0]

    one = check((1,), 3.0, 0.0, 0.0, T0, 2.0)[0]
    two = check((1,), 4.0, 0.0, 0.0, T0, 2.0)[0]
    assert one != two
    np.testing.assert_array_equal(check((2,), [3.0, 4.0], 0.0, 0.0, T0, 2.0), [one, two])
    # not symmetric, so that reading a Fortran-ordered array in memory order would show
    x = np.array([[3.0, 4.0, 4.0], [4.0, 3.0, 3.0]])
    for grid in (x, np.asfortranarray(x)):
        np.testing.assert_array_equal(check((2, 3), grid, 0.0, 0.0, T0, 2.0),
                                      [[one, two, two], [two, one, one]])
    np.testing.assert_array_equal(check((2, 1), [[3.0], [4.0]], 0.0, 0.0, [T0], [2.0]), [[one], [two]])

    kp = [1.0, 2.0, 5.0]
    single = [gcpm_v24(4.0, 0.0, 0.0, T0, k)[0][0] for k in kp]
    np.testing.assert_array_equal(check((3,), 4.0, 0.0, 0.0, T0, kp), single)


@pytest.mark.parametrize('interface', ['cartesian', 'native'])
def test_positions_and_times_broadcast_to_a_grid(interface):
    from GCPM import gcpm_v24
    call, y = (gcpm_v24, 0.0) if interface == 'cartesian' else (gcpm_v24.native, 12.0)
    x = np.array([[2.0], [3.0], [4.5]])
    time = np.array(['2015-03-17T12:00', '2015-03-17T18:00', '2015-09-01T00:00', '2009-01-10T03:00'],
                    dtype='datetime64[m]')
    grid = np.array(call(x, y, 0.0, time, 2.0))
    assert grid.shape == (4, 3, 4)
    for i in range(3):
        for j in range(4):
            single = np.array(call(x[i, 0], y, 0.0, time[j], 2.0))
            np.testing.assert_array_equal(grid[:, i, j], single[:, 0])


@pytest.mark.parametrize('args', [([], [], [], T0, 2.0), ([], 0.0, 0.0, T0, 2.0),
                                  (3.0, 0.0, 0.0, [], 2.0), (3.0, 0.0, 0.0, T0, [])])
def test_empty_input_returns_empty_arrays(args):
    from GCPM import gcpm_v24
    for call in (gcpm_v24, gcpm_v24.native):
        out = call(*args)
        assert len(out) == 4 and all(a.shape == (0,) and a.dtype == np.float32 for a in out)
    assert gcpm_v24(np.empty((0, 3)), 0.0, 0.0, T0, [1.0, 2.0, 3.0])[0].shape == (0, 3)
    assert gcpm_v24(3.0, 0.0, 0.0, np.array([]))[0].shape == (0,)


def test_time_types_are_equivalent():
    import datetime as dt
    from GCPM import gcpm_v24
    from GCPM.gcpm_v24 import _parse_time
    noon, zone = np.datetime64('2015-03-17T12:00', 'ms'), dt.timezone(dt.timedelta(hours=2))
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        for time in (noon.astype('datetime64[ns]'), '2015-03-17T12:00',
                     dt.datetime(2015, 3, 17, 12), dt.datetime(2015, 3, 17, 14, tzinfo=zone),
                     dt.datetime(2015, 3, 17, 12, tzinfo=dt.timezone.utc),
                     '2015-03-17T12:00Z', '2015-03-17T14:00+02:00', '2015-03-17T07:00:00-0500',
                     '2015-03-17T07:00-05', np.array('2015-03-17T12:00Z')):
            parsed = _parse_time(time)
            assert parsed.shape == () and parsed == noon, time
        # more decimals than NumPy can hold in 64 bits at this date; they are truncated
        for time in ('2015-03-17T12:00:00.0009999999999', '2015-03-17T12:00:00.000999999999999Z'):
            assert _parse_time(time) == noon, time
        assert _parse_time('2015-03-17T12:00:00.1239999999') == noon + np.timedelta64(123, 'ms')
        # any number of decimals goes with an offset, on every Python version
        for time in ('2015-03-17T12:00:00.5Z', '2015-03-17T14:00:00.50+02:00',
                     '2015-03-17T07:00:00.5000-0500', '2015-03-17 07:00:00.5-05'):
            assert _parse_time(time) == noon + np.timedelta64(500, 'ms'), time
        assert _parse_time('2015-03-17T17:45+05:45') == noon and _parse_time('2015-03-17T07-05') == noon
        assert _parse_time('2015-03-17T23:30-01:00') == np.datetime64('2015-03-18T00:30')
        # a date without a time ends like a string with an offset, but has none
        for time in ('2015-03-17', dt.date(2015, 3, 17), np.datetime64('2015-03-17')):
            assert _parse_time(time) == np.datetime64('2015-03-17T00:00'), time

        expected = gcpm_v24(4.0, 0.0, 0.0, dt.datetime(2015, 3, 17, 12), 2.0)
        aware = gcpm_v24(4.0, 0.0, 0.0, dt.datetime(2015, 3, 17, 14, tzinfo=zone), 2.0)
        np.testing.assert_array_equal(aware, expected)
        np.testing.assert_array_equal(gcpm_v24(4.0, 0.0, 0.0, dt.date(2015, 3, 17), 2.0),
                                      gcpm_v24(4.0, 0.0, 0.0, '2015-03-17T00:00', 2.0))


@pytest.mark.parametrize('time', ['20150317T120000Z', '2015-03-17Z', '2015-03-17T12:00 +02:00',
                                  '2015-03-17T12:00+24:00', '2015-03-17T12:00+02:60',
                                  '2015-03-17T12:00+02:00:30', '2015-03-17T12:00+2'])
def test_malformed_time_strings_with_an_offset_raise(time):
    from GCPM.gcpm_v24 import _parse_time
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with pytest.raises(ValueError, match="time string"):
            _parse_time(time)


def test_time_arrays_are_equivalent():
    import datetime as dt
    from GCPM import gcpm_v24
    from GCPM.gcpm_v24 import _parse_time
    expected = np.array(['2015-03-17T12:00', '2016-12-31T00:00'], dtype='datetime64[ms]')
    strings = ['2015-03-17T14:00+02:00', '2016-12-31']
    mixed = [dt.datetime(2015, 3, 17, 12), dt.date(2016, 12, 31)]
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        for time in (expected.astype('datetime64[us]'), strings, tuple(strings), np.array(strings),
                     mixed, np.array(mixed, dtype=object), list(expected)):
            np.testing.assert_array_equal(_parse_time(time), expected)
        np.testing.assert_array_equal(_parse_time([strings, strings]), [expected, expected])
        np.testing.assert_array_equal(gcpm_v24(4.0, 0.0, 0.0, strings, 2.0),
                                      gcpm_v24(4.0, 0.0, 0.0, expected, 2.0))


def test_pandas_times():
    pd = pytest.importorskip("pandas")
    from GCPM import gcpm_v24
    from GCPM.gcpm_v24 import _parse_time
    noon = np.datetime64('2015-03-17T12:00')
    naive, aware = pd.Timestamp('2015-03-17T12:00'), pd.Timestamp('2015-03-17T05:00', tz='US/Pacific')
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        for time in (naive, aware):
            assert _parse_time(time) == noon
            for sequence in ([time], pd.Series([time]), pd.DatetimeIndex([time])):
                np.testing.assert_array_equal(_parse_time(sequence), [noon])
        np.testing.assert_array_equal(gcpm_v24(4.0, 0.0, 0.0, aware, 2.0),
                                      gcpm_v24(4.0, 0.0, 0.0, naive, 2.0))
    with pytest.raises(ValueError, match="NaT"):
        gcpm_v24(3.0, 0.0, 0.0, [naive, pd.NaT])


def test_one_bad_value_in_an_array_raises():
    from GCPM import gcpm_v24
    for call in (gcpm_v24, gcpm_v24.native):
        late = _days_after(LAST_DAY, 400)
        with pytest.raises(ValueError, match=f"Date {late} is outside the supported range "
                                             f"{SUPPORTED_RANGE}.* 2 of the 3 times"):
            call(3.0, 0.0, 0.0, [T0, late, '1940-01-01'])
        for bad in (10.0, -1.0, np.nan):
            with pytest.raises(ValueError, match=f"^Kp must be between 0 and 9, got {bad}"):
                call([3.0, 4.0, 5.0], 0.0, 0.0, T0, kp=[2.0, bad, 3.0])
        for time in (np.datetime64('NaT'), [T0, 'NaT'], np.array([T0, 'NaT'], dtype='datetime64[s]')):
            with pytest.raises(ValueError, match="NaT"):
                call(3.0, 0.0, 0.0, time)


def _object_array(*items):
    array = np.empty(len(items), dtype=object)
    array[:] = items
    return array


@pytest.mark.parametrize('interface', ['cartesian', 'native'])
def test_masked_time_and_kp_raise(interface):
    from GCPM import gcpm_v24
    call = gcpm_v24 if interface == 'cartesian' else gcpm_v24.native
    masked = np.ma.masked
    times = np.ma.array([T0, T0], dtype='datetime64[ms]', mask=[False, True])
    for time in (masked, times, times[1:], [T0, masked], [[T0], [masked]], [times, times],
                 (T0, np.ma.array(np.datetime64(T0), mask=True)), _object_array(T0, masked),
                 np.ma.array([T0, T0], mask=[True, False])):
        with pytest.raises(ValueError, match="^time must not contain masked"):
            call(3.0, 0.0, 0.0, time)
    kps = np.ma.array([2.0, 3.0], mask=[False, True])
    for kp in (masked, kps, [2.0, masked], [[2.0], [masked]], [kps, [1.0, 1.0]], (kps, kps),
               np.ma.array(2, mask=True), _object_array(2.0, masked), [_object_array(2.0, masked)]):
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            with pytest.raises(ValueError, match="^kp must not contain masked"):
                call(3.0, 0.0, 0.0, T0, kp=kp)


@pytest.mark.parametrize('interface', ['cartesian', 'native'])
def test_masked_positions_give_nan(interface):
    from GCPM import gcpm_v24
    call, point = (gcpm_v24, (3.0, 0.5, 0.2)) if interface == 'cartesian' else (
        gcpm_v24.native, (3.0, 12.0, 0.2))
    masked = np.ma.masked
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        expected = np.array(call(*point, T0))[:, 0]
        for i, value in enumerate(point):
            row = np.ma.array([value, value], mask=[False, True])
            for position in (row, [value, masked], (value, np.ma.array(value, mask=True)),
                             _object_array(value, masked), np.ma.array(_object_array(value, masked)),
                             np.ma.array([value, 1e30], mask=[False, True])):
                out = np.array(call(*point[:i], position, *point[i + 1:], T0))
                np.testing.assert_array_equal(out[:, 0], expected)
                assert out.shape == (4, 2) and np.all(np.isnan(out[:, 1]))
            out = np.array(call(*point[:i], [row, [value, value]], *point[i + 1:], T0))
            np.testing.assert_array_equal(np.isnan(out[0]), [[False, True], [False, False]])
            assert np.all(np.isnan(call(*point[:i], masked, *point[i + 1:], T0)))


@pytest.mark.parametrize('interface', ['cartesian', 'native'])
def test_masked_arrays_without_masked_values_are_ordinary_arrays(interface):
    from GCPM import gcpm_v24
    call = gcpm_v24 if interface == 'cartesian' else gcpm_v24.native
    x, time, kp = np.array([3.0, 4.0]), np.array([T0, T0], dtype='datetime64[m]'), np.array([2.0, 3.0])
    expected = call(x, 0.0, 0.0, time, kp)
    for mask in (np.ma.nomask, [False, False]):
        out = call(np.ma.array(x, mask=mask), 0.0, 0.0, np.ma.array(time, mask=mask),
                   np.ma.array(kp, mask=mask))
        assert not any(isinstance(a, np.ma.MaskedArray) for a in out)
        np.testing.assert_array_equal(out, expected)


def test_shapes_that_do_not_broadcast_raise():
    from GCPM import gcpm_v24
    with pytest.raises(ValueError, match=r"x \(2,\), y \(3,\)"):
        gcpm_v24([3.0, 4.0], [0.0, 0.0, 0.0], 0.0, T0)
    with pytest.raises(ValueError, match=r"r \(3,\).*time \(2,\)"):
        gcpm_v24.native([3.0, 4.0, 5.0], 0.0, 0.0, [T0, T0])
    with pytest.raises(ValueError, match=r"x \(3,\).*kp \(2,\)"):
        gcpm_v24([3.0, 4.0, 5.0], 0.0, 0.0, T0, kp=[1.0, 2.0])


@pytest.mark.parametrize('time', [np.array([20150601, 20150602]), [20150601], np.array([2015.5]),
                                  1.5, True, None, [T0, None]])
def test_unsupported_time_types_raise(time):
    from GCPM import gcpm_v24
    for call in (gcpm_v24, gcpm_v24.native):
        with pytest.raises(TypeError, match="^time must be"):
            call(3.0, 0.0, 0.0, time)


@pytest.mark.parametrize('time, expected', [
    ([_days_after(LAST_MEASURED, 10), T0, _days_after(LAST_MEASURED, 70), _days_after(LAST_MEASURED, 40)],
     [f"end on {LAST_MEASURED}", f"3 of the 4 times, the latest on {_days_after(LAST_MEASURED, 70)}"]),
    (['1990-06-01', T0, '1986-08-01'], ["2 of the 3 times are before 2000, the earliest in 1986"]),
])
def test_array_of_dates_warns_once_from_the_caller(time, expected):
    from GCPM import gcpm_v24
    for call in (gcpm_v24, gcpm_v24.native):
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            call(4.0, 0.0, 0.0, time)
        assert len(w) == 1 and issubclass(w[0].category, UserWarning)
        assert all(text in str(w[0].message) for text in expected), w[0].message
        assert w[0].filename == __file__


def test_position_warnings_come_from_the_caller():
    from GCPM import gcpm_v24
    for call, args, text in ((gcpm_v24, (0.5, 0.0, 0.0), "inside Earth"),
                             (gcpm_v24.native, (0.5, 12.0, 0.0), "inside Earth"),
                             (gcpm_v24.native, (3.0, 12.0, 2.0), "alatr")):
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            call(*args, T0)
        assert len(w) == 1 and text in str(w[0].message), [str(x.message) for x in w]
        assert w[0].filename == __file__


def test_time_just_before_midnight_stays_on_its_day():
    # as float32 hours these times were 24.0 and were passed on as 86,400,000 ms of the day
    from GCPM.gcpm_v24 import _parse_time, _time_fields
    times = ['2015-03-17T23:59:59.999', '2015-03-17T23:59:59.9999', '2016-12-31T23:59:59.999999999',
             '1960-02-29T23:59:59.9999', '1960-03-01T00:00:00.001']
    year, doy, ms = _time_fields(_parse_time(times))
    assert year.dtype == doy.dtype == ms.dtype == np.int32
    np.testing.assert_array_equal(year, [2015, 2015, 2016, 1960, 1960])
    np.testing.assert_array_equal(doy, [76, 76, 366, 60, 61])
    np.testing.assert_array_equal(ms, [86399999, 86399999, 86399999, 86399999, 1])
    assert np.all(np.isfinite(_native(4.0, 12, 0, times[0], 2.0)))


def _call_and_warnings(call, *args):
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        out = np.array(call(*args))
    return out, {(x.category, str(x.message)) for x in w}


def test_a_single_point_is_treated_like_an_array():
    # One point takes shortcuts in the checks of the positions and in the conversion of the time.
    # Densities and position warnings must be those of an array that has the point twice.
    from GCPM import gcpm_v24
    below, above = np.nextafter(np.float32(1.0), np.float32([0.0, 2.0]))
    sm = [(r, 0.0, 0.0) for r in (0.5, below, 1.0, above, 1.0005, 1.01, -3.0, np.nan, np.inf, 1e25)]
    sm += [(0.6, 0.6, 0.6), (0.57, -0.57, 0.57), (0.0, 0.0, 1.5), (0.0, 0.0, 0.0)]
    native = [(r, 12.0, 0.0) for r in (0.5, below, 1.0, above, np.nan, np.inf)]
    native += [(3.0, mlt, 0.1) for mlt in (0.0, -0.0, 1e-9, -1e-9, 23.9, 23.95, 23.9999999999, 24.0,
                                           24.5, -6.0, np.nan, np.inf)]
    half_pi = np.float32(np.pi / 2)
    native += [(3.0, 12.0, lat) for lat in (1.569, 1.5705, np.pi / 2, -np.pi / 2, 1.5708, 2.0, np.nan,
                                            np.nextafter(half_pi, np.float32(2.0)))]
    seen = set()
    for call, points in ((gcpm_v24, sm), (gcpm_v24.native, native)):
        for point in points:
            expected, expected_warnings = _call_and_warnings(call, *([v, v] for v in point), T0, 2.0)
            for form in (point, [[v] for v in point], [np.float32(v) for v in point]):
                out, found = _call_and_warnings(call, *form, T0, 2.0)
                np.testing.assert_array_equal(out, expected[:, :1], err_msg=str(point))
                assert found == expected_warnings, point
            seen |= found
    assert len(seen) >= 3  # inside the Earth, alatr, and NumPy's overflow of 1e25 squared


def test_time_fields_of_one_time_are_those_of_an_array():
    from GCPM.gcpm_v24 import _parse_time, _time_fields
    times = [f'{FIRST_DAY}T00:00', '1969-12-31T23:59:59.999', '1970-01-01', '2000-02-29T12:00',
             '2015-12-31T23:59:59.999', '2016-12-31T00:00:00.001', f'{LAST_DAY}T23:59:59.999']
    expected = _time_fields(_parse_time(times))
    for i, time in enumerate(times):
        fields = _time_fields(_parse_time(time))
        assert all(f.shape == () and f.dtype == np.int32 for f in fields)
        assert [int(f) for f in fields] == [int(e[i]) for e in expected], time


def test_dates_at_the_limits_of_the_warnings():
    from GCPM import gcpm_v24
    for time, expected in (('1999-12-31T23:59:59.999', 1), ('2000-01-01T00:00', 0),
                           (f'{LAST_MEASURED}T23:59:59.999', 0),
                           (_days_after(LAST_MEASURED, 1) + 'T00:00', 1)):
        for form in (time, [time], [time, time]):
            assert len(_call_and_warnings(gcpm_v24, 4.0, 0.0, 0.0, form)[1]) == expected, form


@pytest.fixture
def plt():
    """
    matplotlib.pyplot with a backend that needs no display.

    A test that asks for it is skipped when matplotlib is not installed.
    """
    matplotlib = pytest.importorskip("matplotlib")
    matplotlib.use("Agg")
    import matplotlib.pyplot
    yield matplotlib.pyplot
    matplotlib.pyplot.close('all')


def test_plot_equator_slice_returns_figure(plt):
    import matplotlib.figure

    from GCPM import plot_equator_slice

    fig = plot_equator_slice('2015-06-01T12:00', kp=1.0, Rmax=6.0, dR=0.2)
    assert isinstance(fig, matplotlib.figure.Figure)


def test_plot_equator_slice_saves_png(plt):
    from GCPM import plot_equator_slice
    outdir = os.path.join(os.path.dirname(__file__), "test_outputs")
    os.makedirs(outdir, exist_ok=True)
    outfile = os.path.join(outdir, "eq_slice.png")
    fig = plot_equator_slice('2015-06-01T12:00', kp=1.0, Rmax=6.0, dR=0.5)
    fig.savefig(outfile)
    assert os.path.exists(outfile)


def test_plot_meridian_slice_returns_figure(plt):
    import matplotlib.figure

    from GCPM import plot_meridian_slice

    fig = plot_meridian_slice(12.0, '2015-06-01T12:00', kp=1.0, Rmax=6.0, dR=0.5)
    assert isinstance(fig, matplotlib.figure.Figure)


def test_plot_meridian_slice_saves_png(plt):
    from GCPM import plot_meridian_slice
    outdir = os.path.join(os.path.dirname(__file__), "test_outputs")
    os.makedirs(outdir, exist_ok=True)
    outfile = os.path.join(outdir, "mer_slice.png")
    fig = plot_meridian_slice(12.0, '2015-06-01T12:00', kp=1.0, Rmax=6.0, dR=0.5)
    fig.savefig(outfile)
    assert os.path.exists(outfile)


@pytest.mark.parametrize('Rmax, dR, n', [(10.0, 0.5, 40), (8.0, 0.3, 53), (1.0, 0.3, 7),
                                         (0.3, 0.1, 6), (5.0, 20.0, 1),
                                         (2.0, 2.8, 2), (2.0, 3.0, 2), (2.0, 3.2, 1)])
def test_slice_grid_centres_are_in_the_middle_of_the_cells(plt, Rmax, dR, n):
    # 8.0 and 0.3: dR does not divide 2 * Rmax. 0.3 and 0.1: 0.6 / 0.1 is just below 6.
    # 2.0: the widths 4 and 2 are possible; 2.8 is closer to 2, and 3.0 is halfway.
    from GCPM._plot_utils import slice_grid
    edges, centers = slice_grid(Rmax, dR)
    assert len(centers) == n and len(edges) == n + 1
    assert edges[0] == -Rmax and edges[-1] == Rmax
    np.testing.assert_allclose(np.diff(edges), 2 * Rmax / n, rtol=1e-12)
    np.testing.assert_allclose(centers, edges[:-1] + Rmax / n, rtol=0, atol=1e-12 * Rmax)
    np.testing.assert_allclose(centers, -centers[::-1], rtol=0, atol=1e-12 * Rmax)


def test_slice_grid_has_the_width_closest_to_dR(plt):
    from GCPM._plot_utils import slice_grid
    for dR in np.linspace(0.13, 9.0, 500):
        n = len(slice_grid(2.0, dR)[1])
        possible = np.abs(4.0 / np.arange(1, 60) - dR)
        assert abs(4.0 / n - dR) <= possible.min() + 1e-12, dR


class _FakeModel:
    """Stands in for gcpm_v24 in the plot modules: records the positions, costs nothing."""

    def __init__(self, zero_oxygen=False):
        self.zero_oxygen = zero_oxygen
        self.calls = []

    def __call__(self, x, y, z, time, kp=1.0, verbose=False, workers=1):
        self.calls.append((np.array(x), np.array(y), np.array(z)))
        ne = (1000.0 / (x**2 + y**2 + z**2)).astype('float32')
        return ne, 0.9 * ne, 0.09 * ne, (0.0 if self.zero_oxygen else 0.01) * ne


def test_equatorial_plot_evaluates_the_cell_centres(plt, monkeypatch):
    import GCPM.plot_equatorial
    model = _FakeModel()
    monkeypatch.setattr(GCPM.plot_equatorial, 'gcpm_v24', model)
    fig = GCPM.plot_equatorial.plot_equator_slice('2015-06-01T12:00', Rmax=4.0, dR=0.3)
    (x, y, z), = model.calls
    edges = np.linspace(-4.0, 4.0, 28)  # 27 cells of width 0.296, not 0.3
    centers = 0.5 * (edges[:-1] + edges[1:])
    xc, yc = np.meshgrid(centers, centers)
    outside = np.hypot(xc, yc) >= 1.0
    np.testing.assert_allclose(x, xc[outside], atol=1e-12)
    np.testing.assert_allclose(y, yc[outside], atol=1e-12)
    assert np.all(z == 0)
    # the cells as drawn: edges from -Rmax to Rmax, ne of the centres, nothing inside the Earth
    mesh = fig.axes[0].collections[0]
    corners = mesh.get_coordinates()
    assert corners.shape == (28, 28, 2)
    assert corners.min() == -4.0 and corners.max() == 4.0
    drawn = np.ma.filled(mesh.get_array(), np.nan).reshape(27, 27)
    np.testing.assert_allclose(drawn[outside], 1000.0 / (xc**2 + yc**2)[outside], rtol=1e-6)
    assert np.all(np.isnan(drawn[~outside]))


def test_meridional_plot_puts_its_local_time_on_the_positive_side(plt, monkeypatch):
    # MLT 12 is the Sun's side, +x in SM; MLT 18 is dusk, +y
    import GCPM.plot_meridian
    for mlt, towards in ((12.0, (1.0, 0.0)), (18.0, (0.0, 1.0)), (0.0, (-1.0, 0.0))):
        model = _FakeModel()
        monkeypatch.setattr(GCPM.plot_meridian, 'gcpm_v24', model)
        fig = GCPM.plot_meridian.plot_meridian_slice(mlt, '2015-06-01T12:00', Rmax=3.0, dR=0.7)
        (x, y, z), = model.calls
        edges = np.linspace(-3.0, 3.0, 10)  # 9 cells of width 0.667, not 0.7
        centers = 0.5 * (edges[:-1] + edges[1:])
        rho, zc = np.meshgrid(centers, centers)
        outside = np.hypot(rho, zc) >= 1.0
        np.testing.assert_allclose(x, towards[0] * rho[outside], atol=1e-12)
        np.testing.assert_allclose(y, towards[1] * rho[outside], atol=1e-12)
        np.testing.assert_allclose(z, zc[outside], atol=1e-12)
        # the label of this local time is on the side of positive rho
        labels = {text.get_text().strip(): text.get_position()[0] for text in fig.axes[0].texts}
        assert labels[f'{mlt:.1f} MLT'] > 0 > labels[f'{(mlt + 12) % 24:.1f} MLT']
        plt.close(fig)


@pytest.mark.parametrize('zlog', [True, False])
def test_plots_draw_a_species_that_is_zero_everywhere(plt, monkeypatch, zlog):
    import GCPM.plot_equatorial
    import GCPM.plot_meridian
    monkeypatch.setattr(GCPM.plot_equatorial, 'gcpm_v24', _FakeModel(zero_oxygen=True))
    monkeypatch.setattr(GCPM.plot_meridian, 'gcpm_v24', _FakeModel(zero_oxygen=True))
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        GCPM.plot_equatorial.plot_equator_slice('2015-06-01T12:00', Rmax=3.0, dR=1.0, zlog=zlog)
        GCPM.plot_meridian.plot_meridian_slice(6.0, '2015-06-01T12:00', Rmax=3.0, dR=1.0, zlog=zlog)


@pytest.mark.parametrize('Rmax, dR, message', [
    (0.9, 0.5, "use a smaller dR"),   # the corner cells of a finer grid are outside the Earth
    (0.5, 0.1, r"Rmax must be greater than 1/sqrt\(2\)"),
    (0.7, 0.01, r"Rmax must be greater than 1/sqrt\(2\)"),
    (5.0, 20.0, "use a smaller dR"),  # one cell, centred on the Earth
    (0.0, 0.5, "Rmax must be a positive number"),
    (-3.0, 0.5, "Rmax must be a positive number"),
    (5.0, 0.0, "dR must be a positive number"),
    (5.0, -0.5, "dR must be a positive number"),
    (float('nan'), 0.5, "Rmax must be a positive number"),
])
def test_plots_refuse_a_grid_with_nothing_to_show(plt, monkeypatch, Rmax, dR, message):
    import GCPM.plot_equatorial
    import GCPM.plot_meridian
    model = _FakeModel()
    monkeypatch.setattr(GCPM.plot_equatorial, 'gcpm_v24', model)
    monkeypatch.setattr(GCPM.plot_meridian, 'gcpm_v24', model)
    with pytest.raises(ValueError, match=message):
        GCPM.plot_equatorial.plot_equator_slice('2015-06-01T12:00', Rmax=Rmax, dR=dR)
    with pytest.raises(ValueError, match=message):
        GCPM.plot_meridian.plot_meridian_slice(12.0, '2015-06-01T12:00', Rmax=Rmax, dR=dR)
    assert model.calls == []  # refused before the model is called, and before a figure is made
    assert plt.get_fignums() == []


def test_plots_accept_an_Rmax_below_1_if_the_corners_are_outside_the_earth(plt, monkeypatch):
    import GCPM.plot_equatorial
    import GCPM.plot_meridian
    for module, args in ((GCPM.plot_equatorial, ()), (GCPM.plot_meridian, (12.0,))):
        model = _FakeModel()
        monkeypatch.setattr(module, 'gcpm_v24', model)
        plot = getattr(module, 'plot_meridian_slice' if args else 'plot_equator_slice')
        plot(*args, '2015-06-01T12:00', Rmax=0.9, dR=0.1)
        (x, y, z), = model.calls
        assert x.size > 0 and np.all(x**2 + y**2 + z**2 >= 1.0)


# IRI-2026 builds a file name in 256 characters from the data path, 'iri-2026/' and
# 'mcsatNN.dat' (read_data_SD in irifun.for), so the data path can have 236 bytes.
MAX_DATA_PATH_BYTES = 236


def _link_package_at_data_path_length(tmp_path, length):
    """
    Link the package into a new directory so that its data path, <directory>/GCPM/_native/,
    has the given length in bytes. Returns the directory.
    """
    base = str(tmp_path)
    n = length - len(os.fsencode(base + os.sep)) - len(os.sep + 'GCPM' + os.sep + '_native' + os.sep)
    if n < 1:
        pytest.skip("the path of the temporary directory is too long for this test")
    filler = ['d'] * n
    for i in range(100, n - 1, 101):  # no directory name longer than 100 characters
        filler[i] = os.sep
    root = os.path.join(base, ''.join(filler))
    os.makedirs(root)
    try:
        os.symlink(PACKAGE_DIR, os.path.join(root, 'GCPM'))
    except (OSError, NotImplementedError):
        pytest.skip("symbolic links are not available")
    assert len(os.fsencode(os.path.join(root, 'GCPM', '_native') + os.sep)) == length
    return root


def test_longest_allowed_data_path_works(tmp_path):
    # the density needs all kinds of IRI data files, the one with the short buffer included
    from GCPM import gcpm_v24
    from GCPM._loader import _MAX_DATA_PATH_BYTES
    assert _MAX_DATA_PATH_BYTES == MAX_DATA_PATH_BYTES
    root = _link_package_at_data_path_length(tmp_path, MAX_DATA_PATH_BYTES)
    result = _run_python("""
import os
from GCPM import gcpm_v24
from GCPM._loader import _native_dir
print(len(os.fsencode(_native_dir + os.sep)))
print(repr(float(gcpm_v24(4.0, 0.0, 0.0, '2015-03-17T12:00', 2.0)[0][0])))
""", package_root=root, cwd=str(tmp_path))
    assert result.returncode == 0, result.stderr
    length, ne = result.stdout.split()
    assert int(length) == MAX_DATA_PATH_BYTES
    assert float(ne) == float(gcpm_v24(4.0, 0.0, 0.0, '2015-03-17T12:00', 2.0)[0][0])


@pytest.mark.parametrize('excess', [1, 400])
def test_import_refuses_a_data_path_that_is_too_long(tmp_path, excess):
    # One byte more and IRI could not open its mcsat file, which ended the process; beyond
    # 512 bytes the path did not fit the Fortran variable it was copied into.
    root = _link_package_at_data_path_length(tmp_path, MAX_DATA_PATH_BYTES + excess)
    result = _run_python("import GCPM", package_root=root, cwd=str(tmp_path))
    assert result.returncode == 1, (result.returncode, result.stderr)
    assert "ImportError" in result.stderr
    assert f"has {MAX_DATA_PATH_BYTES + excess} bytes" in result.stderr
    assert f"at most {MAX_DATA_PATH_BYTES}" in result.stderr


def test_data_path_is_not_copied_past_the_fortran_variable():
    # getlibpath_ is what IRI-2026 calls with a CHARACTER(512) variable and its length
    result = _run_python("""
import ctypes as ct
from GCPM._loader import _lib
get = _lib.getlibpath_
get.restype = None
get.argtypes = [ct.c_char_p, ct.POINTER(ct.c_int), ct.c_long]
for path in (b'/short/path/', b'x' * 512, b'x' * 513, b'x' * 5000):
    _lib.setlibpath(path)
    buffer = ct.create_string_buffer(b'#' * 1024, 1024)
    n = ct.c_int(-1)
    get(buffer, ct.byref(n), 512)
    kept = min(len(path), 512)
    assert n.value == kept, (len(path), n.value)
    assert buffer.raw[:512] == path[:kept] + b' ' * (512 - kept), len(path)
    assert buffer.raw[512:] == b'#' * 512, len(path)
print("ok")
""")
    assert result.returncode == 0 and result.stdout.strip() == "ok", result.stderr


def _set_shortcuts(on):
    """Turn the shortcuts of iri_sm.for off or on. They must not change any result."""
    import ctypes as ct
    from GCPM._loader import _lib
    _lib.gcpm_set_shortcuts.restype = None
    _lib.gcpm_set_shortcuts.argtypes = [ct.c_int]
    _lib.gcpm_set_shortcuts(int(on))


def _assert_same_densities(actual, expected, message):
    # With fused multiply-add (arm64) the two paths may be rounded differently by the compiler.
    if platform.machine().lower() in ('x86_64', 'amd64'):
        np.testing.assert_array_equal(actual, expected, err_msg=message)
    else:
        np.testing.assert_allclose(actual, expected, rtol=1e-4, err_msg=message)


def test_kept_values_of_other_locations_are_not_used():
    # The values kept for recent locations are found by a hash of latitude and longitude. A slice has
    # enough points for many of them to share a hash. They must give the same densities as in short
    # pieces, before each of which the kept values are dropped.
    from GCPM import gcpm_v24
    edges = np.linspace(-8, 8, 201)
    x, y = (c.ravel() for c in np.meshgrid(*[0.5 * (edges[1:] + edges[:-1])] * 2))
    outside = np.hypot(x, y) >= 1.0
    x, y = x[outside], y[outside]
    time = '2015-03-17T12:00'
    for name, call in (('equatorial', lambda i: gcpm_v24(x[i], y[i], np.zeros_like(x[i]), time, 2.0)),
                       ('meridional', lambda i: gcpm_v24(x[i], np.zeros_like(x[i]), y[i], time, 2.0))):
        pieces = []
        for start in range(0, x.size, 50):
            _set_shortcuts(True)  # drops the kept values
            pieces.append(call(slice(start, start + 50)))
        _set_shortcuts(True)
        _assert_same_densities(call(slice(None)), np.concatenate(pieces, axis=1), name)


@pytest.mark.filterwarnings('ignore:.*before 2000')
def test_shortcuts_do_not_change_the_densities():
    # GCPM asks IRI only for the topside where that is enough, and keeps the values of recent
    # locations. Both depend on the order of the points, so they are evaluated in several orders.
    rng = np.random.default_rng(20)
    n = 700
    # a third of them below about 640 km altitude, where the F2 peak and the bottomside are, the rest
    # out to 9 R_E; half of the points at a few repeated MLTs and latitudes
    r = np.where(rng.random(n) < 0.35, 1.015 + 0.085 * rng.random(n), 1.015 + 8 * rng.random(n)**2)
    mlt = np.where(rng.random(n) < 0.5, rng.choice([0.0, 6.0, 9.3, 12.0, 21.0], n), 24 * rng.random(n))
    lat = np.where(rng.random(n) < 0.5, rng.choice([0.0, 28.0, -63.0, 86.0], n),
                   np.degrees(np.arcsin(rng.uniform(-1, 1, n))))
    kp = rng.choice([0.0, 2.0, 5.3, 9.0], n)
    # storm and quiet, days next to each other, both sides of mid-month and of the end of a year
    times = np.array(['2003-10-30T21:00', '2003-10-29T09:00', '2015-12-31T23:59', '2016-01-01T00:00',
                      '2016-01-01T14:00', '2016-02-13T06:00', '2016-02-15T06:00', '1958-01-01T03:00',
                      '1986-06-21T12:00'], dtype='datetime64[ms]')
    time = times[rng.integers(0, times.size, n)]
    # vertical profiles through the F2 peak: the same location above and below it
    r[:240] = 1.015 + 0.085 * rng.random(240)
    mlt[:240], lat[:240], time[:240] = 9.3, np.repeat([0.0, 28.0, -63.0], 80), times[2]

    def evaluate(order):
        ne = np.empty((4, n), dtype=np.float32)
        ne[:, order] = _native(r[order], mlt[order], lat[order], time[order], kp[order])
        return ne

    by_time = np.argsort(time, kind='stable')
    try:
        _set_shortcuts(False)
        expected = evaluate(by_time)
        _set_shortcuts(True)
        assert np.isfinite(expected).all() and (expected[0] > 0).all()
        _assert_same_densities(evaluate(by_time), expected, 'sorted by time')
        _assert_same_densities(evaluate(np.arange(n)), expected, 'times mixed')
        _assert_same_densities(evaluate(rng.permutation(n)), expected, 'shuffled')
        # changing the switch between two calls for the same time and location
        for i in range(0, n, 25):
            for on in (True, False, True, True):
                _set_shortcuts(on)
                again = np.ravel(_native(r[i], mlt[i], lat[i], time[i], kp[i]))
                _assert_same_densities(again, expected[:, i], f'point {i}, shortcuts {on}')
    finally:
        _set_shortcuts(True)
