import ast
from datetime import datetime
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile
import time
import tokenize
from unicodedata import normalize
from urllib.parse import urlsplit


# Unicode DerivedCoreProperties.txt, Default_Ignorable_Code_Point.
# str.isprintable already rejects controls, format characters and unassigned
# codes. The remaining marks and fillers must not split a single witness.
_HIDDEN_ID = re.compile(
    r"[\u034f\u115f\u1160\u17b4\u17b5\u180b-\u180d\u180f\u2800\u3164"
    r"\ufe00-\ufe0f\uffa0\U000e0100-\U000e01ef]"
)


def _visible_identifier(value, max_length):
    """Compare original identifiers intact. Reject invisible padding."""
    return (isinstance(value, str) and 0 < len(value) <= max_length
            and value == value.strip() and value.isprintable() and not _HIDDEN_ID.search(value))


_SEMVER_PRERELEASE = (
    r"(?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*)"
    r"(?:\.(?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*))*"
)
_SEMVER_BUILD = r"[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*"
RELEASE_RE = re.compile(
    rf"^v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\."
    rf"(0|[1-9][0-9]*)(?:-({_SEMVER_PRERELEASE}))?"
    rf"(?:\+({_SEMVER_BUILD}))?$"
)
CONTRACT_RELEASE_RE = re.compile(
    r"^v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$"
)
_PUBLIC_RELEASE_FIELDS = (
    "tag", "revision", "releaseKind", "prerelease", "assetPolicy",
    "publishedAt",
)
_EXPECTED_PUBLIC_RELEASE_HISTORY_SHA256 = (
    "f78e018c9607e9928ed6879b3177c0f82ef33e5effa6f58f4d04f57afa6cb938"
)
_EXPECTED_PUBLIC_RELEASE_PROJECTION_SHA256 = (
    "519f08164b98edc3277cb8fb00914e386375b46970517228cdb7ee60b73e6f23"
)


def _public_release_projection_valid(history_text, records, recommendation):
    if not isinstance(history_text, str):
        return False
    kinds = {
        "full-release": "full Release",
        "public-preview": "public prerelease",
    }
    rows = [
        "| `{tag}` | `{revision}` | `{publishedAt}` | {kind} | no attached assets |".format(
            **record, kind=kinds.get(record.get("releaseKind")),
        )
        for record in records
    ] if isinstance(records, list) and all(isinstance(record, dict) for record in records) \
        else []
    heading = "## Public Release ledger"
    next_heading = "## Major boundaries"
    if history_text.count(heading) != 1 or history_text.count(next_heading) != 1:
        return False
    ledger = history_text.split(heading, 1)[1].split(next_heading, 1)[0]
    anchored_projection = history_text.split(next_heading, 1)[0] + next_heading + "\n"
    if (
        sha256(anchored_projection.encode("utf-8")).hexdigest()
        != _EXPECTED_PUBLIC_RELEASE_PROJECTION_SHA256
        or "<!--" in ledger or "-->" in ledger
        or any(marker not in ledger for marker in (
        "derived human-readable projection of the exact",
        "It is not semantic authority or live publication",
        f"currently selects `{recommendation}`",
        ))
    ):
        return False
    projected_table = [
        line for line in ledger.splitlines() if line.lstrip().startswith("|")
    ]
    expected_table = [
        "| Tag | Exact revision | Published at (UTC) | Release kind | Asset policy |",
        "| --- | --- | --- | --- | --- |",
        *rows,
    ]
    return bool(rows) and projected_table == expected_table


def _public_release_record_valid(record, allow_legacy_tag=False):
    if not isinstance(record, dict) or set(record) != set(_PUBLIC_RELEASE_FIELDS):
        return False
    tag = record.get("tag")
    revision = record.get("revision")
    prerelease = record.get("prerelease")
    published_at = record.get("publishedAt")
    full_match = RELEASE_RE.fullmatch(tag) if isinstance(tag, str) else None
    legacy_match = (
        CONTRACT_RELEASE_RE.fullmatch(tag)
        if allow_legacy_tag and isinstance(tag, str) else None
    )
    try:
        parsed_time = datetime.strptime(published_at, "%Y-%m-%dT%H:%M:%SZ")
    except (TypeError, ValueError):
        return False
    return (
        (full_match is not None or legacy_match is not None)
        and re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z",
            published_at or "",
        ) is not None
        and parsed_time.strftime("%Y-%m-%dT%H:%M:%SZ") == published_at
        and isinstance(revision, str)
        and re.fullmatch(r"[0-9a-f]{40}", revision) is not None
        and isinstance(prerelease, bool)
        and prerelease is (full_match is not None and full_match.group(4) is not None)
        and record.get("releaseKind")
        == ("public-preview" if prerelease else "full-release")
        and record.get("assetPolicy") == "no-attached-assets"
    )


def _unique_json_object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError(f"duplicate JSON key: {key}")
        value[key] = item
    return value


def _reject_json_constant(value):
    raise ValueError(f"non-finite JSON number: {value}")


def _strict_json_object(text):
    value = json.loads(
        text,
        object_pairs_hook=_unique_json_object,
        parse_constant=_reject_json_constant,
    )
    if not isinstance(value, dict):
        raise ValueError("top-level JSON value is not an object")
    return value

CONSTITUTION_FIELDS = set((
    "schema id productId identity domainModel purpose successDefinition kernel "
    "hostAdapterStandard learnedFailureStandards qualityInvariants humanAuthority "
    "productBoundary resourceStewardship evidenceBoundary evolutionPolicy authority"
).split())
_LEGACY_PROGRAM_FIELDS = set((
    "schema id productId release distributionVersion historicalRelease releaseIntent constitution acceptance maintenancePlan "
    "status inputEvidence increment releaseProcedure goalModePrompt hostProjections "
    "complexityBudget processLossControl"
).split())
PROGRAM_FIELDS = _LEGACY_PROGRAM_FIELDS | {"maintenanceCycle"}
ACCEPTANCE_FIELDS = set((
    "schema id productId release distributionVersion historicalRelease constitution program canonicalGoalObjectiveSha256 "
    "completionExpression evidenceLanes representativeBehaviorPolicy criteria "
    "candidateVerification releaseAuthorization publicRelease claimCeiling"
).split())
_GIT_CAPTURE_LIMIT = 262_144


def _nonempty_string(value):
    return isinstance(value, str) and bool(value.strip())


