"""The account the process runs as, read from the operating system.

The name comes from the system's account records, not from environment
variables such as LOGNAME or USERNAME, which any caller can set to anything. It
is the account of the process, so under sudo it is root, and a process whose
user id has no account record gets no name at all.
"""

import ctypes
import os
import sys
from collections.abc import Callable
from typing import Any

# NameSamCompatible in the EXTENDED_NAME_FORMAT of the Windows API: DOMAIN\name.
_SAM_COMPATIBLE = 2

# What GetUserNameExW is: (format, buffer or None, pointer to the size) -> success.
AccountApi = Callable[[int, Any, Any], bool]


def system_user() -> str:
    """The name of the account running this process, as the system gives it.

    On Windows that is DOMAIN\\name, with the domain or the machine name. Raises
    OSError or KeyError when the system has no record of the account.
    """
    if sys.platform == "win32":
        # Not run by the tests on macOS or Linux: it needs Windows to be checked.
        return windows_account(_windows_api())
    import pwd

    return pwd.getpwuid(os.geteuid()).pw_name


def windows_account(get_user_name: AccountApi) -> str:
    """The DOMAIN\\name the Windows call gives, in the two calls it needs.

    The first call has no buffer, fails, and says how large a buffer is needed.
    It is a parameter so that the steps can be tested on any platform.
    """
    size = ctypes.c_ulong(0)
    get_user_name(_SAM_COMPATIBLE, None, ctypes.pointer(size))
    if size.value == 0:
        raise OSError("the system gave no account name")
    buffer = ctypes.create_unicode_buffer(size.value)
    if not get_user_name(_SAM_COMPATIBLE, buffer, ctypes.pointer(size)):
        raise OSError("the system gave no account name")
    return buffer.value


def _windows_api() -> AccountApi:  # pragma: no cover - needs Windows
    # Windows only; on other platforms the type checker leaves the rest out.
    if sys.platform != "win32":
        raise OSError("the Windows account call exists only on Windows")
    from ctypes import wintypes

    function = ctypes.WinDLL("secur32", use_last_error=True).GetUserNameExW
    function.argtypes = [ctypes.c_int, wintypes.LPWSTR, ctypes.POINTER(ctypes.c_ulong)]
    function.restype = wintypes.BOOLEAN
    return function  # type: ignore[no-any-return]
