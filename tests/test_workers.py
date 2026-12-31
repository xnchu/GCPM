"""
test_workers.py — tests of the workers argument (worker processes)
Author: Xiangning Chu (chuxiangning_at_gmail.com)
"""
import os
import pickle
import signal
import subprocess
import sys
import tempfile
import threading
import time
import warnings

import numpy as np
import pytest

import GCPM
from GCPM import _workers, gcpm_v24
from GCPM._cuts import _PN, _tranhigh, divide
from GCPM.gcpm_v24 import _prepare_inputs

T0 = '2015-03-17T12:00'


def _bits(densities):
    return np.array(densities).view('u4')


def _sample(n, seed=0):
    """Positions from the ionosphere to 8 R_E at mixed times and Kp, as (x, y, z, time, kp)."""
    rng = np.random.default_rng(seed)
    r, phi, s = 1.03 + 7 * rng.random(n)**2, 2 * np.pi * rng.random(n), rng.uniform(-1, 1, n)
    c = np.sqrt(1 - s**2)
    time = np.datetime64('2005-03-01', 'ms') + rng.integers(0, 40, n) * np.timedelta64(97, 'h')
    return r * c * np.cos(phi), r * c * np.sin(phi), r * s, time, rng.choice([0.0, 2.3, 5.0, 9.0], n)


def _line(al, mlt, n, sign=1.0, time=T0, kp=2.0, lowest=1.06):
    """n points on one field line, from near the equator down to r = lowest: r, MLT, latitude, time, Kp."""
    lat = np.linspace(0.05, np.arccos(np.sqrt(lowest / al)), n)
    return (al * np.cos(lat)**2, np.full(n, mlt), sign * lat, np.full(n, time, dtype='datetime64[ms]'),
            np.full(n, kp))


def _join(*segments):
    return tuple(np.concatenate(columns) for columns in zip(*segments))


def _part(points, *args):
    return tuple(column[slice(*args)] for column in points)


def _with(points, where, r, lat):
    """The points with those at the indices replaced by one at r and lat."""
    r_, mlt, lat_, time, kp = (column.copy() for column in points)
    r_[where], lat_[where] = r, lat
    return r_, mlt, lat_, time, kp


def _cartesian(points):
    r, mlt, lat, time, kp = points
    phi = (mlt - 12.0) * np.pi / 12.0
    return r * np.cos(lat) * np.cos(phi), r * np.cos(lat) * np.sin(phi), r * np.sin(lat), time, kp


RUN_CALLS = """
import pickle, sys, warnings
import numpy as np
from GCPM import _workers, gcpm_v24
warnings.simplefilter('ignore')
name, mode = sys.argv[1:]
divide, divisions = _workers.divide, []

def naive(inputs, native, parts):  # as if no point depended on the ones before it
    n = inputs[0].size
    cuts = [n * i // parts for i in range(1, parts)]
    point = [2.0, 1.234, 0.3, *(a[0] for a in inputs[3:])]
    return cuts, [np.full(len(cuts), v, dtype=a.dtype) for v, a in zip(point, inputs)]

def counting(*args):
    result = (naive if mode == 'naive' else divide)(*args)
    divisions.append(len(result[0]))
    return result

_workers.divide = counting
if mode == 'dense':  # use nearly every allowed division
    _workers._MIN_PIECE, _workers._PIECES_PER_PROCESS = 1, 10**6
with open(name, 'rb') as f:
    calls = pickle.load(f)
densities = []
for interface, points, workers in calls:
    call = gcpm_v24.native if interface == 'native' else gcpm_v24
    divisions.append(0)
    densities.append(np.array(call(*points, workers=1 if mode == 'one' else workers)))
    if len(divisions) > len(densities):
        del divisions[-2]
with open(name + '.' + mode, 'wb') as f:
    pickle.dump((densities, divisions), f)
"""


def _run_calls(tmp_path, calls, mode):
    """
    Make the calls (interface, points, workers) in this order in a new process, because a density can
    depend on earlier calls. Returns the bits of the densities and the numbers of divisions.

    With mode 'one' all calls are made with workers=1, with 'dense' the pieces are as short as
    allowed, and with 'naive' the points are divided anywhere.
    """
    (tmp_path / 'calls').write_bytes(pickle.dumps(calls))
    options = _script(tmp_path, RUN_CALLS)
    options['args'] += ['calls', mode]
    result = subprocess.run(timeout=300, **options)
    assert result.returncode == 0, result.stderr
    densities, divisions = pickle.loads((tmp_path / f'calls.{mode}').read_bytes())
    return [_bits(d) for d in densities], divisions


