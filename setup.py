"""
setup.py — GCPM custom build hook (metadata lives in pyproject.toml)
Author: Xiangning Chu (chuxiangning_at_gmail.com)
"""
import os
import subprocess
from setuptools import setup
from setuptools.command.build_py import build_py


class CustomBuild(build_py):
    """Compile gcpm_v24.so before installing Python files."""

    def run(self):
        native_dir = os.path.join(os.path.dirname(__file__), 'GCPM', '_native')
        print(f"Building native library in {native_dir}...")
        subprocess.check_call(['make', '-C', native_dir])
        super().run()


setup(
    cmdclass={'build_py': CustomBuild},
)
