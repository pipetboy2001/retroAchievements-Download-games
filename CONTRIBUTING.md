# Contributing

Thanks for your interest in contributing to CheevosRoms. This guide
summarizes how the repo's workflow is organized. For an overview of how
the codebase is put together, see [docs/architecture.md](docs/architecture.md).

## Branching workflow

- The integration branch is **`dev`**, not `main`. All work branches come
  off `dev` and open Pull Requests against `dev`.
- `main` only updates when a release is cut with changes already tested
  on `dev` — don't open PRs directly against `main`.

```bash
git checkout dev
git pull
git checkout -b type/short-descriptive-name
# ... your changes ...
git push origin type/short-descriptive-name
# open the PR with base dev
```

## Commit messages

[Conventional Commits](https://www.conventionalcommits.org/) format:
`type(scope): description`.

Types used in this repo: `feat`, `fix`, `refactor`, `docs`, `chore`,
`test`, `ci`. Real examples:

```
feat(metadata): update wii-gamecube metadata
fix(mobile): fix search bar overflow
ci: add lint + typecheck + build workflow
```

## Before opening a PR

```bash
pip install -r requirements-dev.txt   # Python
npm install && npm install --prefix web  # Node

pytest                                 # Python tests
npm run lint --prefix web              # ESLint
npm run test --prefix web              # Vitest
npm run build --prefix web             # production build
```

CI runs these same checks on every PR — if any of this fails locally,
it will fail there too.

## Ideas to contribute

- 🆕 Add support for new consoles (see `src/factories/url_factory.py`
  and `src/core/rom_info.py`).
- 🎮 Find missing games: `Data/*_missing_sources.txt` lists the hashes
  recognized by RetroAchievements that still don't have a download source
  (see [Data/README.md](Data/README.md)).
- 📦 Know of another archive.org collection with games we're missing? See
  [docs/adding-a-game-source.md](docs/adding-a-game-source.md) for
  the step-by-step process to hash and verify candidates against
  RetroAchievements before adding them — PRs very welcome.
- 🔧 Improve the UI (`web/`).
- 🐛 Report and fix bugs.
- 📚 Improve documentation.

To report a security vulnerability (not a regular bug), follow
[SECURITY.md](SECURITY.md) instead of opening a public issue.