def _pids():
    return [worker.process.pid for worker in _workers.get_pool().workers]


def _warm_pool(processes):
    """Make a call that needs this many worker processes; returns their pids."""
    x, y, z, time, kp = _sample(80 * processes)
    gcpm_v24(x, y, z, time, kp, workers=processes)
    assert len(_pids()) >= processes
    return _pids()


def _running(pid):
    """Whether a process exists and is not a zombie."""
    result = subprocess.run(['ps', '-o', 'stat=', '-p', str(pid)], stdout=subprocess.PIPE,
                            universal_newlines=True)
    return result.stdout.strip() not in ('',) and not result.stdout.strip().startswith('Z')


def _all_end(pids, seconds=20):
    deadline = time.monotonic() + seconds
    while any(_running(pid) for pid in pids):
        if time.monotonic() > deadline:
            return False
        time.sleep(0.05)
    return True


def _script(tmp_path, text):
    """Arguments and environment to run a script file with the package under test."""
    path = tmp_path / 'script.py'
    path.write_text(text)
    root = os.path.dirname(os.path.dirname(os.path.abspath(GCPM.__file__)))
    env = dict(os.environ, PYTHONPATH=os.pathsep.join([root, os.environ.get('PYTHONPATH', '')]))
    return dict(args=[sys.executable, str(path)], env=env, cwd=str(tmp_path), stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, universal_newlines=True)


@pytest.mark.parametrize('interface', ['cartesian', 'native'])
def test_densities_do_not_depend_on_the_number_of_workers(interface):
    x, y, z, time, kp = _sample(700)
    x[5], y[77] = np.nan, np.inf
    z = np.ma.array(z, mask=np.arange(z.size) == 200)
    call, args = gcpm_v24, (x, y, z, time, kp)
    if interface == 'native':
        call, args = gcpm_v24.native, (np.sqrt(x**2 + y**2 + z**2), 24 * np.arange(700) / 350 - 12,
                                       np.arcsin(np.linspace(-1, 1, 700)), time, kp)
    expected = call(*args)
    assert np.isnan(expected[0][[5, 77, 200]]).all() and np.isfinite(expected[0]).sum() == 697
    for workers in (1, 2, 3, np.int64(5)):
        out = call(*args, workers=workers)
        np.testing.assert_array_equal(_bits(out), _bits(expected), err_msg=str(workers))


OTHER = '2015-03-17T18:00'
CAP = dict(r=4.0, lat=1.45)        # L = 275: only the polar cap model
UNCERTAIN = dict(r=1.0, lat=0.5)   # between r = 0.999 and 1.001


def _field_line_calls():
    """Name, points of successive calls, whether they can be divided. A careless division changes many."""
    lines_l = _join(*[_line(al, 0.0, 41) for al in np.linspace(3, 9, 14)])
    lines_mlt = _join(*[_line(7.0, mlt, 41) for mlt in np.linspace(0, 23, 14)])
    line = _line(7.0, 0.0, 400)
    gaps = np.arange(400) % 10 // 3 == 1  # not at an end of the line
    ends = _join(_line(5.0, 3.0, 60), line, _line(6.0, 21.0, 60))
    ends_gaps = np.concatenate([np.zeros(60, bool), gaps, np.zeros(60, bool)])
    hemispheres = _join(*[_line(al, 0.0, 35, sign) for al in (4.0, 6.0, 7.0, 8.0) for sign in (1, -1, 1)])
    first, second = _join(lines_l, _part(line, 200)), _join(_part(line, 200, None), lines_mlt)
    conditions = _join(*[_line(7.0, 0.0, 40, time=time, kp=kp)
                         for time in (T0, OTHER) for kp in (2.0, 2.3, 1.0) for _ in range(2)])
    close = _join(*[_line(7.0 + d, 0.0, 30) for d in 4e-6 * np.arange(8)],
                  *[_line(7.0 + d, 0.0, 30) for d in 3e-4 * np.arange(8)],
                  *[_line(7.0, 5e-4 * i, 30) for i in range(8)])
    low = _join(*[_line(al, 2.0, 50, lowest=1.02) for al in (1.2, 1.25, 1.3, 2.0, 1.2, 3.0)])
    return [
        ('one line', [line], False),
        ('lines of different L', [lines_l], True),
        ('lines of different MLT', [lines_mlt], True),
        ('NaN in the line', [_with(ends, ends_gaps, np.nan, 0.0)], True),
        ('polar cap points in the line', [_with(ends, ends_gaps, **CAP)], True),
        ('points inside the Earth in the line', [_with(ends, ends_gaps, 0.5, 0.0)], True),
        ('uncertain points in the line', [_with(ends, ends_gaps, **UNCERTAIN)], True),
        ('only NaN between two lines',
         [_with(_join(lines_l, lines_mlt), slice(300, 800), np.nan, 0.0)], True),
        ('both hemispheres', [hemispheres], True),
        ('a line continued in the next call', [first, second, first], True),
        ('other time and Kp on the same line', [conditions], True),
        ('lines close to each other', [close, _join(close, lines_l)], None),
        ('below and above the F2 peak', [low], True),
    ]


