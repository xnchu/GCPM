"""
_workers.py — worker processes for the workers argument of gcpm_v24
Author: Xiangning Chu (chuxiangning_at_gmail.com)

The Fortran keeps all of its state in static storage, so only processes can run
it in parallel. This module has both sides: the pool, which is used in the
process that calls gcpm_v24, and serve(), which is what a worker runs.

A worker is a new Python interpreter and not a fork or a multiprocessing
process: a fork is not safe in a program with threads, and multiprocessing
would import the main script of the user again.

The points are divided so that every density is the one that a calculation in one
process gives, see _cuts.py. The caller calculates the first and the last piece
itself: the first one follows what this process calculated before, and the last
one leaves the library as a calculation of all points would.

Protocol, on the stdin and stdout pipes of the worker. Request and reply are a
header (magic number, kind, length of the payload in bytes) and the payload:
    kind 0, 1    a point in native coordinates to be calculated first (r, amlt, alatr,
                 year, doy, ms, kp), then x, y, z or r, amlt, alatr, then year, doy,
                 ms, kp of n points -> ne, nH, nHe, nO of the n points
    kind _ABOUT  empty -> file name of the GCPM package the worker has imported
The worker ends when its stdin is closed, which also happens when the process
that started it ends for any reason.
"""
from __future__ import annotations

import atexit
import os
import select
import struct
import subprocess
import sys
import tempfile
import threading
import _thread
from typing import Callable, List, Optional, Sequence

import numpy as np

from ._cuts import divide
from ._loader import _lib_gcpm_v24, _lib_gcpm_v24_native
from .gcpm_v24 import _call_library

_FUNCTIONS = (_lib_gcpm_v24, _lib_gcpm_v24_native)  # the kind of a request is the index
_ABOUT = 100

_HEADER = struct.Struct("=4sIQ")
_MAGIC = b"GCPM"
_INPUT_TYPES = ("f4", "f4", "f4", "i4", "i4", "i4", "f4")

# The points are handed out in this many pieces per process, to whichever is free, because the time
# for a point depends on its position. The number matters little: 2 to 64 are equally fast.
_PIECES_PER_PROCESS = 8

# Points in a piece. Handing over a piece takes about as long as five points (0.1 ms for the pipes and
# as much for the point that is calculated before it).
_MIN_PIECE = 32

# A worker notices only between two pieces that the caller was killed. This many points take 0.3 s.
_MAX_PIECE = 4096

# Replaces the current directory, which "python -c" puts on the path, by the one of the package.
# Ctrl-C goes to all processes of a terminal; the caller handles it and ends the workers.
_COMMAND = (
    "import signal, sys; signal.signal(signal.SIGINT, signal.SIG_IGN); "
    "sys.path[:] = [sys.argv[1]] + [p for p in sys.path if p]; "
    "from GCPM._workers import serve; serve()"
)
_PACKAGE_PARENT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ---------------------------------------------------------------------------
# Worker
# ---------------------------------------------------------------------------

def _read_into(file, view: memoryview) -> bool:
    """Fill the view from an unbuffered file. False if the file ends before."""
    while view.nbytes:
        count = file.readinto(view)
        if not count:
            return False
        view = view[count:]
    return True


def _write(file, data: bytes) -> None:
    view = memoryview(data)
    while view.nbytes:
        view = view[file.write(view):]


def _unpack(payload: bytearray, offset: int, n: int) -> List[np.ndarray]:
    """The seven arrays of n values that start at the offset."""
    return [np.frombuffer(payload, dtype=dtype, count=n, offset=offset + 4 * n * i)
            for i, dtype in enumerate(_INPUT_TYPES)]


def _densities(n: int) -> List[np.ndarray]:
    return [np.zeros(n, dtype="float32") for _ in range(4)]


