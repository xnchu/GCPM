"""
_loader.py — ctypes interface to gcpm_v24.so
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
        f"GCPM is installed in a directory whose path is too long for IRI-2020. "
        f"The path of its data directory, {_native_dir + os.sep}, has {len(_data_path)} bytes "
        f"and IRI-2020 can use at most {_MAX_DATA_PATH_BYTES}. "
        f"Install GCPM in a directory with a shorter path."
    )

# Load shared library
try:
    _lib = ct.CDLL(_lib_path)
except OSError as e:
    raise OSError(
        f"Cannot load GCPM shared library at {_lib_path}. "
        f"Reinstall the package with: pip install -e . "
        f"or build manually with: make -C {_native_dir}"
    ) from e

# Set the IRI-2020 data path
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
