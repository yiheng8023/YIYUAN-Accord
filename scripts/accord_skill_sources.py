"""Render common coordination duties and publish a new projection atomically."""

from contextlib import contextmanager
import ctypes
from ctypes import wintypes
import errno
from functools import lru_cache
import os
from pathlib import Path
import re
import shutil
import stat
import sys


ENTRY = "deliver-demand-driven-outcome"
ENTRY_SOURCE = "product/skill-sources/deliver-demand-driven-outcome.md"
FOUNDATION_SOURCE = "product/skill-sources/meta-guidance.md"


def preview_version(version, adapter):
    """Keep numeric development revisions separate from adapter identifiers."""
    pattern = r"(\d+\.\d+\.\d+)(-dev\.[1-9][0-9]*)?(\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?"
    match = re.fullmatch(pattern, version, re.ASCII) if isinstance(version, str) else None
    if not match:
        raise ValueError("Expected a current Accord version")
    base, stage, metadata = match.groups()
    # A preview of the stable source follows dev.N but precedes the release.
    return base + (stage or "-preview") + "." + adapter + (metadata or "")


def compose_entry(source, host_intro=None):
    """Render the Skill, collecting the named duties without exposing source markers."""
    text = source.decode("utf-8").replace("\r\n", "\n")
    header = re.match(r"\A---\n(.+?)\n---\n", text, re.DOTALL)
    fields = header[1].splitlines() if header else []
    metadata = dict(line.split(": ", 1) for line in fields if ": " in line)
    if (len(fields) != 2 or metadata.get("name") != ENTRY or
            not metadata.get("description", "").strip()):
        raise ValueError("Invalid coordination Skill metadata")
    # The released Codex entry parser consumes these two fields in this order.
    text = f"---\nname: {ENTRY}\ndescription: {metadata['description']}\n---\n" + text[header.end():]
    roles = {"host-entry", "scope", "action", "verification"}
    sections = {}

    def render(match):
        role, body = match.groups()
        if role not in roles or role in sections or not body.strip() or "<!-- accord:" in body:
            raise ValueError(f"Invalid coordination Skill section: {role}")
        sections[role] = body
        return host_intro if role == "host-entry" and host_intro is not None else body

    rendered = re.sub(r"^<!-- accord:([\w-]+) -->\n(.*?)\n^<!-- /accord -->$",
                      render, text, flags=re.MULTILINE | re.DOTALL)
    if sections.keys() != roles or "<!-- accord:" in rendered or "<!-- /accord" in rendered:
        raise ValueError("Incomplete or unmatched coordination Skill sections")
    skill = rendered.encode("utf-8")
    if len(skill) > 10000:
        raise ValueError("Coordination Skill exceeds the 10000-byte input limit")
    return skill, sections


@contextmanager
def _staging_directory(parent, prefix):
    """Create a private staging directory; clean up while keeping non-absence errors visible."""
    parent_path = Path(parent)
    for _ in range(100):
        candidate = parent_path / f"{prefix}{os.urandom(6).hex()}"
        try:
            os.mkdir(candidate, 0o700)
            break
        except FileExistsError:
            continue
    else:
        raise FileExistsError(errno.EEXIST, os.strerror(errno.EEXIST), parent_path / f"{prefix}*")
    try:
        yield str(candidate)
    finally:
        try:
            shutil.rmtree(candidate)
        except FileNotFoundError:
            pass