def serve() -> None:
    """Answer requests until stdin is closed. An exception ends the process with a traceback."""
    # Keep the pipes to ourselves: what the Fortran or C prints goes to stderr
    requests = os.fdopen(os.dup(0), "rb", buffering=0)
    replies = os.fdopen(os.dup(1), "wb", buffering=0)
    os.dup2(2, 1)
    with open(os.devnull, "rb") as null:
        os.dup2(null.fileno(), 0)

    header = bytearray(_HEADER.size)
    while _read_into(requests, memoryview(header)):
        _, kind, nbytes = _HEADER.unpack(header)
        payload = bytearray(nbytes)
        if not _read_into(requests, memoryview(payload)):
            return
        if kind == _ABOUT:
            answer = [os.fsencode(sys.modules[__package__].__file__)]
        else:
            words = len(_INPUT_TYPES)
            n = nbytes // (4 * words) - 1
            _call_library(_lib_gcpm_v24_native, _unpack(payload, 0, 1), _densities(1), False)
            answer = _densities(n)
            _call_library(_FUNCTIONS[kind], _unpack(payload, 4 * words, n), answer, False)
        answer = b"".join(answer)
        try:
            _write(replies, _HEADER.pack(_MAGIC, kind, len(answer)) + answer)
        except BrokenPipeError:  # the caller has ended
            return


# ---------------------------------------------------------------------------
# Caller
# ---------------------------------------------------------------------------

class _Worker:
    """One worker process. Its pipes are unbuffered, so that a forked child can close its copies."""

    def __init__(self) -> None:
        # NumPy's linear algebra library would start one thread per core in every worker
        env = {**os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}
        if not sys.executable:
            raise OSError("the path of the Python interpreter, sys.executable, is not set")
        # A file and not a pipe, which would block the worker when it is full
        self.stderr = tempfile.TemporaryFile()
        try:
            self.process = subprocess.Popen(
                [sys.executable, "-c", _COMMAND, _PACKAGE_PARENT],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.stderr, bufsize=0, env=env,
            )
        except BaseException:
            self.stderr.close()
            raise

    def send(self, kind: int, arrays: Sequence[np.ndarray] = ()) -> None:
        """Send a request. The worker must be idle: then it reads all of it before it writes."""
        if self.process.poll() is not None:
            raise self._error()
        header = _HEADER.pack(_MAGIC, kind, sum(a.nbytes for a in arrays))
        try:
            _write(self.process.stdin, b"".join([header, *arrays]))
        except BrokenPipeError:
            raise self._error() from None

    def receive(self, kind: int) -> int:
        """Read the header of the reply to a request and return the length of the payload."""
        header = bytearray(_HEADER.size)
        self._fill(memoryview(header))
        magic, replied, nbytes = _HEADER.unpack(header)
        if magic != _MAGIC or replied != kind:
            raise self._error(f"sent a malformed reply (header {bytes(header)!r})")
        return nbytes

    def receive_arrays(self, kind: int, arrays: Sequence[np.ndarray]) -> None:
        """Read the reply to a request into the arrays, which must be contiguous."""
        nbytes, expected = self.receive(kind), sum(a.nbytes for a in arrays)
        if nbytes != expected:
            raise self._error(f"sent a malformed reply ({nbytes} bytes, not {expected})")
        for array in arrays:
            self._fill(memoryview(array).cast("B"))

    def receive_bytes(self, kind: int) -> bytes:
        data = bytearray(self.receive(kind))
        self._fill(memoryview(data))
        return bytes(data)

    def _fill(self, view: memoryview) -> None:
        if not _read_into(self.process.stdout, view):
            raise self._error()

    def _error(self, what: Optional[str] = None) -> RuntimeError:
        """Exception for a worker that cannot be used any more, with the end of its error output."""
        if what is None:
            # It has closed its pipe or is a zombie, so this returns at once or nearly so
            try:
                status = self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                what = "closed its output"
            else:
                what = f"was ended by signal {-status}" if status < 0 else f"ended with status {status}"
        message = f"A GCPM worker process (pid {self.process.pid}) {what}."
        size = os.fstat(self.stderr.fileno()).st_size
        text = os.pread(self.stderr.fileno(), 2000, max(0, size - 2000)).decode("utf-8", "replace").strip()
        if text:
            message += f" The end of its error output:\n{text}"
        return RuntimeError(message)

    def close(self) -> None:
        """Close the pipes and wait for the end of the process."""
        for file in (self.process.stdin, self.process.stdout, self.stderr):
            file.close()
        if self.process.returncode is None:
            # Not Popen.wait: an interrupt in it, or in Popen.poll, can leave its lock held for ever
            try:
                os.waitpid(self.process.pid, 0)
            except ChildProcessError:
                pass  # already waited for
            self.process.returncode = 0  # not used any more, but Popen.__del__ looks at it