@pytest.mark.parametrize('interface', ['native', 'cartesian'])
def test_points_that_share_a_field_line(tmp_path, interface):
    # The model keeps the fit of a field line for the next point on it, and the fit depends a little
    # on the point it was made for. All calls are made in one process, so that they also depend on
    # each other, once with workers=1 and once with several.
    convert = (lambda points: points) if interface == 'native' else _cartesian
    calls, names, divisible = [], [], []
    for name, parts, can_divide in _field_line_calls():
        for workers in (2, 3, 8):
            for i, points in enumerate(parts):
                calls.append((interface, convert(points), workers))
                names.append(f'{name}, call {i}, {workers} workers')
                divisible.append(can_divide)
            # what the calls leave in this process: the same line goes on, without workers
            calls.append((interface, convert(_part(_with(parts[-1], slice(0), 0.0, 0.0), -5, None)), 1))
            names.append(f'after {name}, {workers} workers')
            divisible.append(False)
    expected, _ = _run_calls(tmp_path, calls, 'one')
    out, divisions = _run_calls(tmp_path, calls, 'several')
    for a, e, name, division, can_divide in zip(out, expected, names, divisions, divisible):
        assert np.array_equal(a, e), (name, int((a != e).sum()))
        if can_divide is not None:
            assert (division >= 2) == can_divide, (name, division)
    # the comparison would show a wrong division
    out, _ = _run_calls(tmp_path, calls, 'naive')
    changed = {name.split(',')[0] for a, e, name in zip(out, expected, names) if not np.array_equal(a, e)}
    assert {'one line', 'lines of different L', 'lines of different MLT', 'NaN in the line',
            'polar cap points in the line', 'both hemispheres'} <= changed, changed


def _random_track(rng):
    """Some hundred points from random segments of field lines, some of them continued later."""
    lines = [dict(al=al, mlt=mlt, time=time, kp=kp, sign=sign) for al, mlt, time, kp, sign in zip(
        rng.choice([1.3, 2.0, 4.0, 7.0, 9.7, 12.0, 25.0], 5), rng.choice([0.0, 23.9999, 6.0, 15.5], 5),
        rng.choice([T0, OTHER, '2009-06-20T03:00'], 5), rng.choice([1.0, 2.0, 7.3], 5), rng.choice([-1, 1], 5))]
    segments = []
    while sum(segment[0].size for segment in segments) < 700:
        line = dict(lines[rng.integers(5)])
        line['al'] += rng.choice([0.0, 0.0, 6e-6, 3e-5, 9e-4, 1.1e-3, 0.02])
        line['mlt'] += rng.choice([0.0, 0.0, 1e-6, 9e-4, 1.1e-3, 0.02])
        line['sign'] *= rng.choice([1, 1, -1])
        points = _line(n=200, **line)
        if rng.random() < 0.3:
            points = _part(points, None, None, -1)
        start = rng.integers(0, 190)
        points = _part(points, start, start + rng.integers(1, 60))
        gaps = rng.random(points[0].size) < rng.choice([0.0, 0.0, 0.1, 0.9])
        points = _with(points, gaps, *[(np.nan, 0.0), (4.0, 1.45), (0.5, 0.0), (1.0, 0.5)][rng.integers(4)])
        segments.append(points)
    return _join(*segments)


