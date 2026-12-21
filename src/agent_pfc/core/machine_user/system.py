"""The account the process runs as, read from the operating system.

The name comes from the system's account records, not from environment
variables such as LOGNAME or USERNAME, which any caller can set to anything.
"""

import os
import sys


def system_user() -> str:
    """The name of the account running this process, as the system gives it.

    On Windows that is DOMAIN\\name, with the domain or the machine name. Raises
    OSError or KeyError when the system has no record of the account.
    """
    if sys.platform == "win32":
        # Not run by the tests on macOS or Linux: it needs Windows to be checked.
        import ctypes

        sam_compatible = 2  # NameSamCompatible: DOMAIN\name
        get_user_name = ctypes.windll.secur32.GetUserNameExW
        size = ctypes.c_ulong(0)
        # The first call fails, and says how large a buffer the name needs.
        get_user_name(sam_compatible, None, ctypes.byref(size))
        buffer = ctypes.create_unicode_buffer(size.value)
        if not get_user_name(sam_compatible, buffer, ctypes.byref(size)):
            raise OSError("the system gave no account name")
        return buffer.value
    import pwd

    return pwd.getpwuid(os.geteuid()).pw_name
