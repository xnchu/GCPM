"""
_plot_utils.py — shared plot utilities for GCPM package
Author: Xiangning Chu (chuxiangning_at_gmail.com)
"""
import numpy as np
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt


def plot_earth_xy(ax):
    """Draw filled Earth disk on an equatorial (x-y) axes."""
    theta = np.linspace(0, 2 * np.pi, 360)
    ax.fill(np.cos(theta), np.sin(theta), color='lightgray', zorder=5)
    ax.plot(np.cos(theta), np.sin(theta), 'k-', lw=0.8, zorder=6)


def plot_earth_rz(ax):
    """Draw filled Earth disk on a meridional (rho-z) axes."""
    theta = np.linspace(0, 2 * np.pi, 360)
    ax.fill(np.cos(theta), np.sin(theta), color='lightgray', zorder=5)
    ax.plot(np.cos(theta), np.sin(theta), 'k-', lw=0.8, zorder=6)
