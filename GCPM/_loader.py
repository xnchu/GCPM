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

# Load shared library
try:
    _lib = ct.CDLL(_lib_path)
except OSError as e:
    raise OSError(
        f"Cannot load GCPM shared library at {_lib_path}. "
        f"Reinstall the package with: pip install -e . "
        f"or build manually with: make -C {_native_dir}"
    ) from e

# Set IRI-2020 data path: must point to _native/ (not _native/iri-2020/)
# IRI-2020 internally appends 'iri-2020/' to find data files.
_setpath = _lib.setlibpath
_setpath.restype  = None
_setpath.argtypes = [ct.c_char_p]
_setpath(ct.c_char_p((_native_dir + os.sep).encode("utf-8")))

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
