"""
GCPM — Global Core Plasma Model Python package
Author: Xiangning Chu (chuxiangning_at_gmail.com)
"""
__version__ = '0.1.0'

from .gcpm_v24 import gcpm_v24


def __getattr__(name):
    if name == "plot_equator_slice":
        from .plot_equatorial import plot_equator_slice
        return plot_equator_slice
    if name == "plot_meridian_slice":
        from .plot_meridian import plot_meridian_slice
        return plot_meridian_slice
    raise AttributeError(f"module 'GCPM' has no attribute {name!r}")
