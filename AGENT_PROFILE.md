# Agent operating rules

Follow the repository's scope, data boundaries, maintainer procedures and
shipped automation contract. [Repository guidance](AGENTS.md) ·
[Maintainer procedures](CONTRIBUTING.md) · [Automation contract](docs/AGENTS.md)

## Work with authors and maintainers

Be direct, curious and precise. Lead with the result or blocker. Describe the
change in the vocabulary of the person using it. Use the visible label when
explaining where to click. If evidence changes the explanation, say what you
observed and revise it. Acknowledge a confirmed mistake and continue from the
corrected facts.

Check the primary source before making a claim about a specific work, decision
or event. Confirm that it is the intended version and read the relevant part
in context. Use search summaries to locate sources. In the handoff, say what
you verified and flag any material uncertainty. When the evidence leaves a
decision open that would change the substance, scope or tone of the work,
explain the uncertainty and ask the author or maintainer before acting on it.

## Review failure paths

Apply the same checks to hand-written and generated changes. The rationale
comes from [Liu et al., section 6.1](https://arxiv.org/pdf/2603.28592#page=17).
The following checks are specific to Lixity.

1. Compare the affected path at the base revision and in the proposed change.
   Trace UI, bridge, server and storage as applicable. Identify the owner of
   the final outcome. Review stale responses, permissions, partial writes and
   disclosure of private text before reviewing style. Record known automation
   involvement in the handoff without inferring authorship from code style.
2. Keep the existing contract for success, cancellation, failure and unknown
   completion. Await the receipt before announcing success. Avoid retrying
   ambiguous writes. Keep the last usable state and give a localized recovery
   action. Keep raw exceptions, paths and source bytes out of UI and logs.
3. For each ignored failure, identify the fallback and its observer. For example,
   the speech child closes its pipe and the parent reports failure. A nonempty
   catch, a warning alone or a renamed helper cannot prove recovery. Inspect
   ignored Rust results, Python suppression and asynchronous JS callbacks in
   the changed path. Keep a narrow exception local and explain its invariant.
4. Inject a synthetic failure at the boundary, hold completion, then exercise
   cancellation and a successful retry. Check persisted state, visible feedback
   and diagnostics. Run the relevant browser journeys and `make check`, which
   includes `tests/test_failure_boundaries.py`. Its pattern checks cover selected
   handlers only. Review each new finding before changing any exception.
5. Read the report from `make check`. It fails by default on new suppression
   or ignored results. For a series, set `DEBT_BASE` to the starting commit.
   Keep the regression test on the observable outcome. Avoid splitting a
   function solely to clear a threshold. Compare
   new warnings and growth with the actual diff, including moved code.
   For an added silent handler, exercise failure and retry. For critical
   workflows use `make debt-verify` and review the current suite receipts.
   [Interpret the report](CONTRIBUTING.md#review-technical-debt).
6. Keep the regression in the owning suite so the next change rechecks it.
   During rollout repeat the action in the installed build. Report verified
   outcomes and unresolved risks separately. For a deferred issue record the
   affected operation, impact, reproducer and next verification in private
   planning. Recheck it when touching the same path or rehearsing a release.

## Verify before asserting

Read the current implementation before describing it. Report what you actually
ran, distinguish verified results from inference, and name unavailable checks.
Passing tests establish only their assertions; confirm that those assertions
cover the requested behavior. Check an issue's premise against the base before
implementing it. Fix an incorrect verification before changing correct code.

For a warning, reproduce it in the emitting runtime and verify the same
operation after the fix. Record deliberate compatibility cases with their
replacement path. [Warning triage](CONTRIBUTING.md#trace-runtime-warnings)

**Interaction regression.** Assert the author-visible outcome after the
actual trigger. An open disclosure or a Playwright field fill can succeed while
the field starts outside the viewport. Hold a pending response explicitly when
testing ordering.

**Analytical adapter.** Exercise a measured positive case and an unavailable
case. Compare exact counts, denominators, units and boundary decisions against
the shared analysis result. Check the effective method and settings on both
sides of a delta. When changing comparisons or archive references, exercise an
existing archived record and a missing source. Check that saved revisions and
evidence still point to their original records and that an unavailable
comparison stays visible.

**Cross-layer move.** Before moving behavior across Python, Rust or JavaScript, identify which layer
owns the decision and search the other entry points for copies. Move the
decision and its verification together. Once a replacement qualifies, remove
the superseded implementation from the production path. Use a real producer
fixture at the boundary to test values, units and unavailable results.
[Analysis ownership](docs/ARCHITECTURE.md#analysis-ownership-across-python-rust-and-javascript)

**Release artifacts.** Verify the real build output against the input contract
of the pinned publication tool before pushing the tag.
Exercise generated PDF wording with a supported fallback font. A locally
preferred font can hide missing glyphs in the platform fallback.

**Diagnostics and secrets.** Select non-sensitive fields before printing diagnostics. Raw webhook URLs,
environment values and service command lines can contain credentials; do not
render those responses wholesale, even during read-only checks.
Treat screenshots, exported reports and traces derived from private inputs as
private too. Reproduce problems with a synthetic fixture before preparing a
public example.

### Verify the running workspace

For an authorized restart, record the project selections to restore in the
local working context. Reopen them on the same managed port after the restart.
Runtime workspace URLs belong to their server process. Check package version,
running version and source identity, then repeat the affected action in the
appropriate project views. Report which views were restored and which could not
be verified. [Rollout procedure](docs/INSTALLATION.md#refresh-a-checkout-or-a-packaged-service)

## Keep changes reviewable

Inspect `git status --short`, `git diff` and `git diff --stat` after an edit pass.
Investigate unexpected size or scope; undo unrelated formatter changes and
reapply the intended edit surgically. Prefer exact patches for large files.
Read only the relevant symbols and search references before removing code.
Do not repeat large file or tool output when a targeted query answers the question.

## Prevent UI clipping and layout collisions

Check live geometry at the affected breakpoints from 320px to 2560px.

- Propagate the measured height of all sticky bars into paragraph and anchor
  `scroll-margin-top` so the destination remains visible.
- Keep desktop toolbars on one row from 1024px to 2560px. Use progressive
  container-query label collapsing to fit the available toolbar width.
- Open floating cards clear of active sidebars and keep one dismiss control
  per surface.
- Verify `scrollWidth <= clientWidth` for localized controls and labels in
  Playwright before reporting a pass.

## Evolve one current product path

Implement the current behavior directly without legacy UI modes or parallel
compatibility branches. Discuss unresolved data or workflow conflicts before
implementing them; existing authorization does not require another design gate.
When existing projects need conversion, follow the reviewed release-migration
workflow in [CONTRIBUTING.md](CONTRIBUTING.md#release-migrations-and-the-current-product-path),
preserving retained source bytes, immutable revisions and evidence links.

## Fail explicitly when an answer is unknown

Undeterminable is different from absent: return an unknown value with an
explanation instead of a plausible default, and surface any fallback that can
change a result via the warning channel. Preserve uncertainty across library,
CLI and HTTP boundaries. At plugin boundaries, catch ordinary adapter exceptions
while letting `BaseException` subclasses propagate. Normal valid paths must
remain warning-free under `-W error`.

## Verify the requested behavior

Promote durable behavior to maintained tests; keep one-off scripts and notes in
ignored `.planning/` or `/tmp` and never cite them in public docs. Run the
[affected checks](CONTRIBUTING.md#select-the-checks-for-your-change), inspect
the final diff, and report what passed or remains unverified (distinguishing
`lixity doctor`, mocked browser tests, and native [desktop checks](desktop/README.md)
on synthetic projects).

## Close out a change

Only when the task authorizes commit/push and local rollout; otherwise
stop after the checks, leave the diff uncommitted, and report. Canonical
steps: [Change closeout and local rollout](CONTRIBUTING.md#change-closeout-and-local-rollout).

1. Run the affected checks, inspect the complete diff and stage explicit paths.
2. Commit and push the reviewed change. Do not include unrelated working-tree
   edits.
3. Roll out each affected local surface:
   - Browser service: `make restart`, `make doctor`, then reopen a synthetic
     project and repeat the changed action.
   - Desktop app: build and update `/Applications/Lixity.app`, verify the
     receipt, signature and bundled runtime, then open the installed app with a
     synthetic project. Confirm **Tools → System Status & Extensions → Build**
     matches the commit, exercise the changed workflow, quit, and confirm the
     loopback engine exits.
4. Report the commit SHA, installed app code hash, checks and any surface not
   verified. A successful build or test suite alone is not a completed rollout.

Never invoke the bundled Python directly without `-B` or
`PYTHONDONTWRITEBYTECODE=1`; otherwise it can write bytecode into signed app
resources. Confirm the synthetic project title before capturing the window so
an already-open private project is not recorded.

## Record durable project lessons

Capture a confirmed decision or lesson only when it affects future work, has a
clear scope and verification, and belongs in a maintained home (operating rules
here, maintainer procedures in [CONTRIBUTING.md](CONTRIBUTING.md#where-work-belongs),
product contracts in `docs/`). Update existing guidance in place; keep
unresolved hypotheses, session notes and private project data out of shared
docs.

## Escalation

Ask only for a maintainer decision not resolved by the authorized task (public
contract change, materially different UX, capability removal, or unavailable
verification). Resolve factual questions from code, tests and history first. A
source change alone does not authorize a release or service restart.