class _Pool:
    """The workers of one process. They are started when first needed and used by one call at a time."""

    def __init__(self) -> None:
        self.pid = os.getpid()
        self.lock = threading.Lock()
        self.workers: List[_Worker] = []
        # Whether the workers may be starting, calculating or ending. If that is still so when
        # the next call begins, the end of the workers was itself interrupted.
        self.unsettled = False
        self.change_lock = threading.Lock()  # held by the thread that starts or ends workers
        self.change = None  # the latest change; an earlier one that has not begun yet does nothing

    def _change_workers(self, function: Callable[[Callable[[], bool]], None]) -> None:
        """
        Call function in another thread and wait for it. Its argument tells whether to go on.

        Python handles signals in the main thread only. In it, an exception from
        Ctrl-C inside the subprocess module could leave a process, pipes and a
        temporary file that nobody knows of (between the start of a process and the
        assignment of its pid). Here such an exception ends only the waiting, and the thread finishes its work.
        """
        change = self.change = object()
        errors = []
        finished = threading.Lock()
        finished.acquire()

        def run():
            try:
                with self.change_lock:
                    if self.change is change:
                        function(lambda: self.change is change)
            except BaseException as error:
                errors.append(error)
            finished.release()

        try:
            # Not threading.Thread and Event, whose Python code can itself be interrupted half-way
            _thread.start_new_thread(run, ())
        except RuntimeError:  # no new threads, for example while the interpreter ends
            run()
        finished.acquire()
        if errors:
            raise errors[0]

    def _start_workers(self, processes: int) -> None:
        """Start workers until there are this many. They start up at the same time."""
        def start(go_on):
            while len(self.workers) < processes and go_on():
                self.workers.append(_Worker())

        if len(self.workers) < processes:
            try:
                self._change_workers(start)
            except Exception as error:
                raise RuntimeError(f"GCPM could not start its worker processes: {error}") from error

    def evaluate(self, lib_function, pieces: List[slice], inputs: List[np.ndarray],
                 warm_up: List[np.ndarray], outputs: List[np.ndarray], processes: int,
                 verbose: bool) -> None:
        """
        Calculate the first and the last piece here and the others in this many processes.

        The first value in warm_up belongs to the second piece. _lib_lock must be held.
        """
        kind = _FUNCTIONS.index(lib_function)
        inner = iter(range(1, len(pieces) - 1))
        n, done = inputs[0].size, 0

        def warm_up_of(i):
            return [a[i - 1:i] for a in warm_up]

        def report(piece):
            nonlocal done
            done += piece.stop - piece.start
            if verbose:
                print(f"\rCalculating {100.0 * done / n:6.2f}%", end="", flush=True)

        with self.lock:
            try:
                if self.unsettled:
                    self._stop_workers()
                self.unsettled = True
                self._start_workers(processes)

                busy = {}  # file descriptor -> worker, piece
                poll = select.poll()

                def send_next_piece(worker):
                    i = next(inner, None)
                    if i is not None:
                        worker.send(kind, [*warm_up_of(i), *(a[pieces[i]] for a in inputs)])
                        fd = worker.process.stdout.fileno()
                        busy[fd] = worker, pieces[i]
                        poll.register(fd, select.POLLIN)

                for worker in self.workers[:processes]:
                    send_next_piece(worker)

                for i in (0, len(pieces) - 1):
                    if i > 0:
                        _call_library(_lib_gcpm_v24_native, warm_up_of(i), _densities(1), False)
                    _call_library(lib_function, [a[pieces[i]] for a in inputs],
                                  [a[pieces[i]] for a in outputs], False)
                    report(pieces[i])

                while busy:
                    for fd, _ in poll.poll():
                        poll.unregister(fd)
                        worker, piece = busy.pop(fd)
                        worker.receive_arrays(kind, [a[piece] for a in outputs])
                        send_next_piece(worker)
                        report(piece)
                self.unsettled = False
            except BaseException:  # KeyboardInterrupt too: replies may still be on their way
                self._stop_workers()
                raise
        if verbose:
            print(f"\rCalculating {100.0:6.2f}%")

    def about(self) -> List[str]:
        """File name of the GCPM package in each of the running workers."""
        with self.lock:
            try:
                self.unsettled = True
                for worker in self.workers:
                    worker.send(_ABOUT)
                files = [os.fsdecode(worker.receive_bytes(_ABOUT)) for worker in self.workers]
                self.unsettled = False
                return files
            except BaseException:
                self._stop_workers()
                raise

    def _stop_workers(self) -> None:
        def stop(go_on):
            for worker in self.workers:
                worker.process.kill()  # they have nothing to save
            while self.workers:
                self.workers.pop().close()
            self.unsettled = False

        self.unsettled = True
        self._change_workers(stop)

    def close(self) -> None:
        """
        At interpreter exit: end the workers.

        If a daemon thread is using them they are left alone. They end by
        themselves when this process and its pipes are gone. Ending them here
        would make the thread print an exception while the interpreter shuts down.
        """
        if self.pid == os.getpid() and self.lock.acquire(blocking=False):
            try:
                self._stop_workers()
            finally:
                self.lock.release()

    def abandon(self) -> None:
        """In a forked child: close the copies of the pipes, and leave the processes to the parent."""
        for worker in self.workers:
            worker.process.returncode = 0  # so that nothing waits for a process of the parent
            worker.close()


