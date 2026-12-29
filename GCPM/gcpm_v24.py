"""
gcpm_v24.py — Python interface to GCPM v2.4
Author: Xiangning Chu (chuxiangning_at_gmail.com)

Provides two calling conventions:
    gcpm_v24(x, y, z, time, kp)          — SM Cartesian (primary)
    gcpm_v24.native(r, amlt, alatr, time, kp) — native dipole coordinates
"""
from __future__ import annotations

import datetime as _dt
import functools
import os
import threading
import warnings
from typing import Tuple, Union

import numpy as np
from numpy.typing import ArrayLike
from ._loader import _lib_gcpm_v24, _lib_gcpm_v24_native, _native_dir

_DensityArrays = Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]

_TimeInput = Union[np.datetime64, _dt.datetime, str]

_IRI_DIR = os.path.join(_native_dir, "iri-2020")

# The Fortran keeps all of its state in static storage and ctypes releases the
# GIL during a call, so calls into the library must not overlap.
_lib_lock = threading.Lock()


@functools.lru_cache(maxsize=None)
def _supported_date_range() -> tuple[np.datetime64, np.datetime64]:
    """
    First and last supported day, from the header of IRI's ig_rz.dat.

    The header gives the first and last month as "month,year,month,year". Both
    are usable in full: the file carries one extra month at each end for the
    interpolation between months.
    """
    with open(os.path.join(_IRI_DIR, "ig_rz.dat")) as f:
        lines = [line for line in f if line.strip()]
    m0, y0, m1, y1 = (int(v) for v in lines[1].split(",")[:4])
    first = np.datetime64(f"{y0:04d}-{m0:02d}", "M")
    last = np.datetime64(f"{y1:04d}-{m1:02d}", "M")
    return first.astype("datetime64[D]"), (last + 1).astype("datetime64[D]") - 1


@functools.lru_cache(maxsize=None)
def _last_measured_date() -> np.datetime64:
    """Date of the last Ap/F10.7 record in IRI's apf107.dat."""
    with open(os.path.join(_IRI_DIR, "apf107.dat")) as f:
        last = [line for line in f if line.strip()][-1]
    yy, month, day = int(last[0:3]), int(last[3:6]), int(last[6:9])
    year = yy + (1900 if yy >= 58 else 2000)  # the file starts in 1958
    return np.datetime64(f"{year:04d}-{month:02d}-{day:02d}", "D")


def _parse_time(time: _TimeInput) -> tuple[int, int, float]:
    """
    Convert a time value to (year, doy, ut_hours) for the C layer.

    Parameters
    ----------
    time : numpy.datetime64, datetime.datetime, or str
        UTC date and time. Strings are parsed as ISO-8601.

    Returns
    -------
    year : int
    doy : int  (1-366)
    ut : float  (decimal hours, [0, 24))
    """
    if isinstance(time, str):
        time = np.datetime64(time)
    elif isinstance(time, _dt.datetime):
        time = np.datetime64(time)

    if not isinstance(time, np.datetime64):
        raise TypeError(
            f"time must be numpy.datetime64, datetime.datetime, or ISO-8601 string, "
            f"got {type(time).__name__}."
        )

    if np.isnat(time):
        raise ValueError("time must not be NaT.")

    time = time.astype('datetime64[ms]')
    date = time.astype('datetime64[D]')
    year = int(date.astype('datetime64[Y]').astype(int)) + 1970

    first, last = _supported_date_range()
    if not (first <= date <= last):
        raise ValueError(
            f"Date {date} is outside the supported range {first} to {last}, "
            f"which is the range covered by the IRI-2020 solar index file."
        )
    if year < 2000:
        warnings.warn(
            f"Year {year} is before 2000. IRI-2020 model results may be less reliable.",
            stacklevel=3,
        )
    measured_end = _last_measured_date()
    if date > measured_end:
        warnings.warn(
            f"Measured Ap/F10.7 indices end on {measured_end}. "
            f"IRI-2020 is using predicted values for {date}.",
            stacklevel=3,
        )

    jan1 = np.datetime64(f'{year}-01-01')
    doy = int((date - jan1) / np.timedelta64(1, 'D')) + 1
    ms_since_midnight = int((time - date) / np.timedelta64(1, 'ms'))
    ut = ms_since_midnight / 3_600_000.0

    return year, doy, ut


def _validate_kp(kp: float) -> None:
    """Validate Kp index range."""
    if not (0.0 <= kp <= 9.0):
        raise ValueError(f"Kp must be between 0 and 9, got {kp}.")


