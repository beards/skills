# skills

Agent Skills by beards, following the [Agent Skills specification](https://agentskills.io/specification). Every skill is installable on its own; installing all of them at once never conflicts.

Primary targets: Claude Code, Codex, Grok Build, and Pi.

## Install

Every install goes through [`npx skills`](https://github.com/vercel-labs/skills). Pick your agent with `-a` (`claude-code`, `codex`, `grok`, `pi`) and add `-g` for a user-level install.

```sh
# list what's available
npx skills add beards/skills --list

# one skill
npx skills add beards/skills -s ds-code-review -a claude-code -g

# every skill
npx skills add beards/skills -s '*' -a claude-code -g

# update installed skills
npx skills update
```

Stick to `npx skills` for every skill you take from this repo. Another channel (a Claude Code plugin, `gh skill install`, `pi install`) installs a second copy under a different path, and the agent then sees the skill twice.

## Skills

| Skill | What it does |
| ----- | ------------ |
| `ds-code-review` | Reviews a PR or branch against its goal from several lenses (goal, regression, edge cases, design, base drift), then verifies every finding above nit with evidence before reporting it. Picks its depth from what the change does; `--quick`, `--standard` and `--deep` override it. Reviews a new version of a finished PR by what changed since, and leaves out what a repo's `## Code Review Rules` say not to report. |
| `ds-vsphere` | Operates a VMware vCenter through govc (inventory, power, snapshots). Asks for the vCenter, credentials and the user's own folders on first use, and keeps writes inside those folders. |
| `ds-dispatch` | Turns the session into a dispatcher inside Herdr (desktop app via `hc`, or TUI via `herdr`, whichever it runs in): starts each task in its own agent session, relays results from on-disk reports, and hands sessions to the user and back without both typing at once. |
| `ds-pr-watch` | Tracks GitHub PRs (your own, or ones you reviewed) for new comments and commits, and your own for merge conflicts, with a zero-token `gh` check, then judges each new comment, or each fix to your review, with reply drafts you approve before anything is posted. Optional runners (one for the Claude Code CLI) evaluate headless in a fork of the session that wrote or reviewed the PR, behind a plan-usage gate on a launchd or cron schedule. |

## Contributing

Conventions for adding a skill live in [AGENTS.md](AGENTS.md). Run `scripts/validate` before committing; CI runs the same checks.

## License

[MIT](LICENSE)