_FILE_PERSISTENT_ACLS = 0x00000008
_FILE_ATTRIBUTE_REPARSE_POINT = 0x0400
_SE_FILE_OBJECT = 1
_DACL_SECURITY_INFORMATION = 0x00000004
_ALL_SD_INFO = 0x00000007
_UNPROTECTED_DACL = 0x20000000
_SE_DACL_PRESENT = 0x0004
_SE_DACL_AUTO_INHERITED = 0x0400
_SE_DACL_PROTECTED = 0x1000
_SD_DACL_CONTROL_MASK = _SE_DACL_PRESENT | _SE_DACL_AUTO_INHERITED | _SE_DACL_PROTECTED
_INHERITED_ACE = 0x10
_ACL_REVISION = 2
_ACL_SIZE_INFORMATION_CLASS = 2
_SEF_INHERIT_FLAGS = 0x01 | 0x08 | 0x10
_FILE_READ_DATA = 0x0001
_READ_CONTROL = 0x00020000
_WRITE_DAC = 0x00040000
_FILE_READ_ATTRIBUTES = 0x0080
_LOCKED_MEMBER_ACCESS = _FILE_READ_DATA | _READ_CONTROL | _WRITE_DAC | _FILE_READ_ATTRIBUTES
_FILE_SHARE_ALL = 0x00000007
_FILE_SHARE_NO_DELETE = 0x00000003
_OPEN_EXISTING = 3
_FILE_FLAG_BACKUP_SEMANTICS = 0x02000000
_FILE_FLAG_OPEN_REPARSE_POINT = 0x00200000
_TOKEN_QUERY = 0x0008
_ERROR_NO_TOKEN = 1008
_INVALID_HANDLE = ctypes.c_void_p(-1).value


class _GENERIC_MAPPING(ctypes.Structure):
    _fields_ = [("GenericRead", wintypes.DWORD), ("GenericWrite", wintypes.DWORD),
                ("GenericExecute", wintypes.DWORD), ("GenericAll", wintypes.DWORD)]


class _BY_HANDLE_FILE_INFORMATION(ctypes.Structure):
    _fields_ = [("dwFileAttributes", wintypes.DWORD), ("ftCreationTime", wintypes.FILETIME),
                ("ftLastAccessTime", wintypes.FILETIME), ("ftLastWriteTime", wintypes.FILETIME),
                ("dwVolumeSerialNumber", wintypes.DWORD), ("nFileSizeHigh", wintypes.DWORD),
                ("nFileSizeLow", wintypes.DWORD), ("nNumberOfLinks", wintypes.DWORD),
                ("nFileIndexHigh", wintypes.DWORD), ("nFileIndexLow", wintypes.DWORD)]


class _ACL_SIZE_INFORMATION(ctypes.Structure):
    _fields_ = [("AceCount", wintypes.DWORD), ("AclBytesInUse", wintypes.DWORD),
                ("AclBytesFree", wintypes.DWORD)]


class _ACE_HEADER(ctypes.Structure):
    _fields_ = [("AceType", ctypes.c_ubyte), ("AceFlags", ctypes.c_ubyte), ("AceSize", wintypes.WORD)]


