"""
test_gcpm.py — pytest suite for GCPM package
Author: Xiangning Chu (chuxiangning_at_gmail.com)
"""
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
    with pytest.raises(ValueError, match="before 1945"):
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