@pytest.mark.parametrize('seed', range(4))
def test_random_segments_of_field_lines(tmp_path, seed):
    rng = np.random.default_rng(seed)
    calls = []
    for _ in range(8):
        interface, points = rng.choice(['native', 'cartesian']), _random_track(rng)
        calls.append((interface, points if interface == 'native' else _cartesian(points),
                      int(rng.choice([1, 2, 3, 5]))))
    expected, _ = _run_calls(tmp_path, calls, 'one')
    out, divisions = _run_calls(tmp_path, calls, 'several')
    assert [int((a != e).sum()) for a, e in zip(out, expected)] == [0] * len(calls)
    assert max(divisions) >= 2


def test_table_of_the_polar_cap_boundary_is_that_of_the_fortran():
    path = os.path.join(os.path.dirname(GCPM.__file__), '_native', 'gcpm', 'gcpm_v24.for')
    if not os.path.exists(path):
        pytest.skip("the Fortran sources are not installed")
    with open(path) as f:
        lines = f.read().splitlines()
    first = next(i for i, line in enumerate(lines) if 'DATA PN/' in line)
    text = ''
    for line in lines[first:]:  # fixed form: columns 7 to 72, blanks have no meaning
        text += line[6:72].replace(' ', '')
        if line.rstrip().endswith('/'):
            break
    values = np.array([float(v) for v in text.split('/')[1].split(',')])
    assert values.size == 720
    np.testing.assert_array_equal(_PN, values.reshape(10, 72))


def _below(value):
    return np.nextafter(np.float32(value), np.float32(0))


# MLT and Kp: the ends and nodes of the table (every 1/3 h), between them, and Kp just below a
# whole number, where kp + 1 is rounded up in real*4
BOUNDARY = [(0.0, 0.0), (0.0, 9.0), (1 / 3, 2.0), (5.0, 2.7), (8.1, 9.0), (12.5, 0.4), (13.0, 0.0),
            (13.3, _below(1)), (20.0, _below(2)), (6.0, _below(8)), (6.0, _below(3)), (23.7, 3.3),
            (23.99, 5.5), (23.9999, 1.0)]


@pytest.mark.parametrize('mlt, kp', BOUNDARY)
def test_polar_cap_boundary_is_that_of_the_library(mlt, kp):
    # Beyond tranhigh the trough model is left out. Its weight there is still 0.1%, so the density
    # at a fixed r has a jump, which stands out if L goes in steps of 0.001.
    expected = _tranhigh(np.array([mlt]), np.array([kp], dtype='f4'))[0]
    al = expected + np.arange(-300, 301) * 1e-3
    ne = gcpm_v24.native(3.0, mlt, np.arccos(np.sqrt(3.0 / al)), T0, kp)[0].astype('f8')
    jumps = np.abs(np.diff(np.log(ne)))
    i = jumps.argmax()
    assert jumps[i] > 3 * np.sort(jumps)[-2]
    assert abs(0.5 * (al[i] + al[i + 1]) - expected) < 0.002


def _random_track_at_the_boundary(rng):
    """Some hundred points on field lines at tranhigh, where the kind of a point changes, and others."""
    segments = []
    mlt, kp = BOUNDARY[rng.integers(len(BOUNDARY))]
    while sum(segment[0].size for segment in segments) < 500:
        if rng.random() < 0.4:
            mlt, kp = BOUNDARY[rng.integers(len(BOUNDARY))]
        if rng.random() < 0.1:
            mlt, kp = 24 * rng.random(), 9 * rng.random()
        tranhigh = _tranhigh(np.array([mlt]), np.array([kp], dtype='f4'))[0]
        n = rng.integers(1, 20)
        offset = rng.choice([-0.05, 0.0, 0.05]) + rng.choice([-1, 1]) * rng.choice([0.0, 1e-5, 1e-4, 1e-3, 0.01])
        # points of one field line, or each at a little different L across the boundary
        al = tranhigh + (offset if rng.random() < 0.6 else rng.uniform(-0.08, 0.08, n))
        al = np.full(n, 7.0) if rng.random() < 0.2 else np.full(n, al)
        r = rng.uniform(1.05, 6.0, n)
        segments.append((r, np.full(n, mlt), rng.choice([-1, 1]) * np.arccos(np.sqrt(r / al)),
                         np.full(n, rng.choice([T0, T0, T0, OTHER]), dtype='datetime64[ms]'), np.full(n, kp)))
    return _join(*segments)


