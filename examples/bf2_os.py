"""Opt in to a limited os.py before importing socket on BF2 Python 2.3.4."""
import imp
import sys

names = sys.builtin_module_names
backend = {'win32': 'nt', 'linux2': 'posix'}.get(sys.platform)
if backend and backend not in names and backend not in sys.modules:
    sys.modules[backend] = imp.new_module(backend)
    try:
        sys.builtin_module_names = names + (backend,)
        import os
    finally:
        sys.builtin_module_names = names
        del sys.modules[backend]