def _exact(value, fields, texts=()):
    return (
        isinstance(value, dict) and set(value) == set(fields)
        and all(_nonempty_string(value.get(field)) for field in texts)
    )


def _string_list(value):
    if not isinstance(value, list) or any(
        not _nonempty_string(item) for item in value
    ) or len(value) != len(set(value)):
        return None
    return value


def _safe_https_locator(value):
    try:
        parsed = urlsplit(value)
    except (TypeError, ValueError):
        return False
    return (
        parsed.scheme == "https" and bool(parsed.hostname)
        and parsed.username is None and parsed.password is None
        and not parsed.query and not parsed.fragment
    )


def _git_read_environment():
    """Bind reads to the explicit repository and original Git objects."""
    environment = {key: value for key, value in os.environ.items()
                   if not key.startswith('GIT_')}
    environment.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull,
                       GIT_CONFIG_SYSTEM=os.devnull, GIT_OPTIONAL_LOCKS='0',
                       GIT_NO_REPLACE_OBJECTS='1', GIT_NO_LAZY_FETCH='1',
                       GIT_CONFIG_COUNT='1', GIT_CONFIG_KEY_0='core.fsmonitor',
                       GIT_CONFIG_VALUE_0='false')
    return environment


def _bounded_git_bytes(root, arguments, limit=_GIT_CAPTURE_LIMIT, input_bytes=None):
    if input_bytes is not None and (
        not isinstance(input_bytes, bytes) or len(input_bytes) > limit
    ):
        raise subprocess.SubprocessError("bounded Git input failed")
    with tempfile.TemporaryFile() as output, tempfile.TemporaryFile() as input_file:
        if input_bytes is not None:
            input_file.write(input_bytes)
            input_file.seek(0)
        process = subprocess.Popen(
            ["git", "-C", str(root), *arguments], stdout=output,
            stderr=subprocess.DEVNULL,
            stdin=input_file if input_bytes is not None else subprocess.DEVNULL,
            env=_git_read_environment(),
        )
        try:
            deadline = time.monotonic() + 10
            while process.poll() is None:
                if (os.fstat(output.fileno()).st_size > limit
                        or time.monotonic() >= deadline):
                    raise subprocess.SubprocessError("bounded Git capture failed")
                time.sleep(.01)
            if process.returncode or os.fstat(output.fileno()).st_size > limit:
                raise subprocess.SubprocessError("bounded Git capture failed")
        except BaseException:
            if process.poll() is None:
                process.kill()
            process.wait()
            raise
        output.seek(0)
        return output.read(limit + 1)


def _ast_name(node):
    return getattr(node, "id", getattr(node, "attr", getattr(node, "name", "")))


def identity_contract_errors(product_id, identity):
    fields = {
        "displayName",
        "repository",
        "pythonModule",
        "pluginIds",
        "compatibilityAliases",
    }
    if not _exact(identity, fields):
        return ["constitution.identity shape is invalid"]

    errors = []
    if not isinstance(product_id, str) or re.fullmatch(
        r"[a-z0-9]+(?:-[a-z0-9]+)*", product_id
    ) is None:
        errors.append("constitution.productId must be a lowercase slug")
    if not _nonempty_string(identity.get("displayName")):
        errors.append("constitution.identity.displayName must be non-empty")

    if not _safe_https_locator(identity.get("repository")):
        errors.append("constitution.identity.repository must be a safe HTTPS URL")

    module = identity.get("pythonModule")
    if not isinstance(module, str) or re.fullmatch(
        r"[a-z][a-z0-9_]*", module
    ) is None:
        errors.append("constitution.identity.pythonModule is invalid")
    plugin_ids = _string_list(identity.get("pluginIds"))
    if (
        not plugin_ids
        or not isinstance(product_id, str)
        or any(not item.startswith(f"{product_id}-") for item in plugin_ids)
    ):
        errors.append("constitution.identity.pluginIds are invalid")
    if identity.get("compatibilityAliases") != []:
        errors.append("constitution.identity.compatibilityAliases must be empty")
    return errors


def domain_model_errors(domain):
    fields = {
        "missionScope",
        "currentProductScope",
        "productCategory",
        "decisionDimensions",
        "crossCuttingObjects",
        "roleDistinctions",
        "responsibilityAllocationModes",
        "stateCoordinationModes",
        "rule",
    }
    if not _exact(domain, fields):
        return ["constitution.domainModel shape is invalid"]
    errors = []
    for field in ("missionScope", "currentProductScope", "productCategory", "rule"):
        if not _nonempty_string(domain.get(field)):
            errors.append(f"constitution.domainModel.{field} must be non-empty")
    for field in (
        "decisionDimensions", "crossCuttingObjects", "roleDistinctions",
    ):
        values = _string_list(domain.get(field))
        if not values:
            errors.append(f"constitution.domainModel.{field} is invalid")
    if domain.get("responsibilityAllocationModes") != [
        "accord-contained", "agent-native", "accord-agent-composed",
    ]:
        errors.append(
            "constitution.domainModel.responsibilityAllocationModes is invalid"
        )
    if domain.get("stateCoordinationModes") != [
        "host-owned-observed", "accord-owned-exposed",
        "field-scoped-interoperable",
    ]:
        errors.append("constitution.domainModel.stateCoordinationModes is invalid")
    return errors


def operating_model_errors(constitution):
    policies = {
        "humanAuthority": (
            ("humanOwns", "agentOwnsWithinBoundedAuthority"),
            ("humanOnlyStepRule",),
        ),
        "productBoundary": (("includes", "excludes"), ("hostRule",)),
        "resourceStewardship": (
            ("resourceKinds", "lifecycle"),
            ("role", "nativeRule", "automaticActionRule", "unknownOwnershipRule", "diagnosticRule"),
        ),
        "evidenceBoundary": (("classes",), ("releaseRule", "claimRule")),
        "evolutionPolicy": (
            ("principles", "mechanismAdmissionRequires"),
            ("repairRule", "nonInterferenceRule", "feedbackRule", "retirementRule"),
        ),
    }
    errors = [] if set(constitution) == CONSTITUTION_FIELDS else [
        "constitution top-level shape is invalid"
    ]
    for label, (list_fields, text_fields) in policies.items():
        value = constitution.get(label)
        if not _exact(value, list_fields + text_fields):
            errors.append(f"constitution.{label} shape is invalid")
            continue
        for field in list_fields:
            items = _string_list(value.get(field))
            if not items:
                errors.append(f"constitution.{label}.{field} is invalid")
        for field in text_fields:
            if not _nonempty_string(value.get(field)):
                errors.append(f"constitution.{label}.{field} must be non-empty")
    boundary = constitution.get("productBoundary")
    if isinstance(boundary, dict) and set(boundary.get("includes", [])) & set(
        boundary.get("excludes", [])
    ):
        errors.append("constitution.productBoundary includes and excludes overlap")
    return errors


