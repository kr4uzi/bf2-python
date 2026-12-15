"""Opt in to a limited os.py before importing socket on Win32 BF2 Python 2.3.4."""
import imp
import sys

names = sys.builtin_module_names
if sys.platform == 'win32' and 'nt' not in names and 'nt' not in sys.modules:
    sys.modules['nt'] = imp.new_module('nt')
    try:
        sys.builtin_module_names = names + ('nt',)
        import os
    finally:
        sys.builtin_module_names = names
        del sys.modules['nt']
