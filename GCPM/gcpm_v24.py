"""
gcpm_v24.py — Python interface to GCPM v2.4
Author: Xiangning Chu (chuxiangning_at_gmail.com)

Provides two calling conventions:
    gcpm_v24(x, y, z, time, kp)          — SM Cartesian (primary)
    gcpm_v24.native(r, amlt, alatr, time, kp) — native dipole coordinates

With workers=N the points are divided among N processes, see _workers.py.
"""
from __future__ import annotations

import ctypes as ct
import datetime as _dt
import functools
import operator
import os
import re
import threading
import warnings
from collections.abc import Sequence as _SequenceABC
from typing import Callable, Dict, List, Sequence, Tuple, Union

import numpy as np
from numpy.typing import ArrayLike
from ._loader import _lib_gcpm_v24, _lib_gcpm_v24_native, _native_dir

_DensityArrays = Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]

_TimeScalar = Union[np.datetime64, _dt.datetime, _dt.date, str]
_TimeInput = Union[_TimeScalar, Sequence[_TimeScalar], np.ndarray]

_IRI_DIR = os.path.join(_native_dir, "iri-2026")

# The Fortran keeps all of its state in static storage and ctypes releases the
# GIL during a call, so calls into the library must not overlap.
_lib_lock = threading.Lock()

# dtype objects, because NumPy parses a name such as "float32" at every use
_FLOAT32, _FLOAT64 = np.dtype("float32"), np.dtype("float64")
_INT32, _INT64 = np.dtype("int32"), np.dtype("int64")
_DATE_MS = np.dtype("datetime64[ms]")

_DAY_MS = 86400000  # milliseconds in a day
_EPOCH_ORDINAL = _dt.date(1970, 1, 1).toordinal()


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


@functools.lru_cache(maxsize=None)
def _supported_ms() -> tuple[int, int]:
    """First and last supported millisecond, as in datetime64[ms]."""
    first, last = _supported_date_range()
    return int(first.astype("int64")) * _DAY_MS, (int(last.astype("int64")) + 1) * _DAY_MS - 1


@functools.lru_cache(maxsize=None)
def _reliable_ms() -> tuple[int, int]:
    """First and last millisecond for which _warn_time has nothing to say."""
    first, last = np.datetime64("2000-01-01", "D"), _last_measured_date()
    return int(first.astype("int64")) * _DAY_MS, (int(last.astype("int64")) + 1) * _DAY_MS - 1


def _all_between(time: np.ndarray, limits: tuple[int, int]) -> bool:
    """Whether all datetime64[ms] times are within the limits. NaT, the lowest integer, is not."""
    ms = time.view(_INT64)
    if ms.size == 1:
        return limits[0] <= ms.item() <= limits[1]
    return ms.size == 0 or bool(limits[0] <= ms.min() and ms.max() <= limits[1])


def _has_masked(value) -> bool:
    """Whether an array-like has a masked element (numpy.ma), at any level of nesting."""
    if isinstance(value, np.ndarray):
        if np.ma.is_masked(value):
            return True
        return value.dtype.kind == "O" and any(_has_masked(v) for v in np.ma.getdata(value).flat)
    if isinstance(value, _SequenceABC) and not isinstance(value, (str, bytes)):
        return any(_has_masked(v) for v in value)
    return False


def _reject_masked(name: str, value) -> None:
    """Raise ValueError if value has a masked element; np.asarray would use the data under the mask."""
    if _has_masked(value):
        raise ValueError(f"{name} must not contain masked values.")


def _position_array(value: ArrayLike) -> np.ndarray:
    """Convert a position to a plain array, with NaN for masked elements."""
    if not _has_masked(value):
        return np.asarray(value)
    if isinstance(value, np.ndarray):
        data, mask = np.ma.getdata(value), np.ma.getmaskarray(value)
        if data.dtype.kind == "O":
            mask = mask | np.array([_has_masked(v) for v in data.flat], dtype=bool).reshape(mask.shape)
        array = np.full(data.shape, np.nan)
        array[~mask] = data[~mask]
        return array
    return np.asarray([_position_array(v) for v in value])


# a time of day, then "Z" or a UTC offset of hours and optionally minutes
_UTC_OFFSET = re.compile(r"(.*[T ]\d\d[\d:.]*)(?:[Zz]|([+-])(\d\d)(?::?(\d\d))?)")