_SCAN_LIMIT = 1_000_000
_LITERAL_PART_LIMIT = 4_096
_PYTHON_AST_NODE_LIMIT = 100_000


class _IdentityScanUnknown(ValueError):
    pass


def _folded_visible_text(value):
    return normalize("NFKC", value).casefold()


def _identity_word(value):
    return re.compile(
        rf"(?<!\w){re.escape(normalize('NFKC', value).casefold())}(?!\w)"
    )


def _identity_token(value):
    folded = normalize("NFKC", value).casefold()
    boundary = r"[\w-]" if re.fullmatch(
        r"[a-z0-9]+(?:-[a-z0-9]+)+", folded
    ) else r"\w"
    return re.compile(
        rf"(?<!{boundary}){re.escape(folded)}(?!{boundary})"
    )


# ContentItemProvenance::Harness, serde snake_case, hook: bool.
# https://github.com/openai/codex/blob/360319d8dee62d87e2d59fc0c21805d79519cfed/codex-rs/protocol/src/models/item_metadata.rs
# Source SHA256: 636a1911e21e6fa543133b9ef14094b5b973dfd968ee5afcf20b418a827f4ec3
# Bind the actual official enum, never any caller-selected retired module word.
_CODEX_PROVENANCE_ENUM_SHA256 = '49f756463ad9dcfb9b6ade54d7d6f15476e7214f46a65b4b0c55d46845b12f70'
_CODEX_PROVENANCE_TEST = 'tests/product/test_native_state_mcp.py'


def _codex_provenance_text(source, locator, module):
    if (locator != 'plugins/yiyuan-accord-codex/runtime/codex-context.cjs'
            or sha256(module.encode('utf-8')).hexdigest() != _CODEX_PROVENANCE_ENUM_SHA256):
        return source
    literal = repr(module)
    expression = 'canonical(attribution[0]?.provenance) !== canonical({type: ' + literal + ', hook: '
    comparison = re.escape(expression) + r'(?:true|false)\}\)'
    matches = {match.start() for match in re.finditer(comparison, source)
               if match.start() == 0 or source[match.start() - 1] in ' \t\r\n('}
    # Recognize only normal code, never a quoted/comment/template/regexp copy.
    # Ambiguous slash syntax is conservatively opaque, not a general JS parser.
    admitted, index = [], 0
    while matches and index < len(source):
        if index in matches:
            admitted.append(index)
            matches.remove(index)
        char = source[index]
        if char in '\'"`':
            quote, index = char, index + 1
            while index < len(source):
                char = source[index]
                index += 1
                if char == '\\':
                    index += 1
                elif char == quote:
                    break
        elif source.startswith('//', index):
            end = source.find('\n', index + 2)
            index = len(source) if end < 0 else end + 1
        elif source.startswith('/*', index):
            end = source.find('*/', index + 2)
            index = len(source) if end < 0 else end + 2
        elif char == '/':
            index += 1
            in_class = False
            while index < len(source):
                char = source[index]
                index += 1
                if char == '\\':
                    index += 1
                elif char == '[':
                    in_class = True
                elif char == ']':
                    in_class = False
                elif char == '/' and not in_class:
                    break
        else:
            index += 1
    if not admitted:
        return source
    value_offset = expression.index(literal) + 1
    characters = list(source)
    for start in admitted:
        start += value_offset
        characters[start:start + len(module)] = ' ' * len(module)
    return ''.join(characters)


def _codex_provenance_data_context(metadata, ancestors):
    current, update = metadata, False
    while ancestors:
        parent, ancestors = ancestors
        if isinstance(parent, ast.Dict):
            if not any(key is not None and value is current
                       for key, value in zip(parent.keys, parent.values)):
                return False
        elif isinstance(parent, (ast.List, ast.Tuple)):
            if not any(value is current for value in parent.elts):
                return False
        elif isinstance(parent, (ast.Assign, ast.AnnAssign, ast.Return)):
            return parent.value is current
        elif isinstance(parent, ast.keyword):
            if (parent.arg != 'content_item_metadata' or parent.value is not current
                    or not isinstance(current, ast.List)
                    or not any(value is metadata for value in current.elts) or not ancestors):
                return False
            call, ancestors = ancestors
            if (not isinstance(call, ast.Call) or not isinstance(call.func, ast.Attribute)
                    or call.func.attr != 'update' or call.args or call.keywords != [parent]):
                return False
            current, update = call, True
            continue
        elif isinstance(parent, ast.Lambda) and update and parent.body is current:
            pass
        elif isinstance(parent, ast.Expr) and update and parent.value is current:
            return True
        else:
            # Subscript/BinOp/Call and other computations consume the data;
            # a familiar keyword cannot make the consumed enum a fixture.
            return False
        current = parent
    return False


def _codex_provenance_literal(source, node, ancestors, module, locator):
    parent = ancestors[0] if ancestors else None
    above = ancestors[1] if ancestors else None
    grandparent = above[0] if above else None
    if (locator != _CODEX_PROVENANCE_TEST
            or sha256(module.encode('utf-8')).hexdigest() != _CODEX_PROVENANCE_ENUM_SHA256
            or not isinstance(node, ast.Constant) or node.value != module
            or ast.get_source_segment(source, node) not in (repr(module), '"' + module + '"')
            or not isinstance(parent, ast.Dict) or len(parent.keys) != 2
            or not isinstance(grandparent, ast.Dict) or len(grandparent.keys) != 1):
        return False
    fields = {key.value: value for key, value in zip(parent.keys, parent.values)
              if isinstance(key, ast.Constant) and isinstance(key.value, str)}
    return (set(fields) == {'type', 'hook'} and fields['type'] is node
            and isinstance(fields['hook'], ast.Constant) and type(fields['hook'].value) is bool
            and isinstance(grandparent.keys[0], ast.Constant)
            and grandparent.keys[0].value == 'provenance' and grandparent.values[0] is parent
            and _codex_provenance_data_context(grandparent, above[1]))