@pytest.mark.parametrize('seed', range(3))
def test_random_segments_at_the_polar_cap_boundary(tmp_path, seed):
    rng = np.random.default_rng(100 + seed)
    calls = []
    for _ in range(6):
        interface, points = rng.choice(['native', 'cartesian']), _random_track_at_the_boundary(rng)
        calls.append((interface, points if interface == 'native' else _cartesian(points), 3))
    expected, _ = _run_calls(tmp_path, calls, 'one')
    out, divisions = _run_calls(tmp_path, calls, 'dense')
    assert [int((a != e).sum()) for a, e in zip(out, expected)] == [0] * len(calls)
    assert min(divisions) >= 2 and sum(divisions) > 60


def test_divisions_are_between_different_field_lines():
    line, other = _line(7.0, 0.0, 100), _line(7.0, 3.0, 100)
    both = _with(_join(line, other), slice(95, 105), np.nan, 0.0)

    def cuts(points, parts):
        inputs = _prepare_inputs({name: a.astype('f4') for name, a in zip('ral', points[:3])},
                                 points[3], points[4], 0)
        return divide(inputs, True, parts)

    assert cuts(line, 50) == ([], [])
    places, warm_up = cuts(both, 200)
    assert places == list(range(95, 106))  # the NaN points can go to either side
    r, mlt, lat, year, doy, ms, kp = warm_up
    assert np.all(r == 2) and np.all(mlt == 15) and np.all(lat == np.float32(0.3))
    assert set(zip(year, doy, ms, kp)) == {(2015, 76, 43200000, 2.0)}
    assert cuts(_with(both, 100, **UNCERTAIN), 200) == ([], [])
    assert cuts(_with(both, slice(100), np.nan, 0.0), 200) == ([], [])
    assert [cuts(_join(line, _line(7.0, 23.9995, 9)), 50)[0], cuts(_join(line, _line(7.0, 23.99, 9)), 50)[0]
            ] == [[], [100]]


def test_shapes_and_arrays_with_workers():
    x = np.linspace(1.5, 7.0, 60).reshape(3, 1, 20)
    for args, shape in (((np.asfortranarray(x), [[0.0], [1.0]], 0.0, T0, 2.0), (3, 2, 20)),
                        ((4.0, 0.0, 0.0, T0, np.linspace(0, 9, 90)), (90,)),
                        ((x[:, 0, :3], 0.0, 0.0, T0), (3, 3)),   # too few points to divide
                        (([2.0, 3.0, 4.0], 0.0, 0.0, T0), (3,)),
                        ((4.0, 0.0, 0.0, T0), (1,)), (([], 0.0, 0.0, T0), (0,))):
        out, expected = gcpm_v24(*args, workers=4), gcpm_v24(*args)
        assert isinstance(out, tuple) and len(out) == 4
        for a, e in zip(out, expected):
            assert a.shape == e.shape == shape and a.dtype == np.float32
            assert a.flags.c_contiguous and a.flags.writeable and a.base is None
            np.testing.assert_array_equal(_bits(a), _bits(e))


@pytest.mark.parametrize('call', [gcpm_v24, gcpm_v24.native])
def test_workers_must_be_a_positive_integer(call):
    for x in (3.0, []):  # also without points
        for workers in (True, np.True_, 2.0, '2', None, [2]):
            with pytest.raises(TypeError, match="^workers must be an integer"):
                call(x, 0.0, 0.0, T0, workers=workers)
        for workers in (0, -1, np.int32(0)):
            with pytest.raises(ValueError, match="^workers must be at least 1"):
                call(x, 0.0, 0.0, T0, workers=workers)


def test_warnings_and_errors_are_those_of_the_caller():
    x = np.linspace(0.5, 4.0, 200)
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        gcpm_v24(x, 0.0, 0.0, '1990-01-01', workers=2)
    assert [("before 2000" in str(m.message), "inside Earth" in str(m.message)) for m in w] == [
        (True, False), (False, True)]
    assert all(m.filename == __file__ for m in w)
    with pytest.raises(ValueError, match="Kp must be"):
        gcpm_v24(x, 0.0, 0.0, T0, kp=10.0, workers=2)


