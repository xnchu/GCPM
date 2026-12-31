"""
_loader.py — ctypes interface to gcpm_v24.so, or to gcpm_v24_avx2.so on CPUs with AVX2
Author: Xiangning Chu (chuxiangning_at_gmail.com)
"""
import ctypes as ct
import numpy as np
import os

# ctypes array pointer types
c_float_ptr = np.ctypeslib.ndpointer(ct.c_float, flags="C_CONTIGUOUS")
c_int_ptr   = np.ctypeslib.ndpointer(ct.c_int,   flags="C_CONTIGUOUS")

_native_dir = os.path.join(os.path.dirname(__file__), "_native")
_lib_path   = os.path.join(_native_dir, "gcpm_v24.so")

# The data path handed to IRI-2026: _native/ (not _native/iri-2026/), because
# IRI-2026 appends 'iri-2026/' and the file name itself.
_data_path = os.fsencode(_native_dir + os.sep)

# IRI-2026 builds one of its file names in a 256-character variable (filedata
# in read_data_SD, irifun.for): the data path, 'iri-2026/' and 'mcsatNN.dat'.
# A longer name is cut off without an error, the file is then not found, and
# the Fortran run-time ends the process. So the path is checked here.
_MAX_DATA_PATH_BYTES = 256 - len("iri-2026/") - len("mcsat11.dat")

if len(_data_path) > _MAX_DATA_PATH_BYTES:
    raise ImportError(
        f"GCPM is installed in a directory whose path is too long for IRI-2026. "
        f"The path of its data directory, {_native_dir + os.sep}, has {len(_data_path)} bytes "
        f"and IRI-2026 can use at most {_MAX_DATA_PATH_BYTES}. "
        f"Install GCPM in a directory with a shorter path."
    )

# The interface this file is written for: GCPM_ABI_VERSION in gcpm_core.h
_ABI_VERSION = 2


def _check_abi_version(lib, path):
    """
    Raise ImportError if the library was built from other sources than this file expects.

    An editable install keeps the old libraries when the sources are updated.
    Their functions have the same names but take other arguments, so calling them
    gives wrong densities or ends the process.
    """
    try:
        get_version = lib.gcpm_abi_version
    except AttributeError:  # GCPM 0.2.0 and before
        found = "no interface version"
    else:
        get_version.restype = ct.c_int
        get_version.argtypes = []
        version = get_version()
        if version == _ABI_VERSION:
            return
        found = f"interface version {version}"
    raise ImportError(
        f"The GCPM shared library at {path} does not match the Python code: it has "
        f"{found}, and version {_ABI_VERSION} is needed. It was probably built before GCPM was "
        f"updated. Rebuild it with: make -C {_native_dir} "
        f"or reinstall the package from its source directory with: pip install -e ."
    )


def _load_library(path):
    """Load a GCPM library and check that it belongs to this version of the package."""
    try:
        lib = ct.CDLL(path)
    except OSError as e:
        raise OSError(
            f"Cannot load GCPM shared library at {path}. "
            f"Reinstall the package with: pip install -e . "
            f"or build manually with: make -C {_native_dir}"
        ) from e
    _check_abi_version(lib, path)  # before any other call into the library
    return lib


def _cpu_has_avx2(lib):
    """Ask the library whether this CPU can run gcpm_v24_avx2.so."""
    try:
        has_avx2 = lib.gcpm_cpu_has_avx2
    except AttributeError:  # built before there was a library for AVX2
        return False
    has_avx2.restype = ct.c_int
    has_avx2.argtypes = []
    return bool(has_avx2())


# Load the shared library: gcpm_v24.so, which runs on every CPU, and in its place
# gcpm_v24_avx2.so if it was built (on x86-64 only) and the CPU has AVX2. Both give
# the same densities to the last bit; the second one is faster. GCPM_AVX2=0 in the
# environment keeps the first one. _lib_name and _lib_path tell which one is used.
_lib_name = "baseline"
_lib = _load_library(_lib_path)

_avx2_lib_path = os.path.join(_native_dir, "gcpm_v24_avx2.so")
if (os.environ.get("GCPM_AVX2") != "0" and os.path.exists(_avx2_lib_path)
        and _cpu_has_avx2(_lib)):
    _lib = _load_library(_avx2_lib_path)
    _lib_path = _avx2_lib_path
    _lib_name = "avx2"

# Set the IRI-2026 data path
_setpath = _lib.setlibpath
_setpath.restype  = None
_setpath.argtypes = [ct.c_char_p]
_setpath(ct.c_char_p(_data_path))

# SM Cartesian interface: GCPM_v24
_lib_gcpm_v24 = _lib.GCPM_v24
_lib_gcpm_v24.restype = None
_lib_gcpm_v24.argtypes = [
    c_float_ptr,  # x
    c_float_ptr,  # y
    c_float_ptr,  # z
    c_int_ptr,    # year
    c_int_ptr,    # doy
    c_int_ptr,    # ms (milliseconds of day)
    c_float_ptr,  # kp
    ct.c_int,     # n
    c_float_ptr,  # ne  (output)
    c_float_ptr,  # nH  (output)
    c_float_ptr,  # nHe (output)
    c_float_ptr,  # nO  (output)
    ct.c_int,     # verbose
]

# Native dipole interface: GCPM_v24_native
_lib_gcpm_v24_native = _lib.GCPM_v24_native
_lib_gcpm_v24_native.restype = None
_lib_gcpm_v24_native.argtypes = [
    c_float_ptr,  # r
    c_float_ptr,  # amlt
    c_float_ptr,  # alatr
    c_int_ptr,    # year
    c_int_ptr,    # doy
    c_int_ptr,    # ms (milliseconds of day)
    c_float_ptr,  # kp
    ct.c_int,     # n
    c_float_ptr,  # ne  (output)
    c_float_ptr,  # nH  (output)
    c_float_ptr,  # nHe (output)
    c_float_ptr,  # nO  (output)
    ct.c_int,     # verbose
]
