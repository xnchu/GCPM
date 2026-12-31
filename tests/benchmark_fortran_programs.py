"""
benchmark_fortran_programs.py — Time the grids of the four GCPM v2.4 Fortran
test programs with the Python interface.

This script measures run time. It does not check the densities: it compares
nothing with Fortran output and is not collected by pytest. The comparison
with the output of the Fortran programs is in tests/test_fortran_reference.py.

Fortran originals:
  1. test_gcpm_V24_radialline.for        — 1-D radial line
  2. test_gcpm_V24_fieldaligned.for       — 1-D field-aligned
  3. test2D_gcpm_V24_equatorial_slice.for — 2-D equatorial slice
  4. test2D_gcpm_V24_meridianal_slice.for — 2-D meridional slices (24 MLT planes)

The densities and a report, runtime_test2.md, are written to
tests/test_outputs/. The full run evaluates about a million points and takes
hours. With --quick it takes every 10th grid point of the two slices and two
of the 24 MLT planes (about a minute), and writes to tests/test_outputs/quick/.

Usage:
    python tests/benchmark_fortran_programs.py [--quick]
"""
import argparse
import sys, os, time
import numpy as np

# The date and time of the Fortran test programs: day 185 of 2002, 12:00 UT
TIME = '2002-07-04T12:00'