def _parse_time_string(text: str) -> np.datetime64:
    """Convert an ISO-8601 string to datetime64; a UTC offset is applied, none means UTC."""
    text = text.strip()
    # Times are truncated to milliseconds anyway. Dropping further digits here
    # keeps NumPy from choosing a unit so fine that the date overflows: with ten
    # or more decimals it returned a date near 1970 without an error.
    text = re.sub(r"(:\d\d\.\d{3})\d+", r"\1", text)
    if not re.search(r"[Zz]$|[T ].*[+-]", text):
        return np.datetime64(text)
    # The offset is split off here and the rest parsed like a string without
    # one. NumPy's own handling of offsets is deprecated, and what
    # datetime.fromisoformat accepts depends on the Python version: before 3.11
    # it takes neither "Z", "+0200" or "+02" nor one or two decimals of a second.
    match = _UTC_OFFSET.fullmatch(text)
    if match is None or int(match[3] or 0) > 23 or int(match[4] or 0) > 59:
        raise ValueError(
            f"Invalid time string {text!r}: a UTC offset must follow a time of day "
            f"and be Z, +hh, +hhmm or +hh:mm (or the same with -)."
        )
    local, sign, hours, minutes = match.groups()
    offset = 60 * int(hours or 0) + int(minutes or 0)
    return np.datetime64(local) - np.timedelta64(-offset if sign == "-" else offset, "m")


def _parse_time(time: _TimeInput) -> np.ndarray:
    """
    Convert a time or an array-like of times to a datetime64[ms] array of the same shape.

    Times are in UTC and are truncated to milliseconds. NaT is passed through.
    """
    if isinstance(time, str):
        time = _parse_time_string(time)
    elif isinstance(time, _dt.datetime):
        if time != time:  # pandas.NaT is an instance of datetime
            time = np.datetime64("NaT")
        else:
            if time.utcoffset() is not None:
                time = time.astimezone(_dt.timezone.utc)
            time = np.datetime64(time.replace(tzinfo=None))
    elif isinstance(time, _dt.date):
        time = np.datetime64(time)
    elif isinstance(time, (list, tuple)):
        # one by one, because NumPy would convert a mixed list to one common type
        if not time:
            return np.empty(0, dtype=_DATE_MS)
        items = [_parse_time(t) for t in time]
        if any(t.shape != items[0].shape for t in items):
            raise ValueError("time must not be a ragged nested sequence.")
        return np.stack(items)

    if hasattr(time, "dtype"):
        array = np.asarray(time)
        if array.size == 0:  # an empty array has no times of a wrong type
            return np.empty(array.shape, dtype="datetime64[ms]")
        if array.dtype.kind == "M":
            return array.astype(_DATE_MS)
        if array.dtype.kind in "OUT":  # object or string
            items = [_parse_time(t) for t in array.ravel().tolist()]
            return np.array(items, dtype="datetime64[ms]").reshape(array.shape)
        found = f"{type(time).__name__} of dtype {array.dtype}"
    else:
        found = type(time).__name__
    raise TypeError(
        f"time must be numpy.datetime64, datetime.datetime, datetime.date, an ISO-8601 "
        f"string, or an array-like of these, got {found}."
    )


