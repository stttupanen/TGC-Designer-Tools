"""Lets NumPy 1.x load .npy / pickle files that were saved with NumPy 2.x.

Pickled arrays saved by NumPy 2 refer to modules such as "numpy._core.multiarray", which NumPy 1.x
calls "numpy.core.multiarray".  Loading them then fails with errors like:
    ModuleNotFoundError: No module named 'numpy._core'
    ModuleNotFoundError: No module named 'numpy._core.multiarray'
(NumPy 1.26 ships a small "numpy._core" stub, but it is incomplete, and a PyInstaller exe only
bundles part of it.)

On NumPy 1.x, importing this module maps every "numpy._core[.xxx]" import onto "numpy.core[.xxx]".
It does nothing on NumPy 2.
"""
import importlib
import importlib.abc
import importlib.util
import sys

import numpy

if int(numpy.__version__.split(".")[0]) < 2:
    import numpy.core  # noqa: F401

    class _AliasLoader(importlib.abc.Loader):
        def __init__(self, target):
            self.target = target

        def create_module(self, spec):
            return importlib.import_module(self.target)  # hand back the real numpy.core module

        def exec_module(self, module):
            pass

    class _NumpyCoreAliasFinder(importlib.abc.MetaPathFinder):
        def find_spec(self, fullname, path=None, target=None):
            if fullname == "numpy._core" or fullname.startswith("numpy._core."):
                real = "numpy.core" + fullname[len("numpy._core"):]
                try:
                    importlib.import_module(real)
                except ImportError:
                    return None
                return importlib.util.spec_from_loader(fullname, _AliasLoader(real))
            return None

    # Forget any (partial) numpy._core stub that was already imported, then let our finder win over it
    for _name in [n for n in sys.modules if n == "numpy._core" or n.startswith("numpy._core.")]:
        del sys.modules[_name]
    if not any(isinstance(f, _NumpyCoreAliasFinder) for f in sys.meta_path):
        sys.meta_path.insert(0, _NumpyCoreAliasFinder())