def _python_ref(source, module, exact_tokens=(), *, locator=None):
    if len(source) > _SCAN_LIMIT:
        raise _IdentityScanUnknown("Python identity surface exceeds scan budget")
    target = _identity_word(module)
    exact_matchers = tuple(_identity_token(token) for token in exact_tokens)

    def mentions(value):
        folded = normalize("NFKC", value).casefold()
        return bool(
            target.search(folded)
            or any(matcher.search(folded) for matcher in exact_matchers)
        )

    def text_value(value):
        if isinstance(value, str):
            return value
        if isinstance(value, bytes):
            return value.decode("utf-8", errors="ignore")
        return None

    try:
        tree = ast.parse(source, feature_version=(3, 10))
    except (MemoryError, RecursionError, SyntaxError, TypeError, ValueError) as exc:
        raise _IdentityScanUnknown(
            "Python source is outside the shared 3.10 grammar"
        ) from exc

    pending = [(tree, None)]
    visited = 0
    additions = []
    while pending:
        if visited >= _PYTHON_AST_NODE_LIMIT:
            raise _IdentityScanUnknown("Python AST exceeds scan budget")
        visited += 1
        current, ancestors = pending.pop()
        if isinstance(current, ast.BinOp) and isinstance(current.op, ast.Add):
            additions.append(current)
        parent_link = (current, ancestors)
        for _field, value in ast.iter_fields(current):
            candidates = value if isinstance(value, (list, tuple)) else (value,)
            for candidate in candidates:
                if isinstance(candidate, ast.AST):
                    pending.append((candidate, parent_link))
                    continue
                visible = text_value(candidate)
                if visible is not None and mentions(visible):
                    if (_codex_provenance_literal(source, current, ancestors, module, locator)
                            and not any(matcher.search(_folded_visible_text(visible))
                                        for matcher in exact_matchers)):
                        continue
                    return True

    # Parents precede their children in the walk. Fold inner additions first.
    static, nested = {}, set()

    def literal(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, (str, bytes)):
            return type(node.value), 1, len(node.value)
        return static.get(id(node))

    for current in reversed(additions):
        left, right = literal(current.left), literal(current.right)
        if left is None or right is None or left[0] is not right[0]:
            continue
        parts = left[1] + right[1]
        length = left[2] + right[2]
        if parts > _LITERAL_PART_LIMIT or length > _SCAN_LIMIT:
            raise _IdentityScanUnknown(
                "Python literal expression exceeds scan budget"
            )
        static[id(current)] = (left[0], parts, length)
        for child in (current.left, current.right):
            if id(child) in static:
                nested.add(id(child))

    for current in additions:
        if id(current) not in static or id(current) in nested:
            continue
        leaves, pending = [], [current]
        while pending:
            item = pending.pop()
            if isinstance(item, ast.BinOp) and id(item) in static:
                pending.extend((item.right, item.left))
            else:
                leaves.append(item.value)
        value = ("" if static[id(current)][0] is str else b"").join(leaves)
        visible = text_value(value)
        if visible is not None and mentions(visible):
            return True
    return False


def _repository_text(source):
    if source.startswith((b"\xff\xfe\x00\x00", b"\x00\x00\xfe\xff")):
        return source.decode("utf-32")
    if source.startswith((b"\xff\xfe", b"\xfe\xff")):
        return source.decode("utf-16")
    if source.startswith(b"\xef\xbb\xbf"):
        return source.decode("utf-8-sig")
    if b"\0" in source:
        raise UnicodeError("unclassified NUL-bearing content")
    return source.decode("utf-8")


def _python_source_text(source):
    encoding, _ = tokenize.detect_encoding(io.BytesIO(source).readline)
    return source.decode(encoding)


def _bounded_regular_bytes(path, *, limit=_SCAN_LIMIT):
    try:
        before = path.lstat()
    except OSError:
        return None, "unreadable"
    if not stat.S_ISREG(before.st_mode):
        return None, "not-regular"
    if before.st_size > limit:
        return None, "oversized"

    descriptor = None
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0)
    flags |= getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(path, flags)
        opened = os.fstat(descriptor)
        state = lambda value: (value.st_size, value.st_mtime_ns, value.st_ctime_ns)
        if not stat.S_ISREG(opened.st_mode):
            return None, "not-regular"
        if not os.path.samestat(before, opened):
            return None, "unreadable"
        if opened.st_size > limit:
            return None, "oversized"
        chunks, remaining = [], limit + 1
        while remaining:
            chunk = os.read(descriptor, min(65_536, remaining))
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
        source = b"".join(chunks)
        after, current = os.fstat(descriptor), path.lstat()
        if (
            not os.path.samestat(after, current)
            or state(opened) != state(after)
            or state(before) != state(current)
        ):
            return None, "unreadable"
    except (MemoryError, OSError):
        return None, "unreadable"
    finally:
        if descriptor is not None:
            os.close(descriptor)
    if len(source) > limit:
        return None, "oversized"
    return source, None


def _historical_markdown_text(root, text, repository, matches_identity, checked):
    """Discount verified citation spans, never their surrounding prose or code."""
    link = re.compile(r"(?<!!)\[([^\[\]\r\n]{1,256})\]\((https://[^\s()<>]+)\)")
    target = re.compile(
        re.escape(repository.rstrip("/"))
        + r"/(commit|blob|tree)/([0-9a-f]{40})(/[^?#%\\\s]+)?$"
    )

    def replace(match):
        nonlocal citation_end, bracket_depth
        prefix = match.string[citation_end:match.start()]
        bracket_depth += prefix.count("[") - prefix.count("]")
        citation_end = match.end()
        if bracket_depth:
            return match.group(0)
        if not matches_identity(_folded_visible_text(match.group(0))):
            return match.group(0)
        url = match.group(2)
        if url not in checked:
            if len(checked) >= 32:
                raise _IdentityScanUnknown("historical citation budget exceeded")
            checked[url] = False
            parts = target.fullmatch(url)
            if parts:
                kind, revision, suffix = parts.groups()
                path = suffix[1:] if suffix else None
                valid_path = (path is not None and all(
                    part not in {"", ".", ".."} for part in path.split("/")))
                if (kind == "commit" and path is None) or (kind != "commit" and valid_path):
                    try:
                        commit_type = _bounded_git_bytes(root, (
                            "--no-replace-objects", "cat-file", "-t", revision), 128)
                        _bounded_git_bytes(root, (
                            "--no-replace-objects", "merge-base", "--is-ancestor", revision, "HEAD"), 128)
                        object_type = commit_type if path is None else _bounded_git_bytes(root, (
                            "--no-replace-objects", "cat-file", "-t", f"{revision}:{path}"), 128)
                        checked[url] = (commit_type.strip() == b"commit"
                                        and object_type.strip().decode("ascii") == kind)
                    except (OSError, UnicodeError, subprocess.SubprocessError):
                        pass
        return "[verified historical citation]" if checked[url] else match.group(0)

    def replace_line(line):
        nonlocal citation_end, bracket_depth
        citation_end, bracket_depth = 0, 0
        return link.sub(replace, line)

    citation_end, bracket_depth = 0, 0
    return _plain_markdown_text(text, replace_line)