def _prep_inputs(
    n: int, year: int, doy: int, ut: float, kp: float
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Broadcast year/doy/ut/kp to length-n int32/float32 arrays."""
    _year = np.full(n, year, dtype='int32')
    _doy  = np.full(n, doy,  dtype='int32')
    _ut   = np.full(n, ut,   dtype='float32')
    _kp   = np.full(n, kp,   dtype='float32')
    return _year, _doy, _ut, _kp


def gcpm_v24(
    x: ArrayLike,
    y: ArrayLike,
    z: ArrayLike,
    time: _TimeInput,
    kp: float = 1.0,
    verbose: bool = False,
) -> _DensityArrays:
    """
    Calculate GCPM v2.4 plasma densities at SM Cartesian positions.

    Parameters
    ----------
    x, y, z : float or array-like
        Solar Magnetic (SM) Cartesian coordinates in Earth radii (R_E).
    time : numpy.datetime64, datetime.datetime, or str
        UTC date and time. Strings are parsed as ISO-8601
        (e.g., '2015-03-17T12:00'). Must be within the range of the IRI-2020
        solar index file (1958-01-01 to 2027-11-30 for the shipped file).
    kp : float, optional
        Planetary Kp geomagnetic index, 0-9 (default 1.0).
    verbose : bool, optional
        Print calculation progress (default False).

    Returns
    -------
    ne, nH, nHe, nO : numpy.ndarray (float32)
        Electron, H+, He+, O+ number densities in cm^-3.
        NaN where the position is not finite or where the model's plasmapause
        search does not converge (seen for Kp <= 0.5 at L < 2).

    Raises
    ------
    ValueError
        If time or kp are out of valid range.
    TypeError
        If time is not a supported type.
    """
    year, doy, ut = _parse_time(time)
    _validate_kp(kp)

    _x = np.array([x]).flatten().astype('float32')
    _y = np.array([y]).flatten().astype('float32')
    _z = np.array([z]).flatten().astype('float32')
    if not (_x.size == _y.size == _z.size):
        raise ValueError(
            f"x, y, z must have the same size, got {_x.size}, {_y.size}, {_z.size}."
        )
    n  = int(_x.size)

    r = np.sqrt(_x**2 + _y**2 + _z**2)
    if np.any(r < 1.0):
        warnings.warn(
            "Some positions are inside Earth (r < 1 R_E). "
            "Results may be unphysical.",
            stacklevel=2,
        )

    _year, _doy, _ut, _kp = _prep_inputs(n, year, doy, ut, kp)

    ne  = np.zeros(n, dtype='float32')
    nH  = np.zeros(n, dtype='float32')
    nHe = np.zeros(n, dtype='float32')
    nO  = np.zeros(n, dtype='float32')

    with _lib_lock:
        _lib_gcpm_v24(_x, _y, _z, _year, _doy, _ut, _kp, n,
                      ne, nH, nHe, nO, int(verbose))
    return ne, nH, nHe, nO


def _gcpm_v24_native(
    r: ArrayLike,
    amlt: ArrayLike,
    alatr: ArrayLike,
    time: _TimeInput,
    kp: float = 1.0,
    verbose: bool = False,
) -> _DensityArrays:
    """
    Calculate GCPM v2.4 plasma densities in native dipole coordinates.

    Parameters
    ----------
    r : float or array-like
        Radial distance in Earth radii (R_E).
    amlt : float or array-like
        Magnetic local time in hours. Periodic: values are wrapped into
        [0, 24), so -6 is the same as 18.
    alatr : float or array-like
        Solar Magnetic latitude in radians.
    time : numpy.datetime64, datetime.datetime, or str
        UTC date and time. Strings are parsed as ISO-8601
        (e.g., '2015-03-17T12:00'). Must be within the range of the IRI-2020
        solar index file (1958-01-01 to 2027-11-30 for the shipped file).
    kp : float, optional
        Planetary Kp geomagnetic index, 0-9 (default 1.0).
    verbose : bool, optional
        Print calculation progress (default False).

    Returns
    -------
    ne, nH, nHe, nO : numpy.ndarray (float32)
        Electron, H+, He+, O+ number densities in cm^-3.
        NaN where the position is not finite or where the model's plasmapause
        search does not converge (seen for Kp <= 0.5 at L < 2).

    Raises
    ------
    ValueError
        If time or kp are out of valid range.
    TypeError
        If time is not a supported type.
    """
    year, doy, ut = _parse_time(time)
    _validate_kp(kp)

    _r     = np.array([r]).flatten().astype('float32')
    with np.errstate(invalid='ignore'):  # inf wraps to NaN
        _amlt = np.mod(np.array([amlt]).flatten().astype('float64'), 24.0).astype('float32')
    _amlt[_amlt >= 24.0] = 0.0  # float32 rounding of values just below 24
    _alatr = np.array([alatr]).flatten().astype('float32')
    if not (_r.size == _amlt.size == _alatr.size):
        raise ValueError(
            f"r, amlt, alatr must have the same size, got {_r.size}, {_amlt.size}, {_alatr.size}."
        )
    n      = int(_r.size)

    if np.any(_r < 1.0):
        warnings.warn(
            "Some positions are inside Earth (r < 1 R_E). "
            "Results may be unphysical.",
            stacklevel=2,
        )
    if np.any((_alatr < -np.pi / 2) | (_alatr > np.pi / 2)):
        warnings.warn(
            "Some alatr values are outside [-pi/2, pi/2] radians.",
            stacklevel=2,
        )

    _year, _doy, _ut, _kp = _prep_inputs(n, year, doy, ut, kp)

    ne  = np.zeros(n, dtype='float32')
    nH  = np.zeros(n, dtype='float32')
    nHe = np.zeros(n, dtype='float32')
    nO  = np.zeros(n, dtype='float32')

    with _lib_lock:
        _lib_gcpm_v24_native(_r, _amlt, _alatr, _year, _doy, _ut, _kp, n,
                             ne, nH, nHe, nO, int(verbose))
    return ne, nH, nHe, nO


# Attach native() as an attribute of gcpm_v24 for clean call syntax:
# gcpm_v24.native(r, amlt, alatr, ...)
gcpm_v24.native = _gcpm_v24_native