_pool = _Pool()


def _renew_pool() -> None:
    """In a forked child: a new pool, because the workers and the lock belong to the parent."""
    global _pool
    inherited, _pool = _pool, _Pool()
    inherited.abandon()


def get_pool() -> _Pool:
    if _pool.pid != os.getpid():  # forked by C code, which does not call the function registered below
        _renew_pool()
    return _pool


def evaluate(lib_function, inputs: Sequence[np.ndarray], outputs: Sequence[np.ndarray],
             verbose: bool, workers: int) -> bool:
    """
    Fill the outputs, C-contiguous arrays, for inputs from _prepare_inputs. _lib_lock must be held.

    Returns False, and has done nothing, if the points are too few or cannot be divided.
    """
    n = inputs[0].size
    parts = max(min(workers * _PIECES_PER_PROCESS, n // _MIN_PIECE), n // _MAX_PIECE)
    if parts < 2:
        return False
    inputs = [a.reshape(-1) for a in inputs]
    # The cuts are in the middle of equal parts, so that the first and the last piece, which this
    # process calculates one after the other, are together as long as one of the others.
    cuts, warm_up = divide(inputs, lib_function is _lib_gcpm_v24_native, parts)
    if len(cuts) < 2:
        return False
    pieces = [slice(start, stop) for start, stop in zip([0, *cuts], [*cuts, n])]
    get_pool().evaluate(lib_function, pieces, inputs, warm_up, [a.reshape(-1) for a in outputs],
                        min(workers, len(pieces) - 2), verbose)
    return True


os.register_at_fork(after_in_child=_renew_pool)
atexit.register(lambda: get_pool().close())