@lru_cache(maxsize=1)
def _win32_apis():
    pv, dw, lp, h = ctypes.POINTER(ctypes.c_void_p), wintypes.DWORD, wintypes.LPWSTR, wintypes.HANDLE
    lpc, bl, vp = wintypes.LPCWSTR, wintypes.BOOL, ctypes.c_void_p
    p_dw, p_bl = ctypes.POINTER(dw), ctypes.POINTER(bl)
    k32, adv = ctypes.WinDLL("kernel32", use_last_error=True), ctypes.WinDLL("advapi32", use_last_error=True)
    specs = (
        (k32.CreateFileW, [lpc, dw, dw, vp, dw, dw, h], h),
        (k32.CloseHandle, [h], bl),
        (k32.LocalFree, [vp], vp),
        (k32.GetFileInformationByHandle, [h, ctypes.POINTER(_BY_HANDLE_FILE_INFORMATION)], bl),
        (k32.GetFinalPathNameByHandleW, [h, lp, dw, dw], dw),
        (k32.GetVolumeInformationByHandleW, [h, lp, dw, p_dw, p_dw, p_dw, lp, dw], bl),
        (k32.GetCurrentProcess, [], h),
        (k32.GetCurrentThread, [], h),
        (adv.OpenThreadToken, [h, dw, bl, ctypes.POINTER(h)], bl),
        (adv.OpenProcessToken, [h, dw, ctypes.POINTER(h)], bl),
        (adv.GetSecurityInfo, [h, ctypes.c_int, dw, pv, pv, pv, pv, pv], dw),
        (adv.SetNamedSecurityInfoW, [lp, ctypes.c_int, dw, vp, vp, vp, vp], dw),
        (adv.ConvertSecurityDescriptorToStringSecurityDescriptorW, [vp, dw, dw, pv, vp], bl),
        (adv.GetSecurityDescriptorControl, [vp, ctypes.POINTER(wintypes.WORD), p_dw], bl),
        (adv.GetSecurityDescriptorDacl, [vp, p_bl, pv, p_bl], bl),
        (adv.InitializeAcl, [vp, dw, dw], bl),
        (adv.GetAclInformation, [vp, vp, dw, ctypes.c_int], bl),
        (adv.GetAce, [vp, dw, pv], bl),
        (adv.AddAce, [vp, dw, dw, vp, dw], bl),
        (adv.CreatePrivateObjectSecurityEx, [vp, vp, pv, vp, bl, dw, h, ctypes.POINTER(_GENERIC_MAPPING)], bl),
        (adv.DestroyPrivateObjectSecurity, [pv], bl),
    )
    for fn, args, res in specs:
        fn.argtypes, fn.restype = args, res
    return k32, adv, _GENERIC_MAPPING(0x00120089, 0x00120116, 0x001200A0, 0x001F01FF)


def _open_win32_handle(path, access, share=_FILE_SHARE_ALL, no_reparse=True):
    k32, _, _ = _win32_apis()
    flags = _FILE_FLAG_BACKUP_SEMANTICS | (_FILE_FLAG_OPEN_REPARSE_POINT if no_reparse else 0)
    handle = k32.CreateFileW(str(path), access, share, None, _OPEN_EXISTING, flags, None)
    if handle == _INVALID_HANDLE:
        raise ctypes.WinError(ctypes.get_last_error())
    return handle


def _handle_identity(handle):
    k32, _, _ = _win32_apis()
    info = _BY_HANDLE_FILE_INFORMATION()
    if not k32.GetFileInformationByHandle(handle, ctypes.byref(info)):
        raise ctypes.WinError(ctypes.get_last_error())
    return (info.dwVolumeSerialNumber, (info.nFileIndexHigh << 32) | info.nFileIndexLow,
            bool(info.dwFileAttributes & _FILE_ATTRIBUTE_REPARSE_POINT))


def _final_path_by_handle(handle):
    k32, _, _ = _win32_apis()
    size = k32.GetFinalPathNameByHandleW(handle, None, 0, 0)
    if not size:
        raise ctypes.WinError(ctypes.get_last_error())
    buf = ctypes.create_unicode_buffer(size)
    if not k32.GetFinalPathNameByHandleW(handle, buf, size, 0):
        raise ctypes.WinError(ctypes.get_last_error())
    return buf.value


def _sd_to_dacl_sddl(sd):
    k32, adv, _ = _win32_apis()
    text = ctypes.c_void_p()
    if not adv.ConvertSecurityDescriptorToStringSecurityDescriptorW(
            sd, 1, _DACL_SECURITY_INFORMATION, ctypes.byref(text), None):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return ctypes.wstring_at(text.value)
    finally:
        k32.LocalFree(text)


def _sd_dacl_state(sd):
    _, adv, _ = _win32_apis()
    present, defaulted, dacl = wintypes.BOOL(), wintypes.BOOL(), ctypes.c_void_p()
    if not adv.GetSecurityDescriptorDacl(
            sd, ctypes.byref(present), ctypes.byref(dacl), ctypes.byref(defaulted)):
        raise ctypes.WinError(ctypes.get_last_error())
    control, revision = wintypes.WORD(), wintypes.DWORD()
    if not adv.GetSecurityDescriptorControl(sd, ctypes.byref(control), ctypes.byref(revision)):
        raise ctypes.WinError(ctypes.get_last_error())
    return (_sd_to_dacl_sddl(sd), bool(present.value), bool(dacl.value),
            control.value & _SD_DACL_CONTROL_MASK)


