"""
test_library_variants.py — the two builds of the native library, gcpm_v24.so and gcpm_v24_avx2.so
Author: Xiangning Chu (chuxiangning_at_gmail.com)
"""
import ctypes
import importlib.util
import os
import platform
import shutil

import numpy as np
import pytest

from test_gcpm import PACKAGE_DIR, _run_python

LIBRARY_FILES = {'baseline': 'gcpm_v24.so', 'avx2': 'gcpm_v24_avx2.so'}


def _library_in_use(monkeypatch, gcpm_avx2):
    """Name and path of the library that a new interpreter loads with this value of GCPM_AVX2."""
    if gcpm_avx2 is None:
        monkeypatch.delenv('GCPM_AVX2', raising=False)
    else:
        monkeypatch.setenv('GCPM_AVX2', gcpm_avx2)
    result = _run_python("from GCPM import _loader; print(_loader._lib_name); print(_loader._lib_path)")
    assert result.returncode == 0, result.stderr
    return result.stdout.splitlines()


def _this_cpu_has_avx2():
    from GCPM import _loader
    return _loader._cpu_has_avx2(_loader._lib)


@pytest.mark.skipif(not os.path.exists('/proc/cpuinfo'), reason="needs /proc/cpuinfo")
def test_cpu_detection_agrees_with_the_kernel():
    with open('/proc/cpuinfo') as f:
        flags = [line.split(':', 1)[1].split() for line in f if line.startswith('flags')]
    assert _this_cpu_has_avx2() == (platform.machine() == 'x86_64' and 'avx2' in flags[0])


@pytest.mark.parametrize('gcpm_avx2', [None, '1', '0'])
def test_library_in_use(monkeypatch, gcpm_avx2):
    built = os.path.exists(os.path.join(PACKAGE_DIR, '_native', LIBRARY_FILES['avx2']))
    if platform.machine() == 'x86_64':
        assert built, "the makefile builds the AVX2 library on x86-64"
    expected = 'avx2' if gcpm_avx2 != '0' and built and _this_cpu_has_avx2() else 'baseline'
    name, path = _library_in_use(monkeypatch, gcpm_avx2)
    assert name == expected
    assert os.path.samefile(path, os.path.join(PACKAGE_DIR, '_native', LIBRARY_FILES[expected]))


@pytest.mark.parametrize('gcpm_avx2', [None, '0'])
def test_benchmark_reports_loaded_library(monkeypatch, tmp_path, gcpm_avx2):
    name, _ = _library_in_use(monkeypatch, gcpm_avx2)
    # The benchmark writes next to the script. Keep its output out of the source tree.
    script = 'benchmark_fortran_programs.py'
    shutil.copy(os.path.join(os.path.dirname(__file__), script), tmp_path)
    result = _run_python(f"""
import runpy, sys
sys.argv = [{script!r}, '--quick']
runpy.run_path(sys.argv[0], run_name='__main__')
""", cwd=str(tmp_path))
    assert result.returncode == 0, result.stderr
    report = tmp_path / 'test_outputs' / 'quick' / 'runtime_test2.md'
    assert LIBRARY_FILES[name] in report.read_text()


def test_both_libraries_give_the_same_densities(monkeypatch, tmp_path):
    if _library_in_use(monkeypatch, None)[0] != 'avx2':
        pytest.skip("this computer does not use the AVX2 library")
    # A third of the points in the ionosphere, the rest out to 9 R_E, at all latitudes; a slice at one
    # time; both interfaces. Every value is compared by its bits.
    code = """
import sys
import warnings
import numpy as np
from GCPM import gcpm_v24, _loader
warnings.simplefilter('ignore')
rng = np.random.default_rng(7)
n = 3000
r = np.where(rng.random(n) < 0.35, 1.015 + 0.085 * rng.random(n), 1.015 + 8 * rng.random(n)**2)
mlt = 24 * rng.random(n)
lat = np.arcsin(rng.uniform(-1, 1, n))
time = np.datetime64('1958-01-01', 's') + rng.integers(0, 70 * 365 * 86400, n)
mixed = gcpm_v24.native(r, mlt, lat, time, 9 * rng.random(n))
x, y = np.meshgrid(np.arange(-7.9, 8, 0.2), np.arange(-7.9, 8, 0.2))
equator = gcpm_v24(x, y, 0.0, '2015-03-17T12:00', 3.0)
meridian = gcpm_v24(x, 0.0, y, '2003-10-30T21:00', 7.0)
np.savez({path!r}, mixed=mixed, equator=equator, meridian=meridian)
print(_loader._lib_name)
"""
    densities = {}
    for name, value in (('avx2', '1'), ('baseline', '0')):
        path = str(tmp_path / (name + '.npz'))
        monkeypatch.setenv('GCPM_AVX2', value)
        result = _run_python(code.replace('{path!r}', repr(path)))
        assert result.returncode == 0, result.stderr
        assert result.stdout.strip() == name
        densities[name] = np.load(path)
    for case in ('mixed', 'equator', 'meridian'):
        expected, actual = (densities[name][case] for name in ('baseline', 'avx2'))
        assert expected.dtype == np.float32 and (expected[0] > 0).any()
        different = expected.view(np.uint32) != actual.view(np.uint32)
        assert not different.any(), f"{case}: {different.sum()} of {different.size} values differ"


