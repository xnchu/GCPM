"""
test_gcpm.py — pytest suite for GCPM package
Author: Xiangning Chu (chuxiangning_at_gmail.com)
"""
import os
import subprocess
import sys
import warnings

import numpy as np
import pytest

TIME = np.datetime64('2015-06-01T12:00')
KP   = 1.0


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

# (r, mlt, lat_deg, time, kp) -> (ne, nH, nHe, nO). Each row was computed by the
# library as released in 0.1.0, one point per fresh process, so the values do not
# contain any effect of an earlier evaluation.
PINNED = {
    'inner plasmasphere, noon':     ((2.0, 12, 0, T0, 2.0), (5325.042, 4917.732, 380.6828, 26.62763)),
    'inner plasmasphere, midnight': ((2.5, 0, 0, T0, 2.0), (2012.648, 1883.518, 119.0668, 10.06331)),
    'inner plasmasphere, L=4':      ((4.0, 12, 0, T0, 2.0), (118.5045, 113.9884, 3.923571, 0.5925225)),
    'plasmapause, dusk':            ((5.0, 18, 0, T0, 2.0), (24.23172, 23.56959, 0.5409695, 0.1211586)),
    'trough, night':                ((6.0, 1, 0, T0, 5.0), (0.3164465, 0.310118, 0.004746218, 0.001582232)),
    'polar cap, north':             ((4.0, 12, 80, T0, 2.0), (3.533801, 3.516132, 0.0, 0.01766901)),
    'polar cap, south':             ((3.0, 3, -80, T0, 4.0), (7.487924, 7.450484, 0.0, 0.03743966)),
    'trough to cap transition':     ((2.0, 12, 72, T0, 2.0), (3993.87, 3688.518, 285.3805, 19.97116)),
    '300 km, equator':              ((1.047, 12, 0, T0, 2.0), (1533310., 40859.5, 0.0, 1492451.)),
    '600 km, night':                ((1.094, 22, 40, T0, 2.0), (139530., 60648.47, 1770.186, 77111.34)),
    '800 km, south':                ((1.1256, 8, -50, T0, 2.0), (40897.45, 31122.75, 1581.896, 8192.803)),
    'mid latitude, south':          ((2.0, 15, -35, T0, 2.0), (1134.376, 1047.609, 81.09563, 5.672397)),
    'field line, night':            ((2.2, 23, 30, T0, 2.0), (3181.85, 2954.993, 210.9476, 15.90971)),
    'solar minimum, south night':   ((1.8, 2, -40, '2009-01-10T03:00', 1.0),
                                     (935.9951, 890.6263, 40.68703, 4.68172)),
    'storm':                        ((4.0, 20, 0, '2003-10-30T03:00', 8.0),
                                     (1.743686, 1.576984, 0.157983, 0.00871843)),
}


def _native(r, mlt, lat_deg, time, kp):
    from GCPM import gcpm_v24
    return np.array(gcpm_v24.native(r, mlt, np.radians(lat_deg), time, kp=kp))


def _run_python(code):
    """Run code in a new interpreter, so that a crash cannot take pytest down."""
    env = dict(os.environ)
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    env['PYTHONPATH'] = os.pathsep.join([root, env.get('PYTHONPATH', '')])
    return subprocess.run([sys.executable, '-c', code], env=env, timeout=120,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)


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
    np.testing.assert_allclose(_native(*point)[0], 5150.83, rtol=1e-3)


def test_polar_cap_call_at_other_time_has_no_effect():
    point = (4.0, 12, 0, '2014-03-17T12:00', 2.0)
    before = _native(*point)
    _native(5.0, 12, 80, '2009-01-10T03:00', 2.0)
    after = _native(*point)
    np.testing.assert_array_equal(after, before)
    np.testing.assert_allclose(after[2], 5.076010, rtol=1e-3)


@pytest.mark.parametrize('date', ['1946-06-01T12:00', '1957-12-31T23:59', '2027-12-01T00:00',
                                  '2035-06-01T12:00'])
def test_out_of_range_date_raises_and_leaves_later_calls_alone(date):
    from GCPM import gcpm_v24
    with pytest.raises(ValueError, match="1958-01-01 to 2027-11-30"):
        gcpm_v24(3.0, 0.0, 0.0, date)
    with pytest.raises(ValueError, match="1958-01-01 to 2027-11-30"):
        gcpm_v24.native(3.0, 12.0, 0.0, date)
    ne, *_ = gcpm_v24(4.0, 0.0, 0.0, T0, kp=2.0)
    np.testing.assert_allclose(ne, 118.504486, rtol=1e-3)


@pytest.mark.filterwarnings('ignore')
@pytest.mark.parametrize('date', ['1958-01-01T00:00', '2027-11-30T23:59:59.999'])
def test_first_and_last_supported_dates_are_finite(date):
    out = _native([3.0, 3.0, 1.05, 4.0], [0, 12, 6, 12], [0, 0, 30, 80], date, 2.0)
    assert np.all(np.isfinite(out)) and np.all(out[0] > 0)


def test_date_after_measured_indices_warns_once():
    from GCPM import gcpm_v24
    for call in (gcpm_v24, gcpm_v24.native):
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            call([3.0, 4.0], [0.0, 0.0], [0.0, 0.0], '2026-06-01T12:00')
        assert len(w) == 1
        assert issubclass(w[0].category, UserWarning)
        assert "2025-08-18" in str(w[0].message)
        assert w[0].filename == __file__


def test_last_measured_date_does_not_warn():
    from GCPM import gcpm_v24
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        gcpm_v24(3.0, 0.0, 0.0, '2025-08-18T12:00')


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


mpl = pytest.importorskip("matplotlib")
mpl.use("Agg")


def test_plot_equator_slice_returns_figure():
    import matplotlib.figure

    from GCPM import plot_equator_slice

    fig = plot_equator_slice('2015-06-01T12:00', kp=1.0, Rmax=6.0, dR=0.2)
    assert isinstance(fig, matplotlib.figure.Figure)


def test_plot_equator_slice_saves_png():
    from GCPM import plot_equator_slice
    import os
    outdir = os.path.join(os.path.dirname(__file__), "test_outputs")
    os.makedirs(outdir, exist_ok=True)
    outfile = os.path.join(outdir, "eq_slice.png")
    fig = plot_equator_slice('2015-06-01T12:00', kp=1.0, Rmax=6.0, dR=0.5)
    fig.savefig(outfile)
    assert os.path.exists(outfile)


def test_plot_meridian_slice_returns_figure():
    import matplotlib.figure

    from GCPM import plot_meridian_slice

    fig = plot_meridian_slice(12.0, '2015-06-01T12:00', kp=1.0, Rmax=6.0, dR=0.5)
    assert isinstance(fig, matplotlib.figure.Figure)


def test_plot_meridian_slice_saves_png():
    from GCPM import plot_meridian_slice
    import os
    outdir = os.path.join(os.path.dirname(__file__), "test_outputs")
    os.makedirs(outdir, exist_ok=True)
    outfile = os.path.join(outdir, "mer_slice.png")
    fig = plot_meridian_slice(12.0, '2015-06-01T12:00', kp=1.0, Rmax=6.0, dR=0.5)
    fig.savefig(outfile)
    assert os.path.exists(outfile)
