"""
Windows compatibility patch for resource module
This simulates the resource module for Windows
"""
import sys


class ResourceModule:
    """
    Mock resource module for Windows compatibility
    """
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
        """
        Mock getrlimit - return infinity for everything
        """
        return (ResourceModule.RLIM_INFINITY, ResourceModule.RLIM_INFINITY)
    
    @staticmethod
    def setrlimit(resource, limits):
        """
        Mock setrlimit - do nothing on Windows
        """
        pass
    
    @staticmethod
    def getrusage(who):
        """
        Mock getrusage - return zeroed out structure
        """
        return (0.0, 0.0, 0, 0, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 0, 0)


# Install mock resource module
if 'resource' not in sys.modules:
    sys.modules['resource'] = ResourceModule()
    print("Mock resource module installed for Windows compatibility")
