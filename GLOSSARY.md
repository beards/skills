# Skills

A public collection of independently installable Agent Skills, some of which can be composed into workflows.

## Collection

**Skill**:
A single unit of agent capability, defined by one `SKILL.md` and its supporting files, conforming to the Agent Skills standard.
_Avoid_: Plugin, command, prompt

**Prefix**:
The fixed `ds-` that begins every skill's name, keeping it distinct from same-named skills from other sources.
_Avoid_: Namespace, scope

**Leaf skill**:
A skill that works entirely on its own and never depends on another skill by name.

**Capability fallback**:
A step that uses whichever installed skill, or project instruction, covers a capability (such as fetching an issue), and falls back to a generic built-in method when none does.
_Avoid_: Optional dependency, soft dependency

**Orchestrator skill**:
A skill whose job is to chain other skills into a workflow, referring to them by name and degrading or asking for installation when one is missing.
_Avoid_: Meta-skill, pipeline

**Standalone install**:
Installing one chosen skill by itself.

**Full install**:
Installing every skill in the collection at once.
_Avoid_: Bundle install, install all

**Enhancement**:
Harness-specific behaviour (for example subagents) that a skill uses when available but never depends on for its core flow.

## Review

**Goal**:
What a change under review set out to achieve (a feature to add or a bug to fix), taken from wherever it is plainly stated (PR description, ticket, spec), or confirmed by the user when it had to be inferred.
_Avoid_: Intent, purpose

**Review set**:
Several PRs reviewed together as one change, usually split across repos, sharing one Goal and one fact pack.
_Avoid_: PR group, batch

**Background PR**:
A merged or closed PR included in a Review set for context only; no problem is reported against it.

**Follow-up review**:
A review of a change after an earlier finished review, covering only what changed since and whether the problems it reported still hold.
_Avoid_: Re-review, second pass, incremental review

**Depth**:
How much independent checking a review gets: quick (one agent finds and verifies), standard (an independent sweep, and independent verification of what matters most) or deep (independent verification throughout, plus a Coverage inventory).
_Avoid_: Mode, level, effort

**Coverage inventory**:
In a deep review, the list of changed behaviours, fixed before finding, with a record of who checked each one's callers, requirements and Lenses.
_Avoid_: Coverage matrix, checklist

**Fact pack**:
The judgement-free record of a change under review (its Goal, diff, changed files and relevant call sites) that every Lens starts from.
_Avoid_: Context summary, brief

**Review rule**:
A repo's own statement of what a review must not report, kept under `## Code Review Rules` in its agent instructions and read from the version the change started from.
_Avoid_: Suppression, ignore list

**Lens**:
One angle a change is reviewed from, such as regression or over-design.
_Avoid_: Axis, dimension, angle

**Finding**:
A suspected problem tied to a concrete location and a concrete failure scenario.
_Avoid_: Issue, comment

**Suspicion**:
A concern a finder could neither turn into a Finding nor refute by testing it, listed in the report as not verified.

**Verdict**:
The outcome of verifying a Finding: confirmed with evidence, refuted, or unverifiable.

**Prior comment**:
A comment by someone other than the change's author, person or bot, that already raises a problem on the change under review.
_Avoid_: Existing review, other feedback

**Pre-existing problem**:
A problem the change did not introduce, expose further, or make easier to trigger.