class _Library:
    """Stands in for a loaded library. None as an answer: it does not have that function."""

    def __init__(self, abi_version, cpu_has_avx2=None):
        def called(*args):
            pass
        self.setlibpath = self.GCPM_v24 = self.GCPM_v24_native = called
        if abi_version is not None:
            self.gcpm_abi_version = lambda: abi_version
        if cpu_has_avx2 is not None:
            self.gcpm_cpu_has_avx2 = lambda: cpu_has_avx2


def _import_loader(monkeypatch, tmp_path, libraries):
    """Import a copy of _loader.py from a directory with these libraries ({name: _Library})."""
    native = tmp_path / '_native'
    native.mkdir()
    for name in libraries:
        (native / LIBRARY_FILES[name]).write_text('')
    shutil.copy(os.path.join(PACKAGE_DIR, '_loader.py'), str(tmp_path))
    by_path = {str(native / LIBRARY_FILES[name]): library for name, library in libraries.items()}
    monkeypatch.setattr(ctypes, 'CDLL', lambda path: by_path[path])
    spec = importlib.util.spec_from_file_location('loader_copy', str(tmp_path / '_loader.py'))
    loader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loader)
    return loader


@pytest.mark.parametrize('built, cpu_has_avx2, gcpm_avx2, expected', [
    (True, 1, None, 'avx2'),
    (True, 1, '1', 'avx2'),
    (True, 1, '0', 'baseline'),
    (True, 0, None, 'baseline'),
    (True, 0, '1', 'baseline'),     # the variable cannot switch it on
    (True, None, None, 'baseline'),  # gcpm_v24.so from before there was an AVX2 library
    (False, 1, None, 'baseline'),
])
def test_choice_of_the_library(monkeypatch, tmp_path, built, cpu_has_avx2, gcpm_avx2, expected):
    from GCPM._loader import _ABI_VERSION
    if gcpm_avx2 is None:
        monkeypatch.delenv('GCPM_AVX2', raising=False)
    else:
        monkeypatch.setenv('GCPM_AVX2', gcpm_avx2)
    libraries = {'baseline': _Library(_ABI_VERSION, cpu_has_avx2)}
    if built:
        libraries['avx2'] = _Library(_ABI_VERSION, cpu_has_avx2)
    loader = _import_loader(monkeypatch, tmp_path, libraries)
    assert loader._lib is libraries[expected]
    assert loader._lib_name == expected
    assert loader._lib_path == str(tmp_path / '_native' / LIBRARY_FILES[expected])
    assert loader._lib_gcpm_v24 is libraries[expected].GCPM_v24


@pytest.mark.parametrize('version, found', [(None, 'no interface version'), (1, 'interface version 1')])
def test_avx2_library_from_other_sources_is_refused(monkeypatch, tmp_path, version, found):
    from GCPM._loader import _ABI_VERSION
    monkeypatch.delenv('GCPM_AVX2', raising=False)
    libraries = {'baseline': _Library(_ABI_VERSION, 1), 'avx2': _Library(version, 1)}
    with pytest.raises(ImportError) as error:
        _import_loader(monkeypatch, tmp_path, libraries)
    message = str(error.value)
    assert LIBRARY_FILES['avx2'] in message and found in message
    assert 'make -C' in message and 'pip install' in message
