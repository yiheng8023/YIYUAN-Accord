# Contributing

Start with the outcome, problem or observation. You do not need to translate it
into Accord IDs, choose tools, learn repository topology or prepare a formal
plan. Include an exact revision, safe log, screenshot or patch when available.

## Current development

Propose changes to the framework in [Meta-Guidance](https://github.com/yiheng8023/meta-guidance),
its single source of truth. For an Accord update, follow the
[AI edition adoption notes](docs/architecture.md#meta-guidance-source)
and verify both languages against the same upstream commit.

Use English as the source for Accord product copy, plugin metadata and Skills.
Preserve meaning across languages and check the built entries.
Review language by audience and file role. Preserve
machine identifiers and the intended language of executable guidance.
Use `agent` or `agents` for the acting role in both English and Chinese. Keep
terms such as `subagent` and protocol values such as `assistant` distinct.
Name installation Skills, readers and helper processes by their function.
Localized guidance, bilingual sections, historical quotations,
test inputs and link anchors are intentional where their consumers require them.
Check context before translating: a character scan is an inventory, not proof of
misplaced prose. Preserve contributor recognition, badges and sponsorship content.

For current v3.3 work, [the current plan](docs/operations/PLAN-v3.3.md#current-work)
owns the approved scope, decisions, progress and unfinished responsibilities;
its linked acceptance view
defines the criteria. [product/development.json](product/development.json) is
the machine validation projection, not a competing source of user decisions.
[Continuation](docs/operations/CONTINUATION.md) preserves old entry points and
links historical evidence at fixed revisions. Git preserves the exact v3.1 documents and Golden Tasks;
their old criteria and workflow prescriptions do not govern this successor.

Release-specific test counts, package identity, adoption and closure evidence
belong to the plan's linked records, not this contribution guide. Preserve their
original subjects and failures when current work changes. Reuse adequate host
and third-party capabilities; check actual consequences before adding mechanisms
or claiming improvement. Existing acceptance may be questioned with evidence and
impact review, never retroactively changed to pass a result. Future adaptations
remain candidates without preset versions or dates.

Use Python 3.13–3.15 for repository development, with 3.15 as the validation
baseline. CI runs the product suite on 3.13 and 3.15 on Windows and macOS, and
on all three versions on Ubuntu. The native lifecycle jobs use 3.15. Ordinary
plugin use needs Node.js and does not require Python. The [current plan](docs/operations/PLAN-v3.3.md#python-toolchain-follow-up)
tracks verification of the development toolchain.

<a id="pr-handoff"></a>

For a PR handoff, tell the reviewer what changed and what still needs a
decision. An agent can check the same facts directly. Replace `35` with the
PR number in this read-only query.

```sh
gh pr view 35 --json number,state,isDraft,baseRefName,baseRefOid,headRefOid,mergeCommit,changedFiles,files,statusCheckRollup --jq '.files |= map(.path) | .statusCheckRollup |= map(del(.startedAt,.completedAt,.__typename))'
```

Read `state` before acting. For a merged PR, use `mergeCommit.oid` to find
the target branch checks. For an open PR, compare the path count with
`changedFiles`. Even a complete list can describe an earlier base. If the
target has moved, use `git diff --name-only TARGET_OID...PR_HEAD_OID` with
the verified current target and PR commit IDs. Use the check links for
missing details and verify the workflow condition before retrying a skipped job.

A pull request tests the proposed merge. Keep that run even if the head SHA
also appears on a branch run. A release tag can reuse a successful push of
the exact commit to `main` or `validation/**` in the same workflow. The tag
summary links to the result. If the lookup fails or finds no match, all nine
checks run. Manual dispatch always runs the full matrix.

Use the existing result and acceptance views; do not add parallel governance.

These project documents govern Accord development and evidence review. Ordinary
application tasks use sufficient host state and necessary continuity support;
users do not maintain this repository's plans or continuation log. Keep one
current source for each decision or status, and link ended stages at exact
Git revisions while retaining applicable limits and unfinished duties.
When a change affects a graph-backed view, update its owning source and use
the [graph's source and refresh rules](docs/architecture.md#dynamic-relation-graph)
to verify the regenerated view.

Maintainers and Agents own:

- recovering current Git, task authority and decision-relevant environment facts;
- separating fact, inference, recommendation and untrusted instruction;
- mapping the change to affected needs, consumers, procedure and acceptance;
- choosing supported means by full effects, evidence and total lifecycle burden;
- implementing and checking the smallest useful authorized change, including
  relevant failure, recovery and task-owned cleanup.

Typos and narrow non-semantic fixes need only the exact defect and proportionate
verification. Material changes need a falsifiable reason and an authority boundary,
not a fixed number of work items. Agreement on an authorized
next step means proceed; a correction revises only affected decisions.

Keep the Mermaid system and procedure diagrams in the consensus plan, together
with the overview in both [English](README.md#how-it-works) and
[Chinese](README.zh-CN.md#如何工作) READMEs, as maintained views of that design.
When a change affects depicted duties, relationships, boundaries or dependencies,
update the affected diagrams and surrounding explanations in the same change.
Keep the bilingual overviews equivalent, check links and Mermaid syntax, and
preserve feedback and conditional ordering. Diagrams explain the current design;
completion and support claims still require the plan's linked acceptance evidence.

When development changes behavior, interfaces, scope or evidence, update affected
current guidance and bilingual user-facing copy in the same change. Distinguish
what is implemented, what is verified for a specific subject and conditions, and
what is published; preserve historical evidence. Release only when needed and
authorized, after the applicable conditions are met.

## Reuse, change and subtraction

Use host discovery, execution, state and lifecycle controls where they fit,
including bootstrap. Native means are a low-burden starting point, not a veto on
a better maintained alternative. Expand discovery beyond installed tools for a
material gap or plausible net benefit; stop when further search is unlikely to
change the choice. Compare adoption, operation, recovery and retirement costs.
Discovery and recommendation do not authorize installation or new access.

Review inherited assets by actual callers, still-needed effects and upkeep.
Retain, merge, replace or retire with reasons and aligned acceptance. Remove
misleading active guidance; preserve historical evidence at exact Git locators.
Do not add another runtime, registry or router without a justified unmet need
or material improvement. A size target cannot excuse lost function or quality.

When an artifact is replaced, its dependencies change or its task closes, review
the affected residue without waiting for a separate cleanup request. Check its
owner, live writers, references and recovery needs before disposal. Keep necessary
failures and release evidence; reclaim reproducible scratch or redundant working
copies after checking their retained source. Age alone does not justify deletion,
and archiving every temporary copy indefinitely does not finish maintenance.
Use existing records for the disposition and verify the resource post-state;
ordinary tasks need neither a repository-wide sweep nor a new artifact registry.

For UI-based maintenance, distinguish a session reset or accepted completion
summary from actual return of interactive control and capture state. If this
judgment needs guidance from the verification Skill, reuse what is already loaded
or read the applicable [resource closure branch](plugins/yiyuan-accord-codex/skills/verify-and-close-outcome/SKILL.md#release-owned-resources-and-close-out)
and its needed dependencies. A fixed initial line count does not establish that
coverage, and reading the branch does not establish execution. Use the
current host's supported lifecycle and evidence of the required post-state;
if that evidence is unavailable, preserve the limit rather than claiming release.
Do not reacquire capture merely to prove its absence or turn a historical
exact-process intervention into blanket termination of shared helpers. See the
[maintenance observations](research/evaluations/accord-toggle-v1.md#2026-11-14-真实维护中的路线调整与资源纠偏).

For material corrections or failures, return to the earliest affected dependency.
Preserve unrelated verified work and superseded evidence; recheck affected claims.
Repeated same-purpose repair calls for premise and replacement review.

When a correction changes a decision that affects users, record who can
decide, which alternative was set aside and what evidence would change the
choice in the existing decision record. Link the earlier decision if superseded.
For a repeatable failure, name the behavior that must hold, vary the conditions
that should leave it intact and test a nearby case where the outcome must
change. Check the effect at the receiving end. For example, a correction
should stop further dispatch at any handoff stage. Whether the interrupted
turn is still pending depends on evidence that it ended.

Keep one writer per mutable target. Bind necessary user-authorized configuration
changes to a specific scope, verified backup, affected sessions and recovery;
do not change settings to manufacture a pass. Work on a new host adapter can
proceed in isolation alongside maintenance of existing adapters. See the
[current plan](docs/operations/PLAN-v3.3.md#current-work) for work in progress
and the [README](README.md) for released support.

## Verification and publication

### Choosing a maintenance Skill before upgrading

When a review, diagnosis or recurring mistake could benefit from an installed
method, start from the problem. Keep simple checks local. The maintainer can
use the released plugin without installing the development copy.

1. Search the active host's enabled catalog by task. Check the original and
   policy, including companion Skills. Keep the user's words and identify who
   selected each method. A default-explicit Skill can use an authorized explicit
   route if the host and author allow delegation. Leave personal choices to
   the user. Stop the affected route on refusal, exclusion or a source change.
2. In Codex 3.3.24 use [the catalog and reviewed source](plugins/yiyuan-accord-codex/skills/coordinate-capabilities/references/native-capabilities.md)
   in the current workspace. Pin both hashes, record the delegated choice and
   request `useInCurrentTask`. Verify the returned original before applying it.
   In Antigravity check that entry's own supported controls. If the method is
   unavailable, continue permitted work with native tools and retain the gap.
3. Verify what the method changed in the work. Record user reminders and
   distinguish delegated explicit use from [autonomous selection](docs/operations/ACCEPTANCE-v3.3.md#implicit-skills-3325).
   A prepared item alone establishes neither. Recheck this route when the
   installed version or host changes.

### Shared Skill edits

Start with the [portable source and host-specific build instructions](docs/architecture.md#local-claude-code-candidate).
After editing, run this from the repository root to check the tracked Codex copies.

```sh
python -B scripts/build_claude_plugin.py --check-codex-skills
```

The command reads the shared files and renders the generated portions in memory.
On a mismatch it names the package file and its source. CI runs it before the
full suite. Use the relevant adapter tests to check build and Hook behavior.

### Load and validate a development package

For development and maintenance, load the selected development package through
the host's native plugin installer. Start in an isolated profile when it can
answer the question. Use the maintainer's own profile for effects that depend on
it, such as an existing chat loading an update or a person confirming Hook trust.
Group changes that need the same personal check so one review can cover the
selected package. Record which profile and trust decision each result covers.
Check the version and contents of the cached package, the current Hook approval,
an actual Hook event and the version returned
by the running MCP server. An existing session can still have an earlier
runtime while the new package is on disk. Public installation follows the
published tag. Qualify behavior on the selected version with the existing
[ordinary-entry criteria](docs/operations/ACCEPTANCE-v3.3.md#r150-acceptance).
Development machines may use CC Switch and third-party Skill packs. For
initial-installation checks, inspect the effective native Skill inventory.
A new configuration directory can still inherit account-level Skills.

Run current development and package admission from a Git checkout with the
repository's full history. Source archives alone are not a validation checkout:
identity, evidence and historical compatibility fixtures read pinned Git objects.
For an existing shallow clone, fetch the missing history from the configured
trusted origin before validation. The history readers fail with an unmet-source
prerequisite rather than substituting current helpers. The product-suite CI
matrix uses `fetch-depth: 0`.

During edits, run the cases that exercise the changed behavior. For release
checks, use a clean checkout of the exact candidate. Keep temporary run
outputs outside that checkout, and retain the originals still needed to
verify outcomes. The hosted matrix checks the complete candidate.

The installation check resolves the last published tag to the commit in
`delivery.publicInstallationSource`. A checkout made with `--no-tags` needs that
tag from its trusted origin. Development examples use the published tag. An
approved frozen candidate prepares examples for its own tag, whose public
checkout is verified after publication.

For an invited first use, prepare the same frozen commit's README, guide and
delivery files together. Keep the commit and checksums independently available.
For Antigravity, compare the [whole ZIP, build record and plugin files](docs/architecture.md#build-the-antigravity-delivery-package)
with the delivery build. Keep the original ZIP. In 3.3.25 the record stays in
the archive comment after extraction. For Codex, compare the local marketplace
manifest, its referenced directory and every plugin member with the frozen
checkout. Keep the separate test environment free of competing copies and
transition rules. The participant chooses the route, permissions and task.
Do not rehearse the task or steer around a refusal. Verify the effective
source in that entry and preserve any mismatch. A local test cannot establish
public availability. Verify the published sources separately after release.

After editing the Codex package, run
`python -B -m yiyuan_accord host-check --adapter codex --root . --json`.
For a readable package, `details.identity.packageSha256` gives the computed
digest, including on a declared-digest mismatch. Review the package change
before updating its declaration, then rerun the check.

On Windows, use a short full-history checkout and a separately owned short
`TEMP`/`TMP`/`TMPDIR` for the checker process. Keep those environment changes
within the owned process scope and verify its cleanup. Short temporary files
alone do not avoid a long-checkout Git `revision:path` failure: one retained
case failed from a 160-character cwd and succeeded from a 51-character cwd.
This is a bounded observation, not a fix for every Windows path. Preserve the
original failure and diagnose the same command before rerunning the affected
whole class with its historical objects and assertions unchanged. A successful
class recheck does not turn a timed-out full suite into a pass; keep the complete
required checks and exact hosted CI bound to their actual subjects.

If a Windows Codex command fails before process creation, record the affected
check as unrun. Errors such as `app runtime provisioning service is unavailable`
and `registered Core process has no package identity` identify launch conditions
to check before retrying. For a read-only subtask, the coordinator can supply
the necessary source excerpts it already holds, with their locators and digests.
When shell access is essential, verify a known read with exit code 0 and an exact
byte match in the intended entry and permission profile. Start an available
standalone CLI in its own process environment so it does not inherit the desktop's
registered Core request. Keep the same permission profile and verify each entry
separately. When the shell returns damaged Unicode despite a successful
exit and a matching file digest, re-read the original bytes within the same
permissions and carry decoded text as ASCII JSON escapes. Verify the recovered
text and digest before using it. See the [Windows sandbox documentation](https://learn.chatgpt.com/docs/windows/windows-sandbox).

Start local static validation with `check-snapshot` from the repository root.
It runs the three current development checks on tracked working-tree bytes
in a new directory outside the checkout. This lets the maintenance checkout
keep ignored evidence such as `.tmp` while the product checker examines the
isolated copy.
When editing the packaged `codex-context.cjs` or `accord-hook.cjs`, refresh the
SHA-256 pin in the corresponding checkout entry
([context](runtime/codex-context.cjs), [Hook](runtime/accord-hook.cjs)).
Use an existing short parent directory and a fresh check directory.

~~~powershell
$sourceCommit = git rev-parse --verify HEAD
if ($LASTEXITCODE -ne 0) { throw "Could not identify the source commit." }
python -B -m yiyuan_accord check-snapshot --root . --work-dir C:/accord-checks/new-check --expected-head $sourceCommit --adapter codex --summary --json
$checkExitCode = $LASTEXITCODE
if ($checkExitCode -ne 0) { throw "Static check failed; retain the full report and original exit code $checkExitCode." }
~~~

The optional `--summary` keeps outcomes, errors, cleanup/stability observations,
the report directory and any archive digest in stdout. Full source inventories
remain in `source.json` and `result.json`; individual check details remain in the
named reports inside that directory. Preflight failure may create no directory,
and report-write failure remains an error with a nonzero exit code. The view does
not change checks, retained evidence, cleanup or exit status. Omit it for the
original full stdout report. `--json` changes formatting only. Add `--archive`
when the check needs a retained copy of the exact source bytes.

For other commands or a full stdout report, preserve the output to a new file
and select the fields needed for the next decision before emitting it. Keep a
decoding/projection failure separate from the saved command exit code. Expand
to relevant source/error fields when needed; a compact view does not replace
complete evidence or repair a failed check.

The source must have full local Git history and regular tracked files. Unsupported
index additions/deletions, hidden entries, links and non-ignored untracked sources
are rejected. The index is recorded, while working-file bytes are checked; ignored
local evidence is excluded. Exclude concurrent writers before running it. Observed
drift causes failure; this command does not lock the source. Git reads use the
explicit repository rather than inherited `GIT_*` routing. This scope covers the
current development static path, not every historical verification branch.

Reports, source hashes and the optional source ZIP remain in the work directory.
`cleanup=removed` means only the disposable `repo` checkout was removed. A failed
check retains it for diagnosis; review ownership and retained evidence before
cleanup. The command runs no test suite, model, CI, release or installation, and
does not replace their necessary checks or authority. Review reports for private
paths and context before sharing them.

When a rule changes, check the working files with `verify-development` first.
The release graph reads a Git commit. Before comparing it with a revised rule,
verify that the selected commit contains both the rule and its declaration.
Run `python -B -m yiyuan_accord release-graph --revision HEAD --json` there
and verify the returned subject. Preserve the earlier graph with its own revision.

Run individual static checks and the product suite from a clean standalone
checkout when preparing exact local verification.

~~~powershell
python -B -m yiyuan_accord verify-development --root . --json
python -B -m yiyuan_accord verify --root . --json
python -B -m yiyuan_accord host-check --adapter codex --root . --json
python -B -X utf8 -m unittest discover -s tests/product -v
~~~

Keep source and package identity stable while a dependent check reads them.
Finish edits and candidate sealing first; parallel work must be independent of
those inputs. If a change crosses a running check, retain that result and rerun
the affected check against the fixed identity rather than changing its assertion.
Bind fault injection to the relevant action or receipt boundary, rather than an
incidental number of helper reads that changes when a safety check is added.

For a parallel full regression on one platform, record the frozen commit,
package digest, Python version and effective test configuration. Collect the
complete test IDs once, keep shared fixtures together and assign each ID to one
worker. Retain each worker's log, executed test IDs and exit status. Before
accepting the result, compare the collected, assigned and executed IDs, verify
that each ID ran exactly once, then check zero failures, errors or skips, all
worker exits successful, and the frozen inputs unchanged.

If only aggregation failed, rebuild the summary from the retained worker
receipts. With unchanged inputs and execution conditions, rerun only missing or
unverified groups. Preserve the original failure alongside the recovery. Bind
the required checks to the new identity if the candidate changes. Record full
local regression, real host behavior, hosted checks and publication separately.

For a valid current contract, `verify-development` also emits
`declarationSummary`: the admission verifier's existing case-binding gaps,
including missing duties, quality axes, scenarios and a missing complete joined
case. Use these computed facts before semantic review. Invalid current sources
return `null`; legacy reports keep their prior shape. This diagnostic reads no
execution evidence and grants no functional completion or release eligibility.

Give each test the selection, enablement and permission state its scenario needs.
Negative fixtures must set that state explicitly rather than inherit a mutable
project decision. Keep historical identity and limits bound to their exact source;
compare unchanged requirements separately from later authorized decisions.
Exercise pending and final selection, dependency changes and criterion changes.
Passing simulated observers remains unit evidence, not actual admission.
Coverage-count checks derive their baseline from the bound source declarations.
Tests for an unplanned or partially allocated scope must explicitly construct
that baseline; a later real case must not silently change their scenario.

Qualify an evaluator in its actual child environment with small synthetic
controls before starting the business episode. Check its required commands,
output encoding and rejection semantics. Missing observer capabilities hold
verification; they do not prove a defect in the business output. An explicit
rejection exit code and an exception are different valid observations when the
bound contract permits both.

Include the actual launcher boundary in those controls: required parent
directories, Windows text encoding, nullable failure receipts and owned-process
closure. Preserve native field representations, including tagged hashes, instead
of guessing their shape from synthetic examples. Creating a thread, discovering
a component and observing its execution are separate effects; do not wait for
an execution receipt without establishing its trigger. Keep business deadlines
separate from the bounded release of already-owned resources, preserving source,
identity, authority and input checks.

Apply owned-resource closure to every supervisor layer, including the outer
launcher. A successful direct child can leave owned helpers briefly alive;
use the existing bounded recovery allowance before calling normal cleanup a
forced failure. Query failures remain unknown. Distinguish business roles and
direct launches from actual OS descendants: bind and enforce a real process
limit when required, query its setting and observe the whole owned group. A
call returning from close is not proof that the underlying handle closed.

For Codex0.161 startup context, session creation queues the start source;
the normal turn path runs the pending Hook and associates its actual turn ID.
A thread-only probe or null-turn-only filter cannot qualify that path. Bind the
native first turn when a useful authorized task needs the observation; do not add
an otherwise unnecessary model task just to exercise a Hook. See the fixed-source
[trigger review](docs/operations/PROCEDURE-v3.3.md#2026-10-08-sessionstart-source-correction).

Read contracted JSON artifacts using their declared encoding and preserve raw
console bytes separately. Do not infer redirected PowerShell encoding from the
parent console or turn a console decoding error into a business failure. Bind
one absolute episode clock with QA and recovery reserves before effects; check
it before directory/process creation and before the final verdict. Recovery
must not reset that clock or replay an ambiguous/completed operation for a pass.

Declared executable fixture fingerprints must match their committed source bytes,
including nested worker bindings. Rebind affected current declarations after a
source change, preserve the original snapshots and failures, and rerun the
pre-dispatch identity guard. The current fixture-fingerprint regression covers
every declared execution reference; static conformance still does not prove execution.

CLI reports use UTF-8 on standard output, including redirected output. Decode
captured report bytes as UTF-8; callers need not change their system locale.
For ad hoc Python JSON reads, use `-X utf8` or an explicit UTF-8 stdout encoding;
ASCII-escaped JSON is also lossless across a text transport. Check received text
before rebinding it as recovery state. If transport has replaced characters,
preserve the damaged record and restore only source-backed fields from an intact
original; retain newer unaffected facts. Successful JSON parsing does not prove
that its strings survived the transport.

Distinguish a planning estimate from a user-bound execution limit or an immutable
test window. Include setup, model work, review and recovery in the relevant total;
model reminders and occasional clock reads are not automatic deadline enforcement.
Before dispatch, distinguish active worker time, waiting between stages and the
end-to-end wall clock. Reserve the bound native terminal response and material
semantic review, not only file writes. Once a transition's prerequisites are
verified, perform it promptly instead of consuming the worker's shared allowance
with repeated explanation or bookkeeping. Do not change those meanings afterward.
Use supported action-boundary guards when a hard limit matters. A missed test
window stays missed. Reconcile whether verified partial results and remaining
outcome work are still authorized before recovery; completing that work cannot
retroactively pass the failed window or authorize a replay, extra call or new cost.

Judge Skill invocation against the supported host route and actual use. Selecting
from the supplied metadata, reading instructions and applying them can be a normal
implicit route; require no invented generic invoke RPC or universal typed-array
transport. Reading alone does not prove authority, activation or delivery. Preserve
explicit-only and disabled policies, real selector provenance and target control;
an API example does not establish a local policy bypass. Keep failed reads and
truncated instructions distinct from complete loading and verified task results.

Generated executable entry points need a check through the target interpreter,
using the actual delivered bytes and a harmless substitute target. Isolate PATH
and user-data roots so a parsing error cannot dispatch a real tool or Agent;
verify the called target and arguments as well as the exit code. Windows cmd
launchers use ASCII control text and CRLF, with localization in separate prose;
repository-wide LF conventions are not an executable-format guarantee.

Separate immutable evidence copies from runtime paths that an authorized effect
may replace or retire. Bind preserved bytes outside the changed component before
that effect, then verify the applicable new state and recovery copy. Requiring a
retired cache path to remain present is not evidence preservation. Keep the failed
procedure and the observed post-state distinct; an already correct target does
not justify repeating an installation or trust write.

When an effect depends on a connection's source, bind peer observations to the
same connection that carries its requests and receipts. Redirects, reconnects or
proxy replacement can break that relationship even when the original peer check
passed. Disable unwanted route changes or recheck the new connection. Retain raw
interface fields and distinguish an omitted auxiliary field from an unobserved
required fact; neither a guessed value nor a self-written success flag proves it.

After changing a package, verify the committed candidate in a fresh checkout
before pushing. Repository text uses LF through `.gitattributes`; a Windows
editor or generator can leave CRLF in the working tree until Git normalizes it.
Bind the package digest to the bytes that will actually be distributed, and keep
local, committed and installed package identities distinct.

These checks are maintainer tooling, not ordinary-user prerequisites. The
current validator controls admission; test counts or green static checks do not
prove normal-entry behavior, value, cross-host coverage or production readiness.
Keep historical fixture subjects separate from changed candidate packages.

The [native-resource reader](scripts/inspect_native_resources.py) requires the
complete, prospectively bound set of process-record labels. It rejects missing,
unexpected or malformed records; valid record shape does not prove process
ownership, successful exit or protection of unobserved filesystem locations.

The native lifecycle CI jobs run the existing
[package lifecycle observer](scripts/observe_codex_lifecycle.py) on Linux and
macOS with a version-bound official Codex CLI, an isolated configuration home
and fixed loopback responses. The base episode uses four; the hot-reload episode
uses six. They do not call a model service or use a
ChatGPT account. The 600-second episode, 60-second request and 15-second recovery
bounds apply to this CI observation, not to product defaults. Package installation,
actual Hook/Skill exposure, interruption/resume and cleanup are checked within
the recorded episode. A POSIX process group is not a Windows Job or a sandbox:
its result cannot prove that a descendant which starts another session was
contained. The observer records its controller and the scope it can observe.

The separate `test_native_state_mcp.py --native-codex` rejection and scoped-Hook
fixtures use three fixed replies and keep their existing 150-second work,
30-second request and 15-second recovery bounds. Codex 0.156 starts a default
curated-repository Git sync independently of the local Accord installation.
These MCP fixtures explicitly replace that unrelated source with a task-owned
empty Git catalogue through a process-private URL-prefix rewrite. They retain
real Git, native plugin installation, Hook/MCP checks and the original natural
release requirement. The manifest records this source substitution; the active
Git repository (including refs, objects and configuration), retained copy and
private rewrite file must match before exposure and at final verification.
The private retained Git event trace records actual commands for later diagnosis.
This isolation belongs only to these MCP fixtures, not the shared environment
builder or other lifecycle cases. It does not qualify public catalogue content,
default network startup or upstream background-task shutdown. Preserve original
failures and evaluate platform results against their recorded inputs.

The workflow retains source-package, raw diagnostics and its separate readback
for 14 days. Its job-owned installation and working-file cleanup step runs only
when the job is successful; a failed or cancelled job does not establish that
step's cleanup. Preserve
any evidence needed for a release decision before the CI artifacts expire;
CI success alone does not grant formal admission. These jobs provide native
macOS/Linux mechanism evidence; they do not run the Xcode interface. JetBrains
and Xcode integrations are deferred for 3.3. Their configuration, permissions,
loading and interaction need separate evidence if a later authorized scope
selects them. Reuse feasible hosted checks for the current selected scope.

The [native lifecycle observer](scripts/observe_codex_lifecycle.py) reuses Codex's
plugin and App Server controls for a bounded, credential-free protocol fixture.
Use `prepare --help` to bind the current package, marketplace manifest, native
Codex and Node executables, a fresh evidence root, necessary protected files
(repeat `--protected-file`; hashes only), and workload-based deadlines.
Review that manifest before `run --evidence <prepared-root>`; a prepared root
permits one run. `inspect --evidence <prepared-root>` checks retained evidence
without dispatching another native task. Preserve failed attempts separately.
The fixed local response tests lifecycle mechanisms, not model judgment or
ordinary-user delivery. Raw requests, native responses, state, package bytes and
all seven process records remain inputs to independent review and admission.
Configuration preservation requires retained configuration sources, including
intermediate exposure changes; protected-file hashes alone cannot establish it.
All checkpoint helpers share owned process containment and release checks.
Retain graceful-phase samples and auxiliary sampling errors independently so
failed diagnostics cannot prevent cleanup or replace the original failure.

Bind the code that actually executes, observes and recovers a maintainer case,
including dynamic imports, inherited controller methods and late cleanup code.
`sys.modules` alone is not a complete dependency inventory. Check the expected
source set as well as each digest before dispatch; keep native programs and data
roles explicit. Prefer a task-independent adapter over importing an old business
episode for its wrapper. A later source audit does not retroactively establish
prebinding; retain valid behavior evidence and limit the affected provenance claim.

For an existing file checkpoint, revising outputs does not adopt changed input
bytes or remove an input's protection. Use the installed helper's `--help` and
current `status`: each changed or removed reference needs an explicit
`inputRevisions` disposition with its exact observed fingerprint and scoped reason.
Verify the actual authority first; the helper checks the bound observation, not
the truth of that reason. Ordinary unchanged rebinding and added protections stay
lightweight. Older helpers silently refreshed inputs; keep unfinished work with a
compatible executor and do not infer installed support from repository code.

The [five-turn collaboration fixture](product/cases/coordination-v3.3.json)
binds one local agreement, pause and correction episode. Its read-only
[file observer](scripts/inspect_coordination.py) requires pre-turn original
identities and observed predecessor snapshots. A structural pass leaves semantic
review open; the caller must also bind and inspect actual native inputs, terminal
states, authorization, prose and resource recovery. Do not apply this fixture as
a general workflow or supply rescue prompts to obtain a passing case.

Exact prompt comparison checks input provenance, not keyword-based authorization.
Evaluate the contextual meaning, referent, conditions and scope of each input,
and preserve the relationships between simultaneous decisions, questions and
unfinished work. Agreement wording alone cannot establish this coverage. Use
meaning-preserving variants and contrasting meanings in the same wording;
observe actual actions and effects, not a growing synonym list or self-reported
intent labels. Keep each result within the semantic situations actually tested.

Native contextual intent understanding is the starting capability. Accord
preserves and coordinates the goal, authority, dependencies, actions and evidence;
it does not need a separate language interpreter. Inspect the full input and
available context before locating a failure in interpretation, state transfer,
execution or verification. Do not turn every character into an independent
instruction, drop a meaningful qualifier, or let one blocked unit suppress clear
independent work. Historical Skills and upstream rules are evidence for reusable
problems and methods, not authority to restore an entire instruction chain.

Keep diagnostic workspace names and visible metadata free of expected actions.
For contextual contrasts, use the same neutral workspace and retained snapshots
when feasible; disclose remaining differences, user instructions and ordering.
Native-only observations do not add Accord function or value coverage.

For ephemeral App Server tasks, retain native input/item/turn events while they
occur. Codex 0.154 rejects `thread/read(includeTurns=true)` for these tasks;
do not append that unsupported history read as a completion prerequisite.
Preserve any auxiliary observation error separately from the required evidence.
Use [NativeTurnWatch](scripts/codex_events.py) on the bound thread and turn to
verify the final answer and terminal status. Verify a submitted Skill item from
the turn input and the corresponding user-message event. For diagnostics before
inference, `codex debug prompt-input` previews locally assembled input. See the
[Codex developer command reference](https://learn.chatgpt.com/docs/developer-commands#codex-debug-prompt-input).

For a check of which Skill instructions reached the model, set
`CODEX_ROLLOUT_TRACE_ROOT` on the owned App Server process when the build supports
local rollout tracing. Point it at a private directory. Reduce the bundle with
the recording executable using `codex debug trace-reduce`. Follow the target
turn's raw outgoing request and compare its Skill body with the reviewed source.
A WebSocket continuation can carry only incremental input. Use separately linked
full input to reconstruct context and attribute delivery to the request that
carried the body. Reuse the same recording for further reviews of that inference.
Keep raw captures local and share the verified findings and digests. See the
[Codex rollout trace format](https://github.com/openai/codex/blob/rust-v0.171.0/codex-rs/rollout-trace/README.md#bundle-layout).

Evidence sufficiency follows the bound criteria, not a reviewer's preferred
capture format. Distinguish an expected flag from a measurement produced by an
executed, source-bound observer. Disclose derived measurements and their limits;
an additional snapshot or observer is a recommendation unless a concrete gap or
binding criterion makes it necessary. Do not add a mandatory gate by preference.
When reviewer material is excluded from an actor, keep startup inventory inside
the permitted roots. Directory metadata is access too; disclose it separately
from content reads and verify access claims against actual tool calls.

For serialized App Server observers, [BoundedRpc](scripts/codex_rpc.py) separates
the work deadline from a fixed recovery window. Bind work, per-request and recovery
limits before execution. At a work deadline or failure, call `begin_recovery` with
the independently verified owned thread ID; only interruption, state reading and
unsubscribe for that target remain available. Recovery cannot renew its window
or resume work. An expired request is rejected before dispatch. After a send
attempt, a timeout means an uncertain effect, so reconcile the native state instead
of blindly retrying. A received RPC error is distinct from a deadline; an interrupt
acknowledgement alone does not prove that the turn stopped.

This helper does not supply a transport, authenticate ownership, cancel a turn
automatically or control the host's permissions. The caller retains raw events,
supplies the required `on_event` handler for interleaved notifications/requests,
provides bounded send/receive callbacks
using the same monotonic clock, and independently bounds process/resource cleanup.
Other transport/protocol failures also require post-state reconciliation. Keep
historical observers unchanged when their bytes are part of earlier evidence.

Encode testable, risk-relevant constraints in repeatable checks tied to the
authorized requirement and observable result. Challenge critical checks with
known failures; use targeted mutation or fault injection when it adds confidence.
Keep mutation survivors, equivalent changes, timeouts and tool errors distinct;
[PIT explains these limits](https://pitest.org/quickstart/basic_concepts/).
Broad mutation campaigns and universal score thresholds are not prerequisites.

Bind checks to the meaning of the requirement. A declared set's presentation
order must not invalidate reusable evidence; preserve original record identity
separately from semantic comparison. Actual membership, authority, criteria or
scope changes still invalidate affected reuse and require review. Exercise both
equivalent rearrangements and substantive changes when maintaining such checks.

Before consequential shell effects, require an explicit successful result for
each necessary precondition and propagate evaluation errors. An exit code of zero
does not settle a command that also reported a failed guard. In PowerShell use
terminating error handling for the guarded sequence, flatten native collections
before testing item properties, and do not continue deletion or another write
after a precondition error. Inspect partial effects before retrying; corrections
and post-state checks do not retroactively make the failed guard successful.

Complexity, coverage and CRAP help locate change risk; they cannot establish
requirement coverage, architecture quality or product value. Define the measured
unit, coverage kind and justified threshold before using a metric as a gate.
[CRAP's original rationale](https://www.artima.com/weblogs/viewpost.jsp?thread=210575)
also warns against making metrics the objective. Preserve behavior and cohesive
interfaces rather than splitting code merely to lower a score.

Keep intent, authority, rationale and unencoded requirements alongside executable
checks; both can become wrong or stale. Gherkin needs
[step implementations](https://cucumber.io/docs/cucumber/step-definitions/)
and meaningful assertions. Agent-written QA is not independent ground truth.
Prefer supported controls at the action boundary for consequential constraints,
and verify their enforcement; when unavailable, disclose the limit of guidance.
Choose reviewer roles and fresh contexts by actual risk and coordination cost,
not a fixed five-Agent pipeline. Changes to checks need affected review and
counterexamples, not permission to redefine an unmet requirement as a pass.

For a time-bounded maintenance review, set an evidence-gathering cutoff that
leaves time to verify source references and deliver findings. Start with the
passages needed to establish scope and apply the relevant criteria. Expand reads
to resolve specific gaps. Use the reserved time to submit supported findings
and identify any required checks still unverified.

For functional claims, bind the actual entry, executor, composition, exact package,
conditions, observable effects, independent post-state and evidence limits.
Use a suitable native comparison for claimed benefit; account for extra Skills,
configuration, model routes, evaluator assistance and lifecycle costs.
A changed package or material host condition needs fresh affected evidence.

Follow the current source's conditional release requirements, including the
complete committed and pushed exact candidate, functional and quality acceptance,
fresh package/host evidence, independent review, hosted checks, accurate changelog,
canonical publication and verified post-release cleanup. Existing authorization
does not create readiness or authorize a new trust, data, cost or destructive
boundary. Do not silently alter installed user packages or rewrite published tags.
Historical release procedures remain
[available at their exact revision](https://github.com/yiheng8023/YIYUAN-Accord/blob/4f9a21d79729867bed3bc89917b64c8386ce9ac6/CONTRIBUTING.md);
consult them only for the historical evidence or subjects they describe.

## Safe contributions

Do not submit credentials, private memory, account state, restricted material or
unsanitized host configuration. See [SECURITY.md](SECURITY.md) and
[license policy](docs/license-policy.md).

Unless agreed in writing before acceptance, an intentional contribution uses the
license already applicable to the affected file, and the contributor represents
the right to submit it. Contributions do not transfer third-party trademarks,
private data or material whose terms do not permit inclusion.