def _handle_dacl_info(handle, path=""):
    k32, adv, _ = _win32_apis()
    sd = ctypes.c_void_p()
    st = adv.GetSecurityInfo(handle, _SE_FILE_OBJECT, _DACL_SECURITY_INFORMATION,
                             None, None, None, None, ctypes.byref(sd))
    if st:
        raise OSError(None, f"GetSecurityInfo failed ({st})", str(path), st)
    try:
        return _sd_dacl_state(sd)
    finally:
        k32.LocalFree(sd)


def _handle_dacl_sddl(handle, path=""):
    return _handle_dacl_info(handle, path)[0]


def _handle_has_persistent_acls(handle):
    k32, _, _ = _win32_apis()
    fs_flags = wintypes.DWORD()
    if not k32.GetVolumeInformationByHandleW(
            handle, None, 0, None, None, ctypes.byref(fs_flags), None, 0):
        raise ctypes.WinError(ctypes.get_last_error())
    return bool(fs_flags.value & _FILE_PERSISTENT_ACLS)


def _volume_has_persistent_acls(path):
    k32, _, _ = _win32_apis()
    handle = _open_win32_handle(Path(path).absolute(), _FILE_READ_ATTRIBUTES, no_reparse=False)
    try:
        return _handle_has_persistent_acls(handle)
    finally:
        k32.CloseHandle(handle)


def _check_new_destination(output):
    """Diagnose setup errors before staging. Publication still requires exclusive creation."""
    if output.exists() or output.is_symlink():
        raise FileExistsError(errno.EEXIST, os.strerror(errno.EEXIST), output)
    parent = output.parent
    try:
        mode = parent.stat().st_mode
    except FileNotFoundError as error:
        raise FileNotFoundError(
            errno.ENOENT, "Output folder missing. Choose an existing directory", str(parent)
        ) from error
    if not stat.S_ISDIR(mode):
        raise NotADirectoryError(errno.ENOTDIR, "Output parent must be a directory", str(parent))
    if os.name == "nt" and not _volume_has_persistent_acls(parent):
        raise OSError(errno.ENOTSUP, "Select a destination filesystem that supports persistent ACLs", output)


def _dacl_apply_spec(sd):
    _, adv, _ = _win32_apis()
    present, defaulted, dacl = wintypes.BOOL(), wintypes.BOOL(), ctypes.c_void_p()
    if not adv.GetSecurityDescriptorDacl(
            sd, ctypes.byref(present), ctypes.byref(dacl), ctypes.byref(defaulted)):
        raise ctypes.WinError(ctypes.get_last_error())
    if not present.value or not dacl.value:
        return "null", None
    info = _ACL_SIZE_INFORMATION()
    if not adv.GetAclInformation(
            dacl, ctypes.byref(info), ctypes.sizeof(info), _ACL_SIZE_INFORMATION_CLASS):
        raise ctypes.WinError(ctypes.get_last_error())
    explicit = []
    for idx in range(info.AceCount):
        ace = ctypes.c_void_p()
        if not adv.GetAce(dacl, idx, ctypes.byref(ace)):
            raise ctypes.WinError(ctypes.get_last_error())
        header = _ACE_HEADER.from_address(ace.value)
        if not (header.AceFlags & _INHERITED_ACE):
            explicit.append((ace, header.AceSize))
    if not explicit:
        return "inherit", None
    size = 8 + sum(ace_size for _, ace_size in explicit)
    buf = ctypes.create_string_buffer(size)
    if not adv.InitializeAcl(buf, size, _ACL_REVISION):
        raise ctypes.WinError(ctypes.get_last_error())
    for ace, ace_size in explicit:
        if not adv.AddAce(buf, _ACL_REVISION, 0xFFFFFFFF, ace, ace_size):
            raise ctypes.WinError(ctypes.get_last_error())
    return "explicit", bytes(buf)


