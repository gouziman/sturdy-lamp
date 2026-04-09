"""
Windows compatibility module for SWE-smith
This module should be imported BEFORE any swebench imports
"""
import sys
import os
from pathlib import Path


def setup_windows_compatibility():
    """
    Set up Windows compatibility for SWE-smith
    """
    if sys.platform != 'win32':
        return True

    print("Setting up Windows compatibility for SWE-smith...")

    if 'resource' not in sys.modules:
        class ResourceModule:
            RLIMIT_AS = 0
            RLIMIT_CORE = 1
            RLIMIT_CPU = 2
            RLIMIT_DATA = 3
            RLIMIT_FSIZE = 4
            RLIMIT_MEMLOCK = 5
            RLIMIT_NOFILE = 6
            RLIMIT_NPROC = 7
            RLIMIT_RSS = 8
            RLIMIT_STACK = 9

            RLIM_INFINITY = 2 ** 32 - 1

            @staticmethod
            def getrlimit(resource):
                return (ResourceModule.RLIM_INFINITY, ResourceModule.RLIM_INFINITY)

            @staticmethod
            def setrlimit(resource, limits):
                pass

            @staticmethod
            def getrusage(who):
                return (0.0, 0.0, 0, 0, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 0, 0)

        sys.modules['resource'] = ResourceModule()
        print("  - Mock resource module installed")

    return True


setup_windows_compatibility()
