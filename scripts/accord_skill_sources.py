"""Render common coordination duties and publish a new projection atomically."""

from contextlib import contextmanager
import ctypes
import errno
import os
from pathlib import Path
import re
import shutil
import sys


ENTRY = "deliver-demand-driven-outcome"
ENTRY_SOURCE = "product/skill-sources/deliver-demand-driven-outcome.md"
FOUNDATION_SOURCE = "product/skill-sources/meta-guidance.md"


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
    """Create a staging directory whose children inherit parent permissions."""
    parent_path = Path(parent)
    for _ in range(100):
        candidate = parent_path / f"{prefix}{os.urandom(6).hex()}"
        try:
            if sys.platform == "win32":
                os.mkdir(candidate)
            else:
                os.mkdir(candidate, 0o700)
            break
        except FileExistsError:
            continue
    else:
        raise FileExistsError(errno.EEXIST, os.strerror(errno.EEXIST), parent_path / f"{prefix}*")
    try:
        yield str(candidate)
    finally:
        if candidate.exists():
            shutil.rmtree(candidate)


def write_new_projection(output, content):
    """Publish a fully written Skill without overwriting an existing destination."""
    with _staging_directory(output.parent, ".accord-skill-") as temporary:
        staged = Path(temporary) / "SKILL.md"
        if staged.write_bytes(content) != len(content):
            raise OSError("Incomplete Skill projection")
        if os.name == "nt":
            staged.rename(output)  # Windows rename refuses an existing destination.
            return
        try:
            os.link(staged, output)
            return
        except OSError as error:
            if error.errno not in (errno.EPERM, errno.ENOSYS, errno.EOPNOTSUPP):
                raise
            raise OSError(error.errno, "Select a destination filesystem that permits hard links", output) from error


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
    if output.exists() or output.is_symlink():
        raise FileExistsError(errno.EEXIST, os.strerror(errno.EEXIST), output)
    # Discovery can see the temporary wrapper, but the package is one level inside it.
    published = False
    try:
        with _staging_directory(output.parent, ".accord-package-") as temporary:
            staged = Path(temporary) / "package"
            staged.mkdir()
            for name, data in members.items():
                relative = Path(name)
                if not relative.parts or relative.anchor or ".." in relative.parts:
                    raise ValueError(f"Invalid relative package member: {name}")
                target = staged / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                if target.write_bytes(data) != len(data):
                    raise OSError(f"Short write at {target}")
            _rename_new_directory(staged, output)
            published = True
    except OSError as error:
        if published:
            raise OSError(f"Package published at {output}. Staging cleanup failed ({error})") from error
        raise