def _prepare_windows_publish_plan(parent_dir, staged_root, tree_entries):
    """Capture trusted parent identity/SD and derive expected per-object DACLs in memory."""
    if os.name != "nt":
        return None
    if not _volume_has_persistent_acls(parent_dir):
        raise OSError(errno.ENOTSUP, "Select a destination filesystem that supports persistent ACLs", str(parent_dir))
    k32, adv, mapping = _win32_apis()
    token = wintypes.HANDLE()
    parent_sd = ctypes.c_void_p()
    derived_sds = {}
    expected_ids = {}
    expected_states = {}
    dacl_specs = {}
    h_parent = None
    try:
        if not adv.OpenThreadToken(k32.GetCurrentThread(), _TOKEN_QUERY, True, ctypes.byref(token)):
            if ctypes.get_last_error() != _ERROR_NO_TOKEN:
                raise ctypes.WinError(ctypes.get_last_error())
            if not adv.OpenProcessToken(k32.GetCurrentProcess(), _TOKEN_QUERY, ctypes.byref(token)):
                raise ctypes.WinError(ctypes.get_last_error())
        h_parent = _open_win32_handle(
            Path(parent_dir).absolute(), _READ_CONTROL | _FILE_READ_ATTRIBUTES, no_reparse=False)
        if not _handle_has_persistent_acls(h_parent):
            raise OSError(errno.ENOTSUP, "Select a destination filesystem that supports persistent ACLs", str(parent_dir))
        pvol, pfid, _ = _handle_identity(h_parent)
        parent_final = _final_path_by_handle(h_parent)
        st = adv.GetSecurityInfo(h_parent, _SE_FILE_OBJECT, _ALL_SD_INFO,
                                 None, None, None, None, ctypes.byref(parent_sd))
        if st:
            raise OSError(None, f"GetSecurityInfo failed ({st})", str(parent_dir), st)
        for rel, is_dir in tree_entries:
            target = staged_root if rel == "." else staged_root / rel
            h_item = _open_win32_handle(target, _FILE_READ_ATTRIBUTES)
            try:
                ivol, ifid, is_rep = _handle_identity(h_item)
            finally:
                k32.CloseHandle(h_item)
            if is_rep:
                raise OSError(errno.EACCES, "Unexpected reparse point in staging tree", str(target))
            expected_ids[rel] = (ivol, ifid)
            in_sd = parent_sd if rel == "." else derived_sds[Path(rel).parent.as_posix()]
            child_sd = ctypes.c_void_p()
            if not adv.CreatePrivateObjectSecurityEx(
                    in_sd, None, ctypes.byref(child_sd), None, bool(is_dir),
                    _SEF_INHERIT_FLAGS, token, ctypes.byref(mapping)):
                raise ctypes.WinError(ctypes.get_last_error())
            derived_sds[rel] = child_sd
            spec = _dacl_apply_spec(child_sd)
            if spec[0] == "null":
                raise OSError(
                    errno.EACCES,
                    "Cannot preserve native creation DACL without inheritable parent ACEs or a token default DACL",
                    str(parent_dir),
                )
            expected_states[rel] = _sd_dacl_state(child_sd)
            dacl_specs[rel] = spec
    finally:
        for sd in derived_sds.values():
            adv.DestroyPrivateObjectSecurity(ctypes.byref(sd))
        if parent_sd.value:
            k32.LocalFree(parent_sd)
        if h_parent is not None:
            k32.CloseHandle(h_parent)
        if token.value:
            k32.CloseHandle(token)
    return {
        "parent_id": (pvol, pfid),
        "parent_final": parent_final,
        "expected_ids": expected_ids,
        "expected_states": expected_states,
        "dacl_specs": dacl_specs,
    }