def _date_text(time):
    """Describe a time as the Fortran programs give it: year, day of year, UT."""
    t = np.datetime64(time, 'm')
    year = t.astype('datetime64[Y]')
    doy = int((t.astype('datetime64[D]') - year.astype('datetime64[D]')).astype(int)) + 1
    minutes = int((t - t.astype('datetime64[D]')).astype(int))
    return f"{year} day {doy}, {minutes // 60:02d}:{minutes % 60:02d} UTC"


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--quick", action="store_true",
                        help="every 10th grid point of the slices and 2 MLT planes")
    args = parser.parse_args()
    step = 10 if args.quick else 1          # grid step of the two slices, in grid points
    mlt_planes = (0, 6) if args.quick else range(24)

    # Ensure the package is importable from the repo root
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
    from GCPM import _loader, gcpm_v24

    TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
    OUTPUT_DIR = os.path.join(TESTS_DIR, "test_outputs", *(["quick"] if args.quick else []))
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    date_text = _date_text(TIME)
    results = {}  # name -> {params, wall, grid_points, output_file}

    # ---------------------------------------------------------------------------
    # 1. Radial line  (Kp=4, lat=45, MLT=16 h)
    # ---------------------------------------------------------------------------
    print("=== Test 1: radial line ===")
    kp = 4.0
    alatd = 45.0
    alatr = np.radians(alatd)
    amlt = 16.0
    rmin = 1.0 + 70.0 / 6371.0
    rmax = 10.0
    r_arr = np.arange(rmin, rmax + 0.02, 0.02, dtype="float32")

    alatr_arr = np.full_like(r_arr, alatr)
    amlt_arr = np.full_like(r_arr, amlt)

    t0 = time.perf_counter()
    ne, nH, nHe, nO = gcpm_v24.native(r_arr, amlt_arr, alatr_arr, TIME, kp=kp)
    wall1 = time.perf_counter() - t0

    alt_arr = (r_arr - 1.0) * 6371.0
    outfile1 = os.path.join(OUTPUT_DIR, "test_radial.txt")
    np.savetxt(outfile1, np.column_stack([r_arr, alt_arr, ne]), fmt="%.7e")
    print(f"  {len(r_arr)} points, {wall1:.3f} s, saved {outfile1}")

    results["radialline"] = dict(
        params=f"Kp={kp}, lat={alatd} deg, MLT={amlt} h, r={rmin:.3f}-{rmax} Re (step 0.02)",
        wall=wall1,
        grid_points=len(r_arr),
        output_file="test_radial.txt",
        output_size=os.path.getsize(outfile1),
    )

    # ---------------------------------------------------------------------------
    # 2. Field-aligned  (Kp=0.7, MLT=23.74, L=1.107)
    # ---------------------------------------------------------------------------
    print("=== Test 2: field-aligned ===")
    kp = 0.7
    amlt = 23.74
    al = 1.107226364
    alatmax = np.arccos(np.sqrt(1.014 / al))
    alatr_arr2 = np.arange(-alatmax, alatmax + 0.001, 0.001, dtype="float32")
    r_arr2 = (al * np.cos(alatr_arr2) ** 2).astype("float32")
    amlt_arr2 = np.full_like(r_arr2, amlt)

    t0 = time.perf_counter()
    ne2, nH2, nHe2, nO2 = gcpm_v24.native(r_arr2, amlt_arr2, alatr_arr2, TIME, kp=kp)
    wall2 = time.perf_counter() - t0

    alatd_arr2 = np.degrees(alatr_arr2)
    outfile2 = os.path.join(OUTPUT_DIR, "test_fieldaligned.txt")
    np.savetxt(outfile2, np.column_stack([alatd_arr2, r_arr2, ne2]), fmt="%.7e")
    print(f"  {len(r_arr2)} points, {wall2:.3f} s, saved {outfile2}")

    results["fieldaligned"] = dict(
        params=f"Kp={kp}, MLT={amlt} h, L-shell={al}",
        wall=wall2,
        grid_points=len(r_arr2),
        output_file="test_fieldaligned.txt",
        output_size=os.path.getsize(outfile2),
    )

    # ---------------------------------------------------------------------------
    # 3. Equatorial slice  (Kp=0.7, 201x201 grid, alatr=0)
    # ---------------------------------------------------------------------------
    print("=== Test 3: equatorial slice ===")
    kp = 0.7
    ix = np.arange(0, 201, step)
    iy = np.arange(0, 201, step)
    nx, ny = len(ix), len(iy)
    jj, ii = np.meshgrid(iy, ix)  # ii varies along axis-0
    x = (ii - 100).astype("float32") / 10.0
    y = (jj - 100).astype("float32") / 10.0
    r_eq = np.sqrt(x ** 2 + y ** 2).astype("float32")
    along = np.arctan2(y, x)
    amlt_eq = (along / np.pi * 12.0 + 12.0).astype("float32")
    amlt_eq[amlt_eq > 24.0] -= 24.0
    alatr_eq = np.zeros_like(r_eq)

    # Flatten for the call
    r_flat = r_eq.ravel()
    amlt_flat = amlt_eq.ravel()
    alatr_flat = alatr_eq.ravel()

    t0 = time.perf_counter()
    ne3, _, _, _ = gcpm_v24.native(r_flat, amlt_flat, alatr_flat, TIME, kp=kp)
    wall3 = time.perf_counter() - t0

    den_eq = ne3.reshape((nx, ny))
    outfile3 = os.path.join(OUTPUT_DIR, "test_equatorial.bin")
    den_eq.astype("float32").tofile(outfile3)
    print(f"  {nx}x{ny} = {nx*ny} points, {wall3:.3f} s, saved {outfile3}")

    results["equatorial"] = dict(
        params=f"Kp={kp}, {nx}x{ny} equatorial grid, alatr=0",
        wall=wall3,
        grid_points=nx * ny,
        output_file="test_equatorial.bin",
        output_size=os.path.getsize(outfile3),
    )

    # ---------------------------------------------------------------------------
    # 4. Meridional slices  (Kp=1.0, 24 MLT planes, 201x201 each; fewer with --quick)
    # ---------------------------------------------------------------------------
    print("=== Test 4: meridional slices ===")
    kp = 1.0
    ix = np.arange(0, 201, step)
    iz = np.arange(0, 201, step)
    nx, nz = len(ix), len(iz)
    jj, ii = np.meshgrid(iz, ix)
    x_m = (ii - 100).astype("float32") / 10.0
    z_m = (jj - 100).astype("float32") / 10.0
    r_m = np.sqrt(x_m ** 2 + z_m ** 2).astype("float32")
    alatr_m = np.arctan2(z_m, np.abs(x_m)).astype("float32")

    wall4_total = 0.0
    meridional_files = []

    for zmlt in mlt_planes:
        mlt_n = float(zmlt)
        mlt_p = mlt_n + 12.0
        if mlt_p >= 24.0:
            mlt_p -= 24.0

        # MLT depends on sign of x
        amlt_m = np.where(x_m >= 0.0, mlt_p, mlt_n).astype("float32")
        # Density = 0 inside Earth (r <= 1)
        mask = r_m > 1.0

        r_sub = r_m[mask].ravel()
        amlt_sub = amlt_m[mask].ravel()
        alatr_sub = alatr_m[mask].ravel()

        t0 = time.perf_counter()
        ne_sub, _, _, _ = gcpm_v24.native(r_sub, amlt_sub, alatr_sub, TIME, kp=kp)
        wall_i = time.perf_counter() - t0
        wall4_total += wall_i

        den_m = np.zeros((nx, nz), dtype="float32")
        den_m[mask] = ne_sub

        kp_o = int(kp)
        kp_t = int((kp - kp_o) * 10.0)
        fname = f"gcpm_v24_meridian_{int(mlt_n):02d}h_{int(mlt_p):02d}h_kp{kp_o}p{kp_t}.bin"
        outpath = os.path.join(OUTPUT_DIR, fname)
        den_m.tofile(outpath)
        meridional_files.append(fname)
        print(f"  MLT {int(mlt_n):02d}-{int(mlt_p):02d}h: {len(r_sub)} valid pts, {wall_i:.3f} s")

    total_grid_pts = len(mlt_planes) * nx * nz
    print(f"  Total: {total_grid_pts} points, {wall4_total:.3f} s")

    results["meridional"] = dict(
        params=f"Kp={kp}, {len(mlt_planes)} MLT planes x {nx}x{nz} grid",
        wall=wall4_total,
        grid_points=total_grid_pts,
        output_file=f"{len(mlt_planes)} x gcpm_v24_meridian_*.bin",
        output_size=sum(
            os.path.getsize(os.path.join(OUTPUT_DIR, f)) for f in meridional_files
        ),
    )

    # ---------------------------------------------------------------------------
    # Write runtime_test2.md
    # ---------------------------------------------------------------------------
    import platform

    md_path = os.path.join(OUTPUT_DIR, "runtime_test2.md")
    with open(md_path, "w") as f:
        f.write("# GCPM v2.4 Python Test Runtime Results\n\n")
        f.write(
            f"Measured on {time.strftime('%Y-%m-%d')}, "
            f"{platform.system()} ({platform.machine()}), "
            f"Python {platform.python_version()}, NumPy {np.__version__}.\n\n"
        )
        f.write("Run times of the Python interface on the grids of the Fortran test programs. "
                "The densities are not compared with Fortran output here; "
                "see `tests/test_fortran_reference.py`.\n\n")
        if args.quick:
            f.write("Quick run: every 10th grid point of the slices and "
                    f"{len(mlt_planes)} of the 24 MLT planes.\n\n")

        # --- Test 1 ---
        r1 = results["radialline"]
        f.write("## test_radialline (1-D radial)\n\n")
        f.write("Computes electron density along a radial line at fixed latitude and MLT.\n\n")
        f.write("| Parameter | Value |\n|-----------|-------|\n")
        f.write(f"| Date/Time | {date_text} |\n")
        f.write("| Kp | 4.0 |\n| Latitude | 45.0 deg |\n| MLT | 16.0 h |\n")
        f.write(f"| Range | r = {1.0+70.0/6371.0:.3f} to 10.0 Re (step 0.02) |\n")
        f.write(f"| Grid points | {r1['grid_points']} |\n")
        f.write(f"| Output | `{r1['output_file']}` ({r1['output_size']//1024} KB) |\n\n")
        f.write("| Metric | Time |\n|--------|------|\n")
        f.write(f"| Wall clock | {r1['wall']:.3f} s |\n\n")

        # --- Test 2 ---
        r2 = results["fieldaligned"]
        f.write("## test_fieldaligned (1-D field-aligned)\n\n")
        f.write("Computes electron density along a dipole field line.\n\n")
        f.write("| Parameter | Value |\n|-----------|-------|\n")
        f.write(f"| Date/Time | {date_text} |\n")
        f.write("| Kp | 0.7 |\n| MLT | 23.74 h |\n| L-shell | 1.107 |\n")
        f.write("| Latitude step | 0.001 rad |\n")
        f.write(f"| Grid points | {r2['grid_points']} |\n")
        f.write(f"| Output | `{r2['output_file']}` ({r2['output_size']//1024} KB) |\n\n")
        f.write("| Metric | Time |\n|--------|------|\n")
        f.write(f"| Wall clock | {r2['wall']:.3f} s |\n\n")

        # --- Test 3 ---
        r3 = results["equatorial"]
        f.write("## test_equatorial_slice (2-D equatorial)\n\n")
        f.write(f"Computes electron density on a {nx}x{ny} equatorial grid.\n\n")
        f.write("| Parameter | Value |\n|-----------|-------|\n")
        f.write(f"| Date/Time | {date_text} |\n")
        f.write("| Kp | 0.7 |\n| Latitude | 0.0 deg (equatorial) |\n")
        f.write(f"| Grid | {nx}x{ny} (x,y from -10 to 10 Re, step {0.1 * step:g}) |\n")
        f.write(f"| Grid points | {r3['grid_points']} |\n")
        f.write(f"| Output | `{r3['output_file']}` ({r3['output_size']//1024} KB) |\n\n")
        f.write("| Metric | Time |\n|--------|------|\n")
        f.write(f"| Wall clock | {r3['wall']:.3f} s |\n\n")

        # --- Test 4 ---
        r4 = results["meridional"]
        f.write("## test_meridional_slices (2-D meridional x 24 MLT)\n\n")
        f.write(f"Computes electron density on {len(mlt_planes)} meridional planes "
                f"({nx}x{nz} each).\n\n")
        f.write("| Parameter | Value |\n|-----------|-------|\n")
        f.write(f"| Date/Time | {date_text} |\n")
        f.write("| Kp | 1.0 |\n")
        f.write(f"| Grid | {nx}x{nz} per plane (x,z from -10 to 10 Re, step {0.1 * step:g}) |\n")
        f.write(f"| MLT planes | {len(mlt_planes)} "
                f"({', '.join(str(m) for m in mlt_planes) if args.quick else '0 h - 23 h'}) |\n")
        f.write(f"| Grid points | {r4['grid_points']} |\n")
        f.write(f"| Output | {r4['output_file']} ({r4['output_size']//1024} KB total) |\n\n")
        f.write("| Metric | Time |\n|--------|------|\n")
        f.write(f"| Wall clock | {r4['wall']:.3f} s |\n\n")

        # --- Summary ---
        f.write("## Summary\n\n")
        f.write("| Test | Grid points | Wall clock | Per point |\n")
        f.write("|------|-------------|------------|--------------|\n")
        for name, key in [
            ("radialline", "radialline"),
            ("fieldaligned", "fieldaligned"),
            ("equatorial", "equatorial"),
            ("meridional", "meridional"),
        ]:
            r = results[key]
            avg_ms = r["wall"] / r["grid_points"] * 1000.0
            f.write(
                f"| {name} | {r['grid_points']} | {r['wall']:.2f} s | ~{avg_ms:.1f} ms |\n"
            )

        f.write("\n## Notes\n\n")
        f.write(f"- Python wrapper calls `{os.path.basename(_loader._lib_path)}` via ctypes.\n")
        f.write("- Timings include only the `gcpm_v24.native()` call, not I/O.\n")
        f.write("- The vectorised ctypes interface passes all grid points in a single call.\n")

    print(f"\nRuntime report written to {md_path}")


if __name__ == "__main__":
    main()
