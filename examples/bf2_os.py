"""Opt in to a limited os.py before importing socket on BF2 Python 2.3.4."""
import imp
import sys

names = sys.builtin_module_names
# Both DICE Linux 1.5 server runtimes report 'unknown'.
backend = {'win32': 'nt', 'linux2': 'posix', 'unknown': 'posix'}.get(sys.platform)
if backend and backend not in names and backend not in sys.modules:
    sys.modules[backend] = imp.new_module(backend)
    try:
        sys.builtin_module_names = names + (backend,)
        # Python 2.3 can leave os.py partially loaded when startup imports
        # warnings -> linecache -> os before any application code runs.
        partial = sys.modules.get('os')
        if hasattr(partial, '_names') and not hasattr(partial, 'path'):
            del sys.modules['os']  # 2.3 reload() ignores ZIP importers.
        import os
    finally:
        sys.builtin_module_names = names
        del sys.modules[backend]
