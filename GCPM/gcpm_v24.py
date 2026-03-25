"""
gcpm_v24.py — Python interface to GCPM v2.4
Author: Xiangning Chu (chuxiangning_at_gmail.com)

Provides two calling conventions:
    gcpm_v24(x, y, z, time, kp)          — SM Cartesian (primary)
    gcpm_v24.native(r, amlt, alatr, time, kp) — native dipole coordinates
"""
from __future__ import annotations

import datetime as _dt
import warnings
from typing import Tuple, Union

import numpy as np
from numpy.typing import ArrayLike
from ._loader import _lib_gcpm_v24, _lib_gcpm_v24_native

_DensityArrays = Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]

_TimeInput = Union[np.datetime64, _dt.datetime, str]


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

    if year < 1945:
        raise ValueError(
            f"Year {year} is before 1945. IGRF coefficients are not available before 1945."
        )
    if year < 2000:
        warnings.warn(
            f"Year {year} is before 2000. IRI-2020 model results may be less reliable.",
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
        (e.g., '2015-03-17T12:00').
    kp : float, optional
        Planetary Kp geomagnetic index, 0-9 (default 1.0).
    verbose : bool, optional
        Print calculation progress (default False).

    Returns
    -------
    ne, nH, nHe, nO : numpy.ndarray (float32)
        Electron, H+, He+, O+ number densities in cm^-3.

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
        Magnetic local time in hours (0-24).
    alatr : float or array-like
        Solar Magnetic latitude in radians.
    time : numpy.datetime64, datetime.datetime, or str
        UTC date and time. Strings are parsed as ISO-8601
        (e.g., '2015-03-17T12:00').
    kp : float, optional
        Planetary Kp geomagnetic index, 0-9 (default 1.0).
    verbose : bool, optional
        Print calculation progress (default False).

    Returns
    -------
    ne, nH, nHe, nO : numpy.ndarray (float32)
        Electron, H+, He+, O+ number densities in cm^-3.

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
    _amlt  = np.array([amlt]).flatten().astype('float32')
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
    if np.any((_amlt < 0.0) | (_amlt > 24.0)):
        warnings.warn(
            "Some amlt values are outside [0, 24] hours.",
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

    _lib_gcpm_v24_native(_r, _amlt, _alatr, _year, _doy, _ut, _kp, n,
                         ne, nH, nHe, nO, int(verbose))
    return ne, nH, nHe, nO


# Attach native() as an attribute of gcpm_v24 for clean call syntax:
# gcpm_v24.native(r, amlt, alatr, ...)
gcpm_v24.native = _gcpm_v24_native