def test_workers_are_kept_and_added_and_few_points_need_none():
    first = _warm_pool(2)
    assert _warm_pool(2) == first
    more = _warm_pool(len(first) + 1)
    assert more[:-1] == first
    _workers.get_pool().close()
    assert _pids() == [] and not any(_running(pid) for pid in more)
    gcpm_v24([3.0, 4.0], 0.0, 0.0, T0, workers=8)
    assert _pids() == []
    gcpm_v24(np.linspace(2, 6, 5 * 32), 0.0, 0.0, T0, workers=8)
    assert len(_pids()) == 4  # five parts, of which the caller calculates the halves of two


def test_worker_imports_the_same_package():
    _warm_pool(2)
    files = _workers.get_pool().about()
    assert len(files) >= 2
    assert all(os.path.samefile(file, GCPM.__file__) for file in files), files


def test_dead_worker_raises_once():
    x, y, z, time, kp = _sample(300)
    expected = gcpm_v24(x, y, z, time, kp)
    pids = _warm_pool(3)
    os.kill(pids[1], signal.SIGKILL)
    with pytest.raises(RuntimeError, match=f"worker process .pid {pids[1]}. was ended by signal 9"):
        gcpm_v24(x, y, z, time, kp, workers=3)
    assert _pids() == [] and not any(_running(pid) for pid in pids)
    np.testing.assert_array_equal(_bits(gcpm_v24(x, y, z, time, kp, workers=3)), _bits(expected))


@pytest.mark.parametrize('command, message', [
    ("import sys; sys.stdin.buffer.read(20); sys.exit('Fortran runtime error: no such file')",
     "ended with status 1.*\nFortran runtime error: no such file"),
    ("print('x' * 30, flush=True); input()", "malformed reply"),
    ("import struct, sys; sys.stdin.buffer.read(16); "
     "sys.stdout.buffer.write(struct.pack('=4sIQ', b'GCPM', 0, 8) + b'8 bytes.'); "
     "sys.stdout.flush(); sys.stdin.read()", "malformed reply .8 bytes, not"),
])
def test_failing_worker_is_reported(monkeypatch, command, message):
    x, y, z, time, kp = _sample(300)
    _workers.get_pool().close()
    with monkeypatch.context() as patch:
        patch.setattr(_workers, '_COMMAND', command)
        with pytest.raises(RuntimeError, match=message):
            gcpm_v24(x, y, z, time, kp, workers=2)
    assert _pids() == []
    assert np.isfinite(gcpm_v24(x, y, z, time, kp, workers=2)).all()


def test_output_of_the_library_does_not_reach_the_protocol(monkeypatch):
    x, y, z, time, kp = _sample(300)
    expected = gcpm_v24(x, y, z, time, kp)
    _workers.get_pool().close()
    # as Fortran or C would write: to the file descriptor, before and during the calculations
    noisy = ("import os; import GCPM._workers as w; evaluate = w._call_library; "
             "w._call_library = lambda *a: (os.write(1, b'printed by the library'), evaluate(*a))[1]; "
             "from GCPM._workers")
    with monkeypatch.context() as patch:
        patch.setattr(_workers, '_COMMAND', _workers._COMMAND.replace("from GCPM._workers", noisy))
        out = gcpm_v24(x, y, z, time, kp, workers=2)
    np.testing.assert_array_equal(_bits(out), _bits(expected))
    stderr = _workers.get_pool().workers[0].stderr
    assert b'printed by the library' in os.pread(stderr.fileno(), 1000, 0)
    _workers.get_pool().close()


def test_progress(capfd):
    x = np.linspace(2, 6, 400)
    gcpm_v24(x, 0.0, 0.0, T0, workers=2)
    assert capfd.readouterr() == ('', '')
    gcpm_v24(x, 0.0, 0.0, T0, verbose=True, workers=2)
    out, err = capfd.readouterr()
    lines = out.split('\rCalculating ')
    assert err == '' and lines[0] == '' and lines[-1] == '100.00%\n'
    percent = [float(line.strip()[:-1]) for line in lines[1:]]
    assert len(percent) > 3 and percent == sorted(percent) and 0 < percent[0] < percent[-1] == 100


@pytest.mark.parametrize('broken', ['no interpreter', 'wrong interpreter', 'no temporary directory'])
def test_workers_that_cannot_be_started(monkeypatch, tmp_path, broken):
    x, y, z, time, kp = _sample(300)
    _workers.get_pool().close()
    with monkeypatch.context() as patch:
        if broken == 'no temporary directory':
            patch.setattr(tempfile, 'tempdir', str(tmp_path / 'missing'))
        else:
            path = None if broken == 'no interpreter' else str(tmp_path / 'missing')
            patch.setattr(sys, 'executable', path)
        for _ in range(2):
            with pytest.raises(RuntimeError, match="^GCPM could not start its worker processes: ") as info:
                gcpm_v24(x, y, z, time, kp, workers=2)
            assert isinstance(info.value.__cause__, OSError)
    assert _pids() == []
    assert np.isfinite(gcpm_v24(x, y, z, time, kp, workers=2)).all()