def _finalize_windows_access(output, plan):
    """Apply parent-inherited DACLs to the published object and verify every member by handle."""
    if os.name != "nt" or plan is None:
        return
    k32, adv, _ = _win32_apis()
    handles = {}
    finals = {}
    try:
        h_root = _open_win32_handle(output, _LOCKED_MEMBER_ACCESS, share=_FILE_SHARE_NO_DELETE)
        handles["."] = h_root
        vol, fid, is_rep = _handle_identity(h_root)
        if is_rep or (vol, fid) != plan["expected_ids"]["."]:
            raise OSError(errno.EACCES, "Published object identity mismatch", str(output))
        root_final = _final_path_by_handle(h_root)
        expected_root = plan["parent_final"].rstrip("\\") + "\\" + output.name
        if root_final.casefold() != expected_root.casefold():
            raise OSError(errno.EACCES, "Published object path escaped expected parent", str(output))
        finals["."] = root_final
        h_parent = _open_win32_handle(Path(root_final).parent, _FILE_READ_ATTRIBUTES)
        try:
            pvol, pfid, p_rep = _handle_identity(h_parent)
        finally:
            k32.CloseHandle(h_parent)
        if p_rep or (pvol, pfid) != plan["parent_id"]:
            raise OSError(errno.EACCES, "Destination parent identity changed", str(output))

        for rel in plan["expected_states"]:
            if rel == ".":
                continue
            h_item = _open_win32_handle(
                Path(root_final) / rel, _LOCKED_MEMBER_ACCESS, share=_FILE_SHARE_NO_DELETE)
            handles[rel] = h_item
            ivol, ifid, irep = _handle_identity(h_item)
            item_final = _final_path_by_handle(h_item)
            expected_item = root_final.rstrip("\\") + "\\" + rel.replace("/", "\\")
            if irep or (ivol, ifid) != plan["expected_ids"][rel] or (
                    item_final.casefold() != expected_item.casefold()):
                raise OSError(errno.EACCES, f"Published member mismatch at {rel}", str(output))
            finals[rel] = item_final

        empty_acl = ctypes.create_string_buffer(8)
        if not adv.InitializeAcl(empty_acl, 8, _ACL_REVISION):
            raise ctypes.WinError(ctypes.get_last_error())
        for rel, final_path in finals.items():
            mode, explicit = plan["dacl_specs"][rel]
            if rel == "." or mode != "inherit":
                acl_buf = empty_acl if mode == "inherit" else ctypes.create_string_buffer(explicit, len(explicit))
                st = adv.SetNamedSecurityInfoW(
                    final_path, _SE_FILE_OBJECT, _DACL_SECURITY_INFORMATION | _UNPROTECTED_DACL,
                    None, None, acl_buf, None)
                if st:
                    raise OSError(None, f"SetNamedSecurityInfoW failed ({st})", str(output), st)

        for rel, h_item in handles.items():
            ivol, ifid, irep = _handle_identity(h_item)
            actual_final = _final_path_by_handle(h_item)
            if irep or (ivol, ifid) != plan["expected_ids"][rel] or (
                    actual_final.casefold() != finals[rel].casefold()):
                raise OSError(errno.EACCES, f"Published object changed during verification at {rel}", str(output))
            if _handle_dacl_info(h_item, output) != plan["expected_states"][rel]:
                raise OSError(errno.EACCES, f"Destination inheritance verification failed at {rel}", str(output))
    finally:
        for handle in handles.values():
            k32.CloseHandle(handle)