def _plain_markdown_text(text, transform):
    lines, fence, inline_ticks, html_end = [], None, None, None
    for line in text.splitlines(keepends=True):
        marker = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", line.rstrip("\r\n"))
        html_tag = re.match(r"^ {0,3}<([A-Za-z][A-Za-z0-9-]*)\b", line)
        if fence:
            if (marker and marker[1][0] == fence[0] and len(marker[1]) >= len(fence)
                    and not marker[2].strip()):
                fence = None
        elif marker:
            fence = marker[1]
        elif html_end:
            if re.search(html_end, line, re.IGNORECASE):
                html_end = None
            if line.rfind("<!--") > line.rfind("-->"):
                html_end = "-->"
        elif "<!--" in line:
            html_end = "-->" if line.rfind("<!--") > line.rfind("-->") else None
        elif html_tag:
            tag = html_tag[1].casefold()
            end = rf"</{re.escape(tag)}\s*>" if tag in {
                "script", "style", "pre", "textarea", "code",
            } else r"^\s*$"
            html_end = None if re.search(end, line, re.IGNORECASE) else end
        else:
            was_inline = inline_ticks is not None
            for ticks in re.finditer(r"(?<!\\)`+", line):
                if inline_ticks is None:
                    inline_ticks = len(ticks[0])
                elif inline_ticks == len(ticks[0]):
                    inline_ticks = None
            if (not was_inline and inline_ticks is None
                    and not re.match(r"^(?: {4}|\t| {0,3}#)", line)
                    and not any(character in line for character in "`\\<>")):
                line = transform(line)
        lines.append(line)
    return "".join(lines)


