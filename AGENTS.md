# pixel-science-shorts

This repository is an agent skill that makes one-minute vertical pixel-art science shorts from one line.

- **Making a film:** when the user gives a topic or question for a short ("/new ...", "make a pixel science
  short about ..."), read `./SKILL.md` and follow it. Films are created under `films/<slug>/` in the user's
  working folder, never inside this repository.
- **Revising a film:** "/revise <notes>": `./SKILL.md`, section /revise, with `references/revise.md`.
- **Editing the kit itself:** English only. Keep `SKILL.md` under 500 lines with details in `references/`.
  Dependencies stay at numpy, Pillow and ffmpeg. New scene code goes in `archetypes/` with a test; agent-made
  files use the `bk_` prefix. Run `python -m pytest tests -q` and `python scripts/gen_docs.py` before a commit.
  No keys, personal paths or reference screenshots in the repository.

To use the skill from another project, add to that project's `AGENTS.md` (adjust the path):

```markdown
When the user asks for a pixel science short, read and follow ~/.claude/skills/pixel-science-shorts/SKILL.md.
```
