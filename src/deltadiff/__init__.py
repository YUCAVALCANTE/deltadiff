"""Exact, local comparison of keyed datasets."""

from .core import ComparisonError, Diff, compare, compare_files

__version__ = "0.1.0a1"
__all__ = ["ComparisonError", "Diff", "__version__", "compare", "compare_files"]