def external_product_references_errors(references):
    """Validate bounded citation metadata, never host enablement or source trust."""
    if not isinstance(references, (list, tuple)) or len(references) > 16:
        return ["external product references must be a bounded list"]
    seen = set()
    for row in references:
        if (not isinstance(row, dict) or set(row) != {"id", "name", "sources"}
                or not isinstance(row.get("id"), str)
                or not re.fullmatch(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*", row["id"])
                or len(row["id"]) > 100 or row["id"] in seen
                or not isinstance(row.get("name"), str) or not 1 <= len(row["name"]) <= 256
                or row["name"] != row["name"].strip()
                or not re.fullmatch(r"[A-Z][A-Za-z0-9]*(?:[ ._-][A-Za-z0-9]+)*", row["name"])
                or re.match(r"(?:python[0-9.]*|py|import|from|node|npm|pip[0-9]*|bash|sh|pwsh|powershell|cmd|exec|eval)(?:\s|$)",
                            row["name"], re.IGNORECASE)
                or not isinstance(row.get("sources"), list) or not 1 <= len(row["sources"]) <= 4):
            return ["external product reference identity is invalid"]
        seen.add(row["id"])
        for url in row["sources"]:
            if not isinstance(url, str) or len(url) > 1024:
                return ["external product reference URL is invalid"]
            try:
                parsed = urlsplit(url)
                valid = (parsed.scheme == "https" and parsed.hostname and parsed.port is None
                         and not parsed.username and not parsed.password and not parsed.query
                         and not parsed.fragment and not any(c.isspace() for c in url)
                         and not any(c in url for c in '`<>\\%'))
            except ValueError:
                valid = False
            if not valid:
                return ["external product reference URL is invalid"]
    return []


def _external_module_reference_text(text, locator, references):
    names = {r[key] for r in references for key in ("id", "name")}
    urls = {url for r in references for url in r["sources"]}
    tokens = re.compile("|".join(
        r"(?<![\w/\\.-])" + re.escape(name) + r"(?![\w/\\-]|\.[^\s),;!?])"
        for name in sorted(names, key=len, reverse=True)))
    links = re.compile(r"(?<!!)\[([^\[\]\r\n]{1,256})\]\((https://[^\s()<>]+)\)")
    url_tokens = re.compile(r"(https?://\S+)")

    def prose(value):
        # Whole URL values and complete Markdown destinations only. Never trim
        # legal URI characters to manufacture a match with a declared source.
        if value in urls:
            return "[external reference]"
        value = links.sub(lambda match: '[' + match[1] + ']([external reference])'
                          if match[2] in urls else match[0], value)
        pieces = url_tokens.split(value)
        # Keep unknown URLs intact. Normalize prose boundaries before discounting
        # names, so full-width path separators/extensions retain the old guard.
        return "".join(part if index % 2 else tokens.sub(
            "[external reference]", normalize("NFKC", part)) for index, part in enumerate(pieces))

    if Path(locator).suffix.casefold() == ".md":
        return _plain_markdown_text(text, prose)
    if locator == "product/development.json":
        try:
            document = _strict_json_object(text)
            if document.get("cycle", {}).get("futureAdaptationCandidates") != list(references):
                raise ValueError("reference declaration changed")
            for section, field in (("authority", "basis"), ("cycle", "scopeRule"),
                                   ("changeBoundary", "rule"), ("nextBoundary", "work")):
                value = document.get(section, {}).get(field)
                if isinstance(value, str):
                    document[section][field] = prose(value)
            # Only exact candidate IDs in the two planning lists are references.
            selected = document["cycle"].get("qualificationHosts")
            if isinstance(selected, list):
                ids = {row["id"] for row in references}
                entry = document.get("capabilityMap", {}).get("coordinationEntry", {})
                for section in entry.get("sections", []):
                    hosts = section.get("host")
                    if isinstance(hosts, list):
                        section["host"] = [prose(h) if isinstance(h, str) and h in ids and h in selected
                                           else h for h in hosts]
                document["cycle"]["qualificationHosts"] = [
                    prose(key) if isinstance(key, str) and key in ids else key for key in selected]
            # Only these validated descriptive records, never execution/config fields.
            document["cycle"]["futureAdaptationCandidates"] = [
                {"id": prose(row["id"]), "name": prose(row["name"]),
                 "sources": [prose(url) for url in row["sources"]]} for row in references]
            return json.dumps(document, ensure_ascii=False)
        except (ValueError, TypeError, AttributeError) as error:
            raise _IdentityScanUnknown("external reference context is invalid") from error
    return text


def active_tree_errors(
    root,
    locators,
    historical_revision,
    historical_reference_locators=(),
    digest_bound_binary_assets=None,
    *,
    historical_repository=None,
    external_product_references=(),
):
    locators = list(locators)
    locator_set = set(locators)
    binary_assets = {}
    if digest_bound_binary_assets is None:
        digest_bound_binary_assets = {}
    if not isinstance(digest_bound_binary_assets, dict):
        errors = ["digest-bound binary assets must be an object"]
    else:
        errors = []
        for locator, digest in digest_bound_binary_assets.items():
            relative = Path(locator) if isinstance(locator, str) else None
            if (
                relative is None or "\\" in locator or relative.is_absolute()
                or ".." in relative.parts or relative.suffix.casefold() != ".png"
                or not isinstance(digest, str)
                or re.fullmatch(r"[0-9a-f]{64}", digest) is None
            ):
                errors.append("digest-bound binary asset declaration is invalid")
            elif locator not in locator_set:
                errors.append(f"digest-bound binary asset is not tracked: {locator}")
            else:
                binary_assets[locator] = digest
    references = {
        locator for locator in historical_reference_locators
        if isinstance(locator, str)
        and not Path(locator).is_absolute()
        and Path(locator).parts[:2] == ("research", "reviews")
        and ".." not in Path(locator).parts
        and Path(locator).suffix.casefold() == ".md"
    }
    symlinks = {locator for locator in locators if (root / locator).is_symlink()}
    errors.extend(
        f"symbolic link is not admitted in active tree: {locator}"
        for locator in symlinks
    )
    try:
        if not isinstance(historical_revision, str) or not re.fullmatch(
            r"[0-9a-f]{40}", historical_revision
        ):
            raise ValueError
        history = [
            _bounded_git_bytes(
                root, ("show", f"{historical_revision}:{locator}"), _SCAN_LIMIT
            ).decode("utf-8")
            for locator in ("product/constitution.json", "README.md")
        ]
        old, readme = _strict_json_object(history[0]), history[1]
        command = old.get("authority", {}).get("executableVerifier", "")
        product_id = old.get("productId")
        title = next(
            (line[2:] for line in readme.splitlines() if line.startswith("# ")), None
        )
        module = command.split()[3] if command.startswith("python -B -m ") else None
        if not all(_nonempty_string(value) for value in (product_id, title, module)):
            raise ValueError
    except (OSError, ValueError, json.JSONDecodeError, subprocess.SubprocessError):
        return sorted(errors + ["historical identity boundary is unavailable"])

    if historical_repository is not None and (
        not isinstance(historical_repository, str)
        or re.fullmatch(r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", historical_repository) is None
    ):
        return sorted(errors + ["historical citation repository is invalid"])
    reference_errors = external_product_references_errors(external_product_references)
    if reference_errors:
        return sorted(errors + reference_errors)
    checked_citations = {}
    exact_tokens = tuple(
        normalize("NFKC", value).casefold() for value in (product_id, title)
    )
    exact_matchers = tuple(_identity_token(token) for token in exact_tokens)
    module_token = _identity_word(module)

    def matches_identity(text):
        return (any(matcher.search(text) for matcher in exact_matchers)
                or bool(module_token.search(text)))

    for row in external_product_references:
        if (any(matcher.search(_folded_visible_text(value))
                for matcher in exact_matchers for value in (row["id"], row["name"], *row["sources"]))
                or any(_folded_visible_text(row[key]) == _folded_visible_text(module)
                       for key in ("id", "name"))
                or historical_repository and any(url.startswith(historical_repository)
                                                  for url in row["sources"])):
            return sorted(errors + ["external reference cannot exempt the retired product"])

    for locator in locators:
        if locator in symlinks:
            continue
        locator_text = _folded_visible_text(locator)
        locator_has_identity = (
            any(matcher.search(locator_text) for matcher in exact_matchers)
            or module_token.search(locator_text)
        )
        source, read_state = _bounded_regular_bytes(root / locator)
        if read_state == "unreadable":
            errors.append(f"active tree file is unreadable: {locator}")
            continue
        if read_state == "not-regular":
            errors.append(f"active tree path is not a regular file: {locator}")
            continue
        if read_state == "oversized":
            errors.append(f"active tree identity scan is indeterminate: {locator}")
            continue

        if locator_has_identity:
            errors.append(f"superseded identity remains in active tree: {locator}")
            continue
        if locator in binary_assets:
            if (
                not source.startswith(b"\x89PNG\r\n\x1a\n")
                or sha256(source).hexdigest() != binary_assets[locator]
            ):
                errors.append(f"digest-bound binary asset does not match: {locator}")
            continue

        suffix = Path(locator).suffix.casefold()
        is_python = suffix in {".py", ".pyi", ".pyw"}
        try:
            text = (
                _python_source_text(source)
                if is_python
                else _repository_text(source)
            )
        except (LookupError, SyntaxError, UnicodeError):
            errors.append(f"active tree file is undecodable: {locator}")
            continue

        if locator in references:
            continue

        try:
            if historical_repository is not None and suffix == ".md":
                text = _historical_markdown_text(
                    root, text, historical_repository, matches_identity, checked_citations,
                )
            folded_text = _folded_visible_text(text)
            if is_python:
                identity_present = _python_ref(
                    text, module, exact_tokens, locator=locator
                )
            else:
                module_text = (_external_module_reference_text(text, locator, external_product_references)
                               if external_product_references else text)
                module_text = _codex_provenance_text(module_text, locator, module)
                module_folded = _folded_visible_text(module_text)
                identity_present = (
                    any(matcher.search(folded_text) or matcher.search(module_folded)
                        for matcher in exact_matchers)
                    or bool(module_token.search(module_folded))
                )
        except _IdentityScanUnknown:
            errors.append(f"active tree identity scan is indeterminate: {locator}")
            continue
        if identity_present:
            errors.append(f"superseded identity remains in active tree: {locator}")
    return sorted(errors)


def module_layout_errors(root, module, executing, test_markers, minimum_test_count):
    errors = [] if module == executing else ["pythonModule does not match executing verifier"]
    base = root / module
    errors.extend(
        f"executing verifier module is incomplete: {module}/{name}"
        for name in ("__init__.py", "__main__.py", "control.py")
        if not (base / name).is_file()
    )
    test_file = root / "tests/product/test_product_control.py"
    if not test_file.is_file():
        return errors + ["product control tests are missing"]
    try:
        source, read_state = _bounded_regular_bytes(test_file)
        if read_state is not None:
            raise OSError(read_state)
        tree = ast.parse(source.decode("utf-8"))
    except (OSError, UnicodeError, SyntaxError):
        tree = ast.Module(body=[], type_ignores=[])
    markers = test_markers or []
    classes = [item[6:] for item in markers if item.startswith("class ")]
    methods = [item[4:] for item in markers if item.startswith("def ")]
    matches = [node for node in tree.body if isinstance(node, ast.ClassDef)
               and node.name in classes]
    test_class = matches[0] if len(classes) == len(matches) == 1 else None
    functions = ({node.name: node for node in test_class.body
                  if isinstance(node, ast.FunctionDef)} if test_class else {})
    assigned = {
        target.id for node in tree.body if isinstance(node, (ast.Assign, ast.AnnAssign))
        for target in getattr(node, "targets", (getattr(node, "target", None),))
        if isinstance(target, ast.Name)
    }
    invalid = (
        not methods or len(markers) != len(methods) + 1 or test_class is None
        or "TestCase" not in {_ast_name(node) for node in test_class.bases}
        or set(methods) - set(functions)
        or not isinstance(minimum_test_count, int) or isinstance(minimum_test_count, bool)
        or minimum_test_count <= 0
        or minimum_test_count != len(methods)
        or sum(name.startswith("test_") for name in functions) < minimum_test_count
        or test_class.decorator_list
        or any(functions[name].decorator_list for name in methods if name in functions)
        or assigned & (set(classes) | {"load_tests"})
        or any(isinstance(node, ast.FunctionDef) and node.name == "load_tests"
               for node in tree.body)
        or any(
            _ast_name(node) in {"_exit", "exit", "quit"}
            or isinstance(node, ast.Raise) and _ast_name(node.exc) == "SystemExit"
            for node in ast.walk(tree)
        )
    )
    if invalid:
        errors.append("product control test markers are not executable unittest methods")
    return errors


def authority_contract_errors(
    root, authority, python_module, semantic_files, required_surfaces,
    surface_exists=None,
):
    fields = {
        "semantic",
        "executableVerifier",
        "derivedSurfaces",
        "historicalAndResearchRole",
        "conflictRule",
    }
    if not _exact(authority, fields):
        return ["constitution.authority shape is invalid"]
    errors = []
    if authority.get("semantic") != list(semantic_files):
        errors.append("constitution.authority.semantic must name the authority files")
    if authority.get("executableVerifier") != f"python -B -m {python_module} verify":
        errors.append("constitution.authority.executableVerifier is invalid")
    surfaces = _string_list(authority.get("derivedSurfaces"))
    if not surfaces:
        errors.append("constitution.authority.derivedSurfaces is invalid")
        surfaces = []
    required = {item for item in required_surfaces if _nonempty_string(item)}
    if not required.issubset(set(surfaces)):
        errors.append("constitution.authority omits a required derived surface")
    if surface_exists is None:
        try:
            resolved_root = root.resolve(strict=True)
        except OSError:
            return errors + ["constitution.authority repository root is unavailable"]
    for locator in surfaces:
        relative = Path(locator)
        if "\\" in locator or relative.is_absolute() or ".." in relative.parts:
            errors.append(f"constitution.authority derived surface is invalid: {locator}")
            continue
        if surface_exists is not None:
            try:
                exists = surface_exists(locator)
            except (OSError, subprocess.SubprocessError, UnicodeError, ValueError):
                exists = False
            if not exists:
                errors.append(f"constitution.authority derived surface is missing: {locator}")
            continue
        candidate = resolved_root / relative
        try:
            resolved = candidate.resolve(strict=True)
        except OSError:
            errors.append(f"constitution.authority derived surface is missing: {locator}")
            continue
        if not resolved.is_relative_to(resolved_root) or candidate.is_symlink():
            errors.append(f"constitution.authority derived surface is unsafe: {locator}")
    for field in ("historicalAndResearchRole", "conflictRule"):
        if not _nonempty_string(authority.get(field)):
            errors.append(f"constitution.authority.{field} must be non-empty")
    return errors


def release_identity_errors(
    identity, program, acceptance, history_text,
):
    errors = []
    if set(program) not in (_LEGACY_PROGRAM_FIELDS, PROGRAM_FIELDS):
        errors.append("program top-level shape is invalid")
    if set(acceptance) != ACCEPTANCE_FIELDS:
        errors.append("acceptance top-level shape is invalid")
    historical = program.get("historicalRelease")
    historical_fields = {
        "schema", "legacyCheckpointLine", "publicReleases",
        "recommendedPublicRelease", "unreleasedCheckpoint",
        "supersededDevelopmentDistributions", "provenanceProjection",
        "externalFactSource", "rule",
    }
    public_releases = (
        historical.get("publicReleases") if isinstance(historical, dict) else None
    )
    public_valid = isinstance(public_releases, list) and all(
        _public_release_record_valid(
            item, isinstance(item, dict) and item.get("tag") in {"v1.2", "v2.0"},
        ) for item in public_releases
    )
    public_tags = (
        [item.get("tag") for item in public_releases]
        if public_valid else None
    )
    public_revisions = (
        [item.get("revision") for item in public_releases]
        if public_tags is not None else None
    )
    published_times = (
        [item.get("publishedAt") for item in public_releases]
        if public_tags is not None else None
    )
    full_release_tags = (
        [item.get("tag") for item in public_releases if not item.get("prerelease")]
        if public_tags is not None else None
    )
    superseded_development = (
        historical.get("supersededDevelopmentDistributions")
        if isinstance(historical, dict) else None
    )
    historical_valid = (
        isinstance(historical, dict)
        and set(historical) == historical_fields
        and acceptance.get("historicalRelease") == historical
        and historical.get("schema") == 3
        and sha256(json.dumps(public_releases, sort_keys=True,
                              separators=(",", ":")).encode()).hexdigest()
        == _EXPECTED_PUBLIC_RELEASE_HISTORY_SHA256
        and isinstance(public_tags, list)
        and len(public_tags) == len(set(public_tags))
        and len(public_revisions) == len(set(public_revisions))
        and published_times == sorted(set(published_times))
        and bool(full_release_tags)
        and historical.get("recommendedPublicRelease") == full_release_tags[-1]
        and all(_nonempty_string(historical.get(field)) for field in (
            "legacyCheckpointLine", "recommendedPublicRelease",
            "unreleasedCheckpoint", "provenanceProjection",
            "externalFactSource", "rule",
        ))
        and bool(_string_list(superseded_development))
        and historical.get("provenanceProjection") == "docs/operations/HISTORY.md"
        and historical.get("externalFactSource")
        == "task-time-live-github-observation"
        and _public_release_projection_valid(
            history_text,
            public_releases,
            historical.get("recommendedPublicRelease"),
        )
    )
    historical_release = (
        historical.get("legacyCheckpointLine") if historical_valid else None
    )
    historical_match = (
        CONTRACT_RELEASE_RE.fullmatch(historical_release)
        if isinstance(historical_release, str) else None
    )
    checkpoint = historical.get("unreleasedCheckpoint") if historical_valid else None
    checkpoint_match = RELEASE_RE.fullmatch(checkpoint) if isinstance(checkpoint, str) else None
    if (
        not historical_valid or historical_match is None or checkpoint_match is None
        or historical_release != "v2.0"
        or any(RELEASE_RE.fullmatch(item) is None for item in superseded_development)
        or len(set(superseded_development)) != len(superseded_development)
        or not set(superseded_development).isdisjoint(
            {*public_tags, checkpoint}
        )
        or checkpoint_match.groups()[:2] != historical_match.groups()
    ):
        errors.append("program and acceptance historicalRelease provenance is invalid")

    contract_release = program.get("release")
    distribution = program.get("distributionVersion")
    selected_current_release = any(
        value is not None for value in (
            contract_release,
            distribution,
            acceptance.get("release"),
            acceptance.get("distributionVersion"),
        )
    )
    if program.get("status") != "ready" and not selected_current_release:
        contract_release = historical_release
        distribution = checkpoint
    else:
        if acceptance.get("release") != contract_release:
            errors.append("program and acceptance release must match")
        if acceptance.get("distributionVersion") != distribution:
            errors.append("acceptance.distributionVersion does not match program")
    contract_match = (
        CONTRACT_RELEASE_RE.fullmatch(contract_release)
        if isinstance(contract_release, str) else None
    )
    if contract_match is None:
        errors.append("program and acceptance release must name one v-prefixed contract line")
    match = RELEASE_RE.fullmatch(distribution) if isinstance(distribution, str) else None
    if match is None:
        return errors + ["program.distributionVersion must be a v-prefixed semantic version"]
    if isinstance(superseded_development, list) and distribution in superseded_development:
        errors.append(
            "program.distributionVersion reuses a superseded development distribution"
        )
    major, minor, _patch, prerelease, _build = match.groups()
    if contract_match is not None and (major, minor) != contract_match.groups():
        errors.append("program.distributionVersion must belong to the contract release line")
    package_version = distribution[1:]
    for index, projection in enumerate(program.get("hostProjections", [])):
        if isinstance(projection, dict) and projection.get("packageVersion") != package_version:
            errors.append(
                f"hostProjections[{index}].packageVersion does not match program.distributionVersion"
            )

    repository = identity.get("repository")
    parsed = urlsplit(repository) if isinstance(repository, str) else None
    parts = parsed.path.strip("/").split("/") if parsed is not None else []
    public = acceptance.get("publicRelease")
    if parsed is None or parsed.hostname != "github.com" or len(parts) != 2:
        return errors + ["release identity requires a canonical GitHub repository"]
    owner, repo = parts
    expected = {
        "tag": distribution,
        "releaseLocator": f"{repository.rstrip('/')}/releases/tag/{distribution}",
        "releaseApi": f"https://api.github.com/repos/{owner}/{repo}/releases/tags/{distribution}",
        "tagApi": f"https://api.github.com/repos/{owner}/{repo}/git/ref/tags/{distribution}",
        "releaseNotes": f"docs/releases/{distribution}.md",
    }
    if not isinstance(public, dict) or any(public.get(k) != v for k, v in expected.items()):
        errors.append("acceptance.publicRelease does not match release and repository identity")
    candidate = acceptance.get("candidateVerification", {})
    systems = candidate.get("systems")
    procedure = program.get("releaseProcedure", {})
    planned_systems = procedure.get("candidateVerificationSystems")
    required_system_ids = procedure.get("requiredCandidateVerificationSystemIds")
    expected_systems = (
        {system: planned_systems.get(system) for system in required_system_ids}
        if isinstance(planned_systems, dict)
        and _string_list(required_system_ids) is not None else None
    )
    if systems != expected_systems:
        errors.append("candidateVerification systems do not match release procedure")
    github_runs = f"{repository.rstrip('/')}/actions/runs/"
    if not isinstance(planned_systems, dict) or any(
        locator != github_runs
        for system, locator in planned_systems.items()
        if isinstance(system, str) and system.startswith("github-actions-")
    ):
        errors.append("candidate GitHub systems do not match repository identity")
    if isinstance(public, dict) and public.get("assetPolicy") != procedure.get(
        "assetPolicy"
    ):
        errors.append("public release asset policy does not match release procedure")
    if candidate.get("requiredSystemIds") != required_system_ids:
        errors.append("candidate required systems do not match release procedure")
    expected_prerelease = prerelease is not None
    expected_channel = "public-preview" if expected_prerelease else "full-release"
    if (
        not isinstance(public, dict)
        or public.get("prerelease") is not expected_prerelease
        or public.get("maturity") != expected_channel
        or procedure.get("releaseChannel") != expected_channel
    ):
        errors.append("publicRelease maturity does not match semantic version")
    return errors