def test_interrupts_while_the_workers_are_started_leave_nothing(tmp_path):
    # Ctrl-C at any moment, most of them in the subprocess and tempfile modules. A timer signal
    # stands in for it. Some interrupts come again while the workers are being ended. Not with
    # Python 3.8 and 3.9: there an interrupt at the end of a "with lock:" can leave the lock held.
    options = _script(tmp_path, """
import os, random, signal, subprocess, sys
import numpy as np
from GCPM import _workers, gcpm_v24
args = np.linspace(2, 6, 1000), 0.0, 0.0, '2015-03-17T12:00'
expected = np.array(gcpm_v24(*args))

def interrupt(*_):
    raise KeyboardInterrupt

def left():
    children = subprocess.run(['ps', '-o', 'stat=,comm=', '--ppid', str(os.getpid())], stdout=subprocess.PIPE)
    return (len(os.listdir('/proc/self/fd')), len(children.stdout.splitlines()), len(os.listdir('tmp')))

before = left()
signal.signal(signal.SIGALRM, interrupt)
random.seed(1)
interrupted = 0
again = [0, 0.001] if sys.version_info >= (3, 10) else [0]
for i in range(150):
    try:
        try:
            signal.setitimer(signal.ITIMER_REAL, random.uniform(1e-4, 0.012), random.choice(again))
            gcpm_v24(*args, workers=3)
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
    except KeyboardInterrupt:
        interrupted += 1
    signal.setitimer(signal.ITIMER_REAL, 0)
    if i % 30 == 0:
        assert np.array_equal(gcpm_v24(*args, workers=3), expected)
_workers.get_pool().close()
assert left() == before, (before, left())
print(interrupted)
""")
    (tmp_path / 'tmp').mkdir()
    options['env']['TMPDIR'] = str(tmp_path / 'tmp')
    if not os.path.isdir('/proc/self/fd'):
        pytest.skip("needs /proc")
    result = subprocess.run(timeout=120, **options)
    # Python itself prints and ignores an interrupt that comes in a __del__, so stderr may have text
    assert result.returncode == 0, result.stderr
    assert int(result.stdout) > 100


def test_interrupt_while_the_workers_are_ended(monkeypatch):
    x, y, z, time, kp = _sample(300)
    expected = _bits(gcpm_v24(x, y, z, time, kp))
    pids = _warm_pool(3)
    original = _workers._Worker.close

    def interrupted(worker):
        original(worker)
        raise KeyboardInterrupt

    os.kill(pids[0], signal.SIGKILL)
    with monkeypatch.context() as patch:
        patch.setattr(_workers._Worker, 'close', interrupted)
        with pytest.raises(KeyboardInterrupt):
            gcpm_v24(x, y, z, time, kp, workers=3)
    assert np.array_equal(_bits(gcpm_v24(x, y, z, time, kp, workers=3)), expected)
    assert not set(_pids()) & set(pids) and not any(_running(pid) for pid in pids)


