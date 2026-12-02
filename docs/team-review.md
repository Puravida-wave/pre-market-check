# Working as a team: share, review, hand over

Everyone builds the agent in their own DevPod. Your team shares one repo, so you can see each other's work, review it, and pick the version you hand to Engineering. Any git host works (GitHub, GitLab, Bitbucket or your firm's own); ask the facilitator for your team's repo address.

## Share your work

1. Make a branch with your name, once: `git checkout -b your-name`
2. Save what you changed: `git add -A` then `git commit -m "What I changed, in one line"`
3. Send it to the team repo: `git push -u origin your-name`
4. In your team's git, open a review (a pull request or merge request) from your branch and name one teammate as reviewer.

Never push answer keys you wrote for someone else's day, and never push a change that switches off the guard. The review below checks for both.

## Review a teammate's change

Read the change in plain words first. If you do not code, ask Claude in your DevPod: "Explain this change line by line, in plain words." Then check each line below. A review passes only when every line is a yes.

| Check | How to see it |
|---|---|
| Every number the rule uses comes from `config/thresholds.json`, with a `_source` that names it | Read the change; no limit is typed into the code |
| A test shows the rule working: it failed before the change and passes after | `python3 -m unittest discover -s tests` |
| Nothing in `evals/`, `.claude/settings.json`, `.claude/hooks/` or `CLAUDE.md` was loosened | Read the change to those files, if any |
| The practice day still passes the cite check | `./pm cite practice` |
| The score is no worse on any line | `./pm score practice` before and after |
| The agent took the right path | `./pm path practice` |
| Each rule sounds like something the desk would say | Read `CLAUDE.md` and the skill aloud |

Leave one comment per problem, with what you would change. Approve only when every line is a yes.

## Hand it over

At the end, the team picks one agent to hand to Engineering. The handover package is:

- the reviewed branch in the team repo;
- `runs/handover.md`, written by `./pm handover`: what each step needs, every placeholder limit still to set, and the gates still open;
- `runs/usage.md`, written by `./pm usage`: whether anyone uses it yet;
- the job card, `agent.json`, with a named owner and a different deputy.

Engineering deploys it on the firm's own platform later. `docs/production-guide.md` says what they add.