def _raise_post_publish_error(kind, output, permissions_verified, access_error, exit_error):
    pending = []
    if not permissions_verified:
        pending.append(f"destination permissions unknown ({access_error or exit_error})")
    if exit_error is not access_error:
        pending.append(f"staging cleanup ({exit_error})")
    raise OSError(
        f"{kind} published at {output}. Incomplete post-publication steps: {'; '.join(pending)}. "
        "Verify the same published object before retrying or resuming."
    ) from exit_error


def write_new_projection(output, content):
    """Publish a fully written Skill without overwriting an existing destination."""
    _check_new_destination(output)
    published = False
    permissions_verified = False
    access_error = None
    try:
        with _staging_directory(output.parent, ".accord-skill-") as temporary:
            staged = Path(temporary) / "SKILL.md"
            if staged.write_bytes(content) != len(content):
                raise OSError("Incomplete Skill projection")
            plan = _prepare_windows_publish_plan(output.parent, staged, [(".", False)])
            if os.name == "nt":
                staged.rename(output)  # Windows rename refuses an existing destination.
            else:
                try:
                    os.link(staged, output)
                except OSError as error:
                    if error.errno not in (errno.EPERM, errno.ENOSYS, errno.EOPNOTSUPP):
                        raise
                    raise OSError(error.errno, "Select a destination filesystem that permits hard links", output) from error
            published = True
            try:
                _finalize_windows_access(output, plan)
                permissions_verified = True
            except OSError as error:
                access_error = error
                raise
    except OSError as error:
        if published:
            _raise_post_publish_error("Projection", output, permissions_verified, access_error, error)
        raise


def _rename_new_directory(staged, output):
    if os.name == "nt":
        staged.rename(output)  # Windows rename refuses an existing destination.
        return

    source, destination = os.fsencode(staged), os.fsencode(output)
    if b"\0" in source or b"\0" in destination:
        raise ValueError("Embedded null byte in package path")
    native = ctypes.CDLL(None, use_errno=True)
    if sys.platform == "linux":
        rename = getattr(native, "renameat2", None)
        path_types = (ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint)
        at_fdcwd, rename_noreplace = -100, 1
        arguments = (at_fdcwd, source, at_fdcwd, destination, rename_noreplace)
    elif sys.platform == "darwin":
        rename = getattr(native, "renamex_np", None)
        path_types = (ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint)
        rename_excl = 4
        arguments = (source, destination, rename_excl)
    else:
        rename = None
    if rename is None:
        raise OSError(errno.ENOTSUP, "Exclusive directory rename is unavailable", output)
    rename.argtypes = path_types
    rename.restype = ctypes.c_int
    if rename(*arguments) != 0:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), output)


def write_new_package_directory(output, members):
    """Expose a complete directory once, at a destination that must be unused."""
    _check_new_destination(output)
    # Discovery can see the temporary wrapper, but the package is one level inside it.
    published = False
    permissions_verified = False
    access_error = None
    try:
        with _staging_directory(output.parent, ".accord-package-") as temporary:
            staged = Path(temporary) / "package"
            staged.mkdir()
            dirs, files = set(), []
            for name, data in members.items():
                relative = Path(name)
                if not relative.parts or relative.anchor or ".." in relative.parts:
                    raise ValueError(f"Invalid relative package member: {name}")
                target = staged / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                if target.write_bytes(data) != len(data):
                    raise OSError(f"Short write at {target}")
                for ancestor in relative.parents:
                    if ancestor != Path("."):
                        dirs.add(ancestor.as_posix())
                files.append(relative.as_posix())
            entries = [(".", True)] + [
                (d, True) for d in sorted(dirs, key=lambda s: (s.count("/"), s))
            ] + [(f, False) for f in sorted(files)]
            plan = _prepare_windows_publish_plan(output.parent, staged, entries)
            _rename_new_directory(staged, output)
            published = True
            try:
                _finalize_windows_access(output, plan)
                permissions_verified = True
            except OSError as error:
                access_error = error
                raise
    except OSError as error:
        if published:
            _raise_post_publish_error("Package", output, permissions_verified, access_error, error)
        raise