def test_threads_do_not_mix_replies():
    jobs = [_sample(300, seed) for seed in range(4)]
    expected = [_bits(gcpm_v24(*job)) for job in jobs]
    wrong = []

    def run(i):
        for _ in range(5):
            if not np.array_equal(_bits(gcpm_v24(*jobs[i], workers=2 + i % 2)), expected[i]):
                wrong.append(i)
        done.append(i)

    done = []
    threads = [threading.Thread(target=run, args=(i,)) for i in range(len(jobs))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(done) == [0, 1, 2, 3] and wrong == []


def test_forked_child_starts_its_own_workers(tmp_path):
    # in a script, because a child of pytest would have the files and the state of pytest
    result = subprocess.run(timeout=120, **_script(tmp_path, """
import os
import numpy as np
from GCPM import _workers, gcpm_v24
x = np.linspace(1.5, 7, 300)
args = x, 0.0, 0.0, '2015-03-17T12:00', 2.0
def pids():
    return [w.process.pid for w in _workers.get_pool().workers]
expected = np.array(gcpm_v24(*args))
def check():
    assert np.array_equal(gcpm_v24(*args, workers=2), expected)
check()
parents = pids()
assert len(parents) == 2
child = os.fork()
if child == 0:
    assert pids() == []
    check()
    print('child', *pids(), flush=True)
    assert not set(pids()) & set(parents)
    raise SystemExit(0)  # with the atexit functions
assert os.waitpid(child, 0)[1] == 0
check()
assert pids() == parents
print('parent', *parents)
"""))
    assert result.returncode == 0 and result.stderr == '', result.stderr
    (name, *child), (_, *parent) = (line.split() for line in result.stdout.splitlines())
    assert name == 'child' and len(child) == len(parent) == 2
    assert _all_end(child + parent)


SCRIPT = """
import sys, time
import numpy as np
from GCPM import _workers, gcpm_v24
ne, *_ = gcpm_v24(np.linspace(2, 6, 300), 0.0, 0.0, '2015-03-17T12:00', workers=4)
assert np.isfinite(ne).all()
print(*[w.process.pid for w in _workers.get_pool().workers], flush=True)
"""


@pytest.mark.parametrize('end', ['', "raise SystemExit(3)", "raise ValueError('error in the script')"])
def test_script_without_main_guard_leaves_no_process(tmp_path, end):
    result = subprocess.run(timeout=120, **_script(tmp_path, SCRIPT + end))
    assert result.returncode == {'': 0, 'raise SystemExit(3)': 3}.get(end, 1), result.stderr
    assert ('error in the script' in result.stderr) if 'ValueError' in end else result.stderr == ''
    pids = result.stdout.split()
    assert len(pids) == 4 and _all_end(pids)


def test_workers_end_when_the_caller_is_killed(tmp_path):
    with subprocess.Popen(**_script(tmp_path, SCRIPT + "time.sleep(100)")) as process:
        try:
            pids = process.stdout.readline().split()
            assert len(pids) == 4 and all(_running(pid) for pid in pids), process.stderr.read()
        finally:
            process.kill()
    assert _all_end(pids)


def test_interrupted_call_ends_its_workers(tmp_path):
    # Ctrl-C reaches the caller and its workers. The caller ends them and raises KeyboardInterrupt,
    # and the next call works.
    with subprocess.Popen(start_new_session=True, **_script(tmp_path, SCRIPT + """
x = np.tile(np.linspace(2, 6, 1000), 100)
try:
    print('calling', flush=True)
    while True:
        gcpm_v24(x, 0.0, 0.0, '2015-03-17T12:00', workers=2)
except KeyboardInterrupt:
    assert _workers.get_pool().workers == []
    assert np.array_equal(gcpm_v24(x[:500], 0.0, 0.0, '2015-03-17T12:00', workers=2),
                          gcpm_v24(x[:500], 0.0, 0.0, '2015-03-17T12:00'))
    print('completed', flush=True)
""")) as process:
        try:
            pids = process.stdout.readline().split()
            assert process.stdout.readline() == 'calling\n'
            time.sleep(0.5)
            os.killpg(process.pid, signal.SIGINT)
            out, err = process.communicate(timeout=60)
        finally:
            process.kill()
    assert out == 'completed\n' and err == '' and process.returncode == 0, err
    assert _all_end(pids)


def test_plots_pass_workers_on(monkeypatch):
    matplotlib = pytest.importorskip("matplotlib")
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from GCPM import plot_equatorial, plot_meridian
    seen = []

    def spy(*args, **kwargs):
        seen.append(kwargs['workers'])
        return gcpm_v24(*args, **kwargs)

    monkeypatch.setattr(plot_equatorial, 'gcpm_v24', spy)
    monkeypatch.setattr(plot_meridian, 'gcpm_v24', spy)
    for plot in (lambda **kw: plot_equatorial.plot_equator_slice(T0, Rmax=4.0, dR=0.5, **kw),
                 lambda **kw: plot_meridian.plot_meridian_slice(6.0, T0, Rmax=4.0, dR=0.5, **kw)):
        one, two = plot(), plot(workers=2)
        for a, b in zip(one.axes, two.axes):
            for p, q in zip(a.collections, b.collections):
                np.testing.assert_array_equal(np.ma.filled(p.get_array(), -1), np.ma.filled(q.get_array(), -1))
        plt.close('all')
    assert seen == [1, 2, 1, 2]