def _time_fields(time: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Year, day of year (1-366) and millisecond of day of datetime64[ms] times, as int32."""
    if time.ndim == 0:
        days, ms_of_day = divmod(time.view(_INT64).item(), _DAY_MS)
        day = _dt.date.fromordinal(_EPOCH_ORDINAL + days)
        fields = (day.year, day.toordinal() - _dt.date(day.year, 1, 1).toordinal() + 1, ms_of_day)
        return tuple(np.array(field, dtype=_INT32) for field in fields)
    date = time.astype("datetime64[D]")
    year = date.astype("datetime64[Y]")
    doy = (date - year.astype("datetime64[D]")).astype("int64") + 1
    ms = (time - date).astype("int64")
    return (year.astype("int64") + 1970).astype("int32"), doy.astype("int32"), ms.astype("int32")


def _validate_time(time: np.ndarray) -> None:
    """Raise ValueError for NaT and for dates outside the supported range."""
    if _all_between(time, _supported_ms()):
        return
    if np.any(np.isnat(time)):
        raise ValueError("time must not be NaT.")
    date = time.astype("datetime64[D]").ravel()
    first, last = _supported_date_range()
    outside = date[(date < first) | (date > last)]
    if outside.size:
        message = (
            f"Date {outside[0]} is outside the supported range {first} to {last}, "
            f"which is the range covered by the IRI-2026 solar index file."
        )
        if date.size > 1:
            message += f" {outside.size} of the {date.size} times are outside this range."
        raise ValueError(message)


def _warn_time(time: np.ndarray, stacklevel: int) -> None:
    """Warn, once per call and reason, about dates for which IRI-2026 is less reliable."""
    if _all_between(time, _reliable_ms()):
        return
    date = time.astype("datetime64[D]").ravel()

    early = date[date < np.datetime64("2000-01-01")]
    if early.size:
        year = early.min().astype("datetime64[Y]")
        if date.size == 1:
            message = f"Year {year} is before 2000."
        else:
            message = f"{early.size} of the {date.size} times are before 2000, the earliest in {year}."
        warnings.warn(f"{message} IRI-2026 model results may be less reliable.",
                      stacklevel=stacklevel + 1)

    measured_end = _last_measured_date()
    late = date[date > measured_end]
    if late.size:
        if date.size == 1:
            dates = f"{late[0]}"
        else:
            dates = f"{late.size} of the {date.size} times, the latest on {late.max()}"
        warnings.warn(f"Measured Ap/F10.7 indices end on {measured_end}. "
                      f"IRI-2026 is using predicted values for {dates}.",
                      stacklevel=stacklevel + 1)


def _parse_kp(kp: ArrayLike) -> np.ndarray:
    """Convert Kp to a float array and check its range."""
    kp = np.asarray(kp)
    if kp.dtype.kind not in "biufO":
        raise TypeError(f"kp must be a number or an array of numbers, got dtype {kp.dtype}.")
    kp = kp.astype(_FLOAT64)
    if kp.size == 1 and 0.0 <= kp.item() <= 9.0:
        return kp
    bad = kp[~((kp >= 0.0) & (kp <= 9.0))]  # NaN is bad too
    if bad.size:
        message = f"Kp must be between 0 and 9, got {bad[0]}."
        if kp.size > 1:
            message += f" {bad.size} of the {kp.size} values are out of range."
        raise ValueError(message)
    return kp


def _broadcast_to(array: np.ndarray, shape: tuple[int, ...]) -> np.ndarray:
    """The array broadcast to the shape, C-contiguous and writable. It can be the array itself."""
    if array.shape == shape:
        return np.ascontiguousarray(array)
    if shape == (1,):  # from shape ()
        return array.reshape(shape)
    return np.array(np.broadcast_to(array, shape), order="C")


def _prepare_inputs(
    positions: Dict[str, np.ndarray], time: _TimeInput, kp: ArrayLike, stacklevel: int
) -> List[np.ndarray]:
    """
    Validate time and Kp and broadcast all inputs against each other.

    The positions must be float32. Returns the three positions, year, doy, ms
    (int32) and Kp (float32) as C-contiguous arrays of the broadcast shape (at
    least 1-D), in the order the C layer takes them. _evaluate hands their
    addresses to the library, which cannot check any of this.
    """
    _reject_masked("time", time)
    _reject_masked("kp", kp)
    time = _parse_time(time)
    _validate_time(time)
    kp = _parse_kp(kp)

    inputs = {**positions, "time": time, "kp": kp}
    try:
        shape = np.broadcast(*inputs.values()).shape or (1,)
    except ValueError:
        shapes = ", ".join(f"{name} {a.shape}" for name, a in inputs.items())
        raise ValueError(f"Inputs cannot be broadcast to one shape: {shapes}.") from None
    _warn_time(time, stacklevel + 1)

    arrays = [*positions.values(), *_time_fields(time), kp.astype(_FLOAT32)]
    return [_broadcast_to(a, shape) for a in arrays]


def _address(array: np.ndarray) -> int:
    """
    Address of the data of a non-empty array.

    A third of the time of array.ctypes.data. It raises TypeError if the array
    is not C-contiguous or not writable.
    """
    return ct.addressof(ct.c_char.from_buffer(array))


def _check_workers(workers: int) -> int:
    """The number of workers as an int, or TypeError or ValueError."""
    if type(workers) is not int:
        try:
            if isinstance(workers, (bool, np.bool_)):
                raise TypeError
            workers = operator.index(workers)
        except TypeError:
            raise TypeError(f"workers must be an integer, got {type(workers).__name__}.") from None
    if workers < 1:
        raise ValueError(f"workers must be at least 1, got {workers}.")
    return workers


def _call_library(
    lib_function: Callable, inputs: Sequence[np.ndarray], outputs: Sequence[np.ndarray], verbose: bool
) -> None:
    """
    Calculate at least one point. _lib_lock must be held.

    The types and sizes of the arrays are not checked here, see _prepare_inputs.
    """
    # Addresses and not arrays: for a single point, the conversion of eleven arrays by
    # numpy.ctypeslib.ndpointer took as long as the calculation.
    lib_function(*[_address(a) for a in inputs], inputs[0].size,
                 *[_address(a) for a in outputs], int(verbose))


def _evaluate(
    lib_function: Callable, inputs: List[np.ndarray], verbose: bool, workers: int = 1
) -> _DensityArrays:
    """Densities for inputs from _prepare_inputs."""
    shape, n = inputs[0].shape, inputs[0].size
    outputs = tuple(np.zeros(shape, dtype=_FLOAT32) for _ in range(4))
    if n > 0:
        with _lib_lock:
            if workers > 1:
                from ._workers import evaluate
                if evaluate(lib_function, inputs, outputs, verbose, workers):
                    return outputs
            _call_library(lib_function, inputs, outputs, verbose)
    return outputs


def gcpm_v24(
    x: ArrayLike,
    y: ArrayLike,
    z: ArrayLike,
    time: _TimeInput,
    kp: ArrayLike = 1.0,
    verbose: bool = False,
    workers: int = 1,
) -> _DensityArrays:
    """
    Calculate GCPM v2.4 plasma densities at SM Cartesian positions.

    x, y, z, time and kp are scalars or array-likes and are broadcast
    against each other with the NumPy rules, so that every point can have its
    own time and Kp (a satellite track, for example).

    Parameters
    ----------
    x, y, z : float or array-like
        Solar Magnetic (SM) Cartesian coordinates in Earth radii (R_E).
    time : numpy.datetime64, datetime.datetime, datetime.date, str, or array-like of these
        Date and time in UTC, truncated to milliseconds. Strings are parsed as
        ISO-8601 (e.g., '2015-03-17T12:00'). A datetime or string without a
        time zone is taken as UTC; one with a time zone or UTC offset is
        converted to UTC. A datetime.date is midnight UTC of that day.
        Must be within the range of the IRI-2026 solar index file
        (1958-01-01 to 2028-11-30 for the shipped file).
    kp : float or array-like, optional
        Planetary Kp geomagnetic index, 0-9 (default 1.0).
    verbose : bool, optional
        Print calculation progress (default False).
    workers : int, optional
        Number of processes among which the points are divided (default 1, the
        calculation runs in the calling process). The densities are the same as
        with workers=1. The first call that uses workers starts them, which
        takes a few tenths of a second; they are kept for later calls and end
        with the program. Fewer are used for few points, and for points that
        follow each other along a field line, which stay in one process.

    Returns
    -------
    ne, nH, nHe, nO : numpy.ndarray (float32)
        Electron, H+, He+, O+ number densities in cm^-3, in arrays of the
        broadcast shape of the inputs, or of shape (1,) if all are scalars.
        NaN where a position is not finite or is masked (numpy.ma), or if the
        model's plasmapause search should fail to converge.

    Raises
    ------
    ValueError
        If any time or kp is out of the valid range or masked, if a time is
        NaT, if the inputs cannot be broadcast against each other, or if
        workers is less than 1.
    TypeError
        If time or kp is not of a supported type, or workers is not an integer.
    RuntimeError
        If the worker processes cannot be started, or if one ends unexpectedly.
        The next call starts new ones.
    """
    workers = _check_workers(workers)
    positions = {"x": _position_array(x).astype(_FLOAT32),
                 "y": _position_array(y).astype(_FLOAT32),
                 "z": _position_array(z).astype(_FLOAT32)}
    inputs = _prepare_inputs(positions, time, kp, stacklevel=2)

    _x, _y, _z = inputs[:3]
    if _x.size == 1:  # quick, but leaves what is near the limit, not finite or huge to NumPy
        outside = 1.001 < _x.item()**2 + _y.item()**2 + _z.item()**2 < 1e30
    else:
        outside = False
    if not outside and np.any(np.sqrt(_x**2 + _y**2 + _z**2) < 1.0):
        warnings.warn(
            "Some positions are inside Earth (r < 1 R_E). "
            "Results may be unphysical.",
            stacklevel=2,
        )
    return _evaluate(_lib_gcpm_v24, inputs, verbose, workers)


def _gcpm_v24_native(
    r: ArrayLike,
    amlt: ArrayLike,
    alatr: ArrayLike,
    time: _TimeInput,
    kp: ArrayLike = 1.0,
    verbose: bool = False,
    workers: int = 1,
) -> _DensityArrays:
    """
    Calculate GCPM v2.4 plasma densities in native dipole coordinates.

    r, amlt, alatr, time and kp are scalars or array-likes and are broadcast
    against each other with the NumPy rules, so that every point can have its
    own time and Kp (a satellite track, for example).

    Parameters
    ----------
    r : float or array-like
        Radial distance in Earth radii (R_E).
    amlt : float or array-like
        Magnetic local time in hours. Periodic: values are wrapped into
        [0, 24), so -6 is the same as 18.
    alatr : float or array-like
        Solar Magnetic latitude in radians.
    time : numpy.datetime64, datetime.datetime, datetime.date, str, or array-like of these
        Date and time in UTC, truncated to milliseconds. Strings are parsed as
        ISO-8601 (e.g., '2015-03-17T12:00'). A datetime or string without a
        time zone is taken as UTC; one with a time zone or UTC offset is
        converted to UTC. A datetime.date is midnight UTC of that day.
        Must be within the range of the IRI-2026 solar index file
        (1958-01-01 to 2028-11-30 for the shipped file).
    kp : float or array-like, optional
        Planetary Kp geomagnetic index, 0-9 (default 1.0).
    verbose : bool, optional
        Print calculation progress (default False).
    workers : int, optional
        Number of processes among which the points are divided (default 1, the
        calculation runs in the calling process). The densities are the same as
        with workers=1. The first call that uses workers starts them, which
        takes a few tenths of a second; they are kept for later calls and end
        with the program. Fewer are used for few points, and for points that
        follow each other along a field line, which stay in one process.

    Returns
    -------
    ne, nH, nHe, nO : numpy.ndarray (float32)
        Electron, H+, He+, O+ number densities in cm^-3, in arrays of the
        broadcast shape of the inputs, or of shape (1,) if all are scalars.
        NaN where a position is not finite or is masked (numpy.ma), or if the
        model's plasmapause search should fail to converge.

    Raises
    ------
    ValueError
        If any time or kp is out of the valid range or masked, if a time is
        NaT, if the inputs cannot be broadcast against each other, or if
        workers is less than 1.
    TypeError
        If time or kp is not of a supported type, or workers is not an integer.
    RuntimeError
        If the worker processes cannot be started, or if one ends unexpectedly.
        The next call starts new ones.
    """
    workers = _check_workers(workers)
    _amlt = _position_array(amlt).astype(_FLOAT64)
    if _amlt.size == 1 and 0.0 < _amlt.item() < 23.9:  # nothing to wrap
        _amlt = _amlt.astype(_FLOAT32)
    else:
        with np.errstate(invalid="ignore"):  # inf wraps to NaN
            _amlt = np.asarray(np.mod(_amlt, 24.0)).astype(_FLOAT32)
        _amlt[_amlt >= 24.0] = 0.0  # float32 rounding of values just below 24
    positions = {"r": _position_array(r).astype(_FLOAT32), "amlt": _amlt,
                 "alatr": _position_array(alatr).astype(_FLOAT32)}
    inputs = _prepare_inputs(positions, time, kp, stacklevel=2)

    _r, _, _alatr = inputs[:3]
    if _r.size == 1:  # quick, but leaves what is near a limit or not finite to NumPy
        ordinary = _r.item() > 1.0 and abs(_alatr.item()) < 1.57
    else:
        ordinary = False
    if not ordinary and np.any(_r < 1.0):
        warnings.warn(
            "Some positions are inside Earth (r < 1 R_E). "
            "Results may be unphysical.",
            stacklevel=2,
        )
    if not ordinary and np.any(np.abs(_alatr) > np.pi / 2):
        warnings.warn(
            "Some alatr values are outside [-pi/2, pi/2] radians.",
            stacklevel=2,
        )
    return _evaluate(_lib_gcpm_v24_native, inputs, verbose, workers)


# Attach native() as an attribute of gcpm_v24 for clean call syntax:
# gcpm_v24.native(r, amlt, alatr, ...)
gcpm_v24.native = _gcpm_v24_native
