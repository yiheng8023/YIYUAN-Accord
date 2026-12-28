"""Isolated Git environment for disposable repositories owned by tests."""

from contextlib import contextmanager
import os


def _native_blanks():
    if os.name != 'nt':
        return set()
    import ctypes
    get_value = ctypes.WinDLL('kernel32', use_last_error=True).GetEnvironmentVariableW
    get_value.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint32]
    get_value.restype = ctypes.c_uint32
    return {key for key, value in os.environ.items()
            if value == '' and get_value(key, None, 0) == 1}


def _apply_environment(values, native_blanks):
    for key in os.environ.keys() - values.keys():
        del os.environ[key]
    for key, value in values.items():
        if os.environ.get(key) != value:
            os.environ[key] = value
    if os.name == 'nt':
        # Windows CRT assignment of "" deletes the native variable even
        # when Python still reports "". Bare children inherit this block.
        import ctypes
        set_value = ctypes.WinDLL('kernel32', use_last_error=True).SetEnvironmentVariableW
        set_value.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p]
        set_value.restype = ctypes.c_int
        for key in _native_blanks() ^ native_blanks:
            if not set_value(key, '' if key in native_blanks else None):
                raise ctypes.WinError(ctypes.get_last_error())


@contextmanager
def scoped_environment(values=None, *, clear=False, **changes):
    """Scope real child-process routing without clearing unrelated variables."""
    original = dict(os.environ)
    blanks = _native_blanks()
    updated = {} if clear else original.copy()
    wanted = set() if clear else blanks.copy()
    for key, value in dict(values or {}, **changes).items():
        key = key.upper() if os.name == 'nt' else key
        updated[key] = value
        if value == '':
            wanted.add(key)
        else:
            wanted.discard(key)
    try:
        _apply_environment(updated, wanted)
        yield os.environ
    finally:
        _apply_environment(original, blanks)


def owned_git_environment():
    """Route fixture commands independently of the caller's Git configuration."""
    environment = {key: value for key, value in os.environ.items()
                   if not key.startswith('GIT_')}
    environment.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull,
                       GIT_CONFIG_SYSTEM=os.devnull, GIT_CONFIG_COUNT='1',
                       GIT_CONFIG_KEY_0='gc.autoDetach', GIT_CONFIG_VALUE_0='false')
    return environment
