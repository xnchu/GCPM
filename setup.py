"""
setup.py — GCPM custom build hook (metadata lives in pyproject.toml)
Author: Xiangning Chu (chuxiangning_at_gmail.com)
"""
import os
import subprocess
from setuptools import Distribution, setup
from setuptools.command.build_py import build_py

try:
    from setuptools.command.bdist_wheel import bdist_wheel  # setuptools >= 70.1
except ImportError:
    from wheel.bdist_wheel import bdist_wheel


def _compiler_arguments():
    """
    Compilers for make, from the environment variables GCPM_FC and GCPM_CC.

    FC and CC are not read: module environments set them to compilers that
    cannot build this library, which needs gfortran.
    """
    return [f'{name}={os.environ[variable]}'
            for name, variable in (('FC', 'GCPM_FC'), ('CC', 'GCPM_CC'))
            if os.environ.get(variable)]


class CustomBuild(build_py):
    """Compile gcpm_v24.so (and gcpm_v24_avx2.so on x86-64) before installing Python files."""

    def run(self):
        native_dir = os.path.join(os.path.dirname(__file__), 'GCPM', '_native')
        print(f"Building native library in {native_dir}...")
        subprocess.check_call(['make', '-C', native_dir] + _compiler_arguments())
        super().run()


class BinaryDistribution(Distribution):
    """
    Mark the distribution as platform specific.

    The package has no extension modules, so setuptools would treat it as
    pure Python, but it contains compiled libraries.
    """

    def has_ext_modules(self):
        return True


class PlatformWheel(bdist_wheel):
    """
    Tag the wheel py3-none-<platform>.

    The library is loaded with ctypes, so the wheel depends on the platform
    but not on the Python version or ABI.
    """

    def get_tag(self):
        _, _, platform = super().get_tag()
        return 'py3', 'none', platform


setup(
    distclass=BinaryDistribution,
    cmdclass={'build_py': CustomBuild, 'bdist_wheel': PlatformWheel},
)
