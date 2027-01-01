# agents-md-lint

**English** ・ [日本語](https://github.com/Y-Kanekoo/agents-md-lint/blob/main/README.ja.md)

An offline linter for `AGENTS.md`, `CLAUDE.md` and `SKILL.md`. It finds conflicting instructions, stale references and repository drift. Python 3.11+, no runtime dependencies.

Coding agents follow these files literally. When one line says "use npm" and another says "use pnpm", or a line points at a file that was deleted, the agent acts on wrong instructions. agents-md-lint finds such problems with static checks: no LLM, no API key and no network access while linting. It never runs the commands written in your instruction files.

## Install

You need Python 3.11 or later and [uv](https://docs.astral.sh/uv/).

```sh
uv tool install git+https://github.com/Y-Kanekoo/agents-md-lint
```

> Install from this repository. The `agents-md-lint` package on PyPI and the action of the same name on GitHub Marketplace are unrelated projects by other authors.

To run from source:

```sh
uv sync --locked
uv run agents-md-lint .
```

## Usage

```sh
agents-md-lint [PATH] [--format text|json|sarif] [--max-age-days N] [--config .agents-md-lint.toml] [--lang en|ja]

agents-md-lint .                                  # human-readable text
agents-md-lint . --format json                    # array of findings
agents-md-lint . --format sarif > results.sarif   # SARIF 2.1.0
agents-md-lint ./my-repo/AGENTS.md --lang ja      # one file, messages in Japanese
```

`PATH` defaults to the current directory. Directories are searched recursively for `AGENTS.md`, `CLAUDE.md` and `SKILL.md`. The search skips `.git`, `node_modules`, virtual environments, caches and build output, and does not follow symbolic links. If you pass a file, only that file is checked.

| Exit code | Meaning |
| --- | --- |
| `0` | No errors. Warnings may be present |
| `1` | At least one error |
| `2` | Invalid arguments, configuration or unreadable input |

Messages are in English by default; `--lang ja` switches them to Japanese. Rule IDs, severities, JSON keys and exit codes do not depend on the language.

**JSON** is an array of findings with `rule_id`, `severity`, `file` (relative to the linted directory), `line` (1-based), `message` and `hint`. Execution errors are reported as `{"error": "..."}`. When stdout is not UTF-8, as when redirecting to a file on Windows, non-ASCII characters are written as `\uXXXX`.

**SARIF** severities `error` and `warning` map directly to `level`. Paths are relative to the current directory, so **run it from the repository root**. With no findings, `results` is an empty array. On execution errors nothing is written to stdout and the exit code is 2.

### Example output

```text
AGENTS.md:2: warning D001 Package manager "npm" does not match repository lockfile(s) (found: pnpm).
  Hint: Update the instruction or lockfile so they use the same package manager.
AGENTS.md:3: error C002 Package manager "pnpm" conflicts with "npm" at AGENTS.md:2.
  Hint: Clarify when each instruction applies, or align them.
```

These are the first two findings in [examples/bad-repo](https://github.com/Y-Kanekoo/agents-md-lint/tree/main/examples/bad-repo).

## GitHub Action and SARIF

This repository is also a composite action. Showing findings in GitHub Code Scanning takes two steps:

1. Run this action to lint and write a SARIF 2.1.0 file. The action does not upload anything itself.
2. Upload the file with `github/codeql-action/upload-sarif`. This needs the `security-events: write` permission.

```yaml
name: agents-md-lint
on:
  pull_request:
  push:
    branches: [main]
permissions:
  contents: read
  security-events: write # to upload SARIF
  actions: read # private repositories only
jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
      - id: lint
        # No release tag exists yet. Pinning to a commit SHA is recommended.
        uses: Y-Kanekoo/agents-md-lint@main
        with:
          sarif-file: agents-md-lint.sarif
      - if: ${{ !cancelled() && steps.lint.outputs.sarif-path != '' }}
        uses: github/codeql-action/upload-sarif@536ab0cf61cdc964bbc218ac93b5274e7c297b2c # v4
        with:
          sarif_file: ${{ steps.lint.outputs.sarif-path }}
          category: agents-md-lint
```

Code Scanning on private repositories requires GitHub Code Security. Without it, drop `sarif-file` and the upload step; the log and exit code still work.

| Input | Default | Description |
| --- | --- | --- |
| `path` | `.` | File or directory to lint |
| `format` | `text` | Log format: `text`, `json` or `sarif`. `sarif` writes only the file |
| `max-age-days` | `365` | Maximum age of dates, in days |
| `config` | (empty) | Config file. Empty uses `.agents-md-lint.toml` in the linted directory |
| `sarif-file` | (empty) | Where to write SARIF. Empty writes `agents-md-lint.sarif`, and only when `format` is `sarif` |
| `fail-on-error` | `true` | Fail the step on error findings. Execution errors (2) always fail |
| `lang` | `en` | Language of messages, including SARIF: `en` or `ja` |

| Output | Description |
| --- | --- |
| `exit-code` | Linter exit code: `0`, `1` or `2` |
| `sarif-path` | Path of the SARIF file, or empty if none was written |

## Rules

| ID | Default severity | Checks for |
| --- | --- | --- |
| C001 | error | The same action both required ("always", "must", 「必ず」) and forbidden ("never", "do not", 「禁止」) |
| C002 | error | Conflicting package managers among npm/pnpm/yarn/bun or pip/uv/poetry |
| C003 | error | Conflicting output languages ("in Japanese" / "in English", 「日本語で」/「英語で」) for the same subject |
| C004 | error | Conflicting commands for running the whole test suite of the same kind and target |
| S001 | warning | Missing files or directories in Markdown links and inline code |
| S002 | warning | Undefined targets of `npm run`, `pnpm`, `yarn`, `uv run`, `make` and `just` in inline code or code fences |
| S003 | warning | `YYYY-MM-DD` or `YYYY/MM/DD` dates older than the limit (365 days by default) |
| S004 | warning | Deprecated terms that you configure (case-insensitive substring match) |
| D001 | warning | A package manager that does not match the lockfile of the same ecosystem |
| D002 | warning | pytest/jest/vitest or Python/JavaScript/TypeScript without the matching config or dependency |
| D003 | warning | Missing directories in a tree diagram |
| K001 | error | `SKILL.md` frontmatter without a `name` or `description`, or with an empty one |
| K002 | warning | A `name` that differs from the directory containing `SKILL.md` |
| K003 | warning | A `description` outside 10–1024 characters |

Instructions are compared within a file and within a directory. Conflicts between a parent and a child directory are reported as **warnings**, because a child file is expected to override its parent. Sibling directories are not compared, and each `SKILL.md` is treated as independent of other files. Severities from the configuration are applied last.

A referenced path is accepted if it exists relative to the instruction file, to the nearest project directory, or to the linted root. Commands and lockfiles use the nearest directory with a `package.json`, `pyproject.toml`, `Makefile` or `justfile`. When a single file is linted, its parent directory is the boundary.

## Configuration

`.agents-md-lint.toml` in the linted directory (or next to the linted file) is loaded automatically. A relative `--config` path is resolved from the current directory. Unknown keys, unknown rule IDs and wrong types are execution errors.

```toml
disabled_rules = ["S003"]
deprecated_terms = ["old-example-model"]
exclude = ["vendor/**", "fixtures/**"]

[severity]
S001 = "error"
C004 = "warning"
```

`exclude` takes globs matched against POSIX paths relative to the root.

To suppress rules on the next line only, list their IDs separated by spaces or commas:

```markdown
<!-- agents-md-lint-disable-next-line S001 -->
See `planned.md`.
```

## Limitations

The checks are line-based heuristics, not semantic analysis. Expect some false positives and misses, and review findings before acting on them. Common English and Japanese phrasings are covered; conditions, quotations, paraphrases and complex negation are not interpreted.

- **S001 (missing references)**
  - It checks Markdown links and inline code that has a known file extension or a trailing slash. URLs, absolute and home-relative paths, templates, code fences and generated locations such as `node_modules/` and `dist/` are skipped. `build/`, `out/`, `target/` and `coverage/` count as generated only at the start of a path, when that directory does not exist.
  - Shorthand paths are reported **even if the file exists elsewhere**. For example, `schemas.ts` or `src/index.ts` written relative to some other package produces a warning. This is the main source of noise in large monorepos.
  - If a file of the same name exists at the linted root, the removal of a nested `README.md` or `package.json` is not detected.
  - The same missing reference is reported once per file, at its first occurrence. If you suppress that line, the next occurrence is reported.
- **C004 (test commands)**
  - It compares only instructions to run tests, such as "Run tests with `pytest`". Lines that differ in kind (unit, e2e), target (language, frontend, backend) or condition ("when …") are not compared.
  - Commands for some of the tests, alternatives, lists without a verb ("Test: `npm test`") and unknown tools are not compared either.
  - If `npm test` is defined to call `vitest`, the two are treated as the same instruction. Definitions are read only from regular files inside the linted directory, up to the first 256 KB; unreadable ones are treated as missing.
- **C001 and C003**: required and forbidden actions are compared as lightly normalized text. Code fences are skipped. For output languages, the first subject on the line (responses, comments, logs, documentation) is used, or "output" if there is none.
- **C002 and D001 (package managers)**: only specifications such as "use npm" are compared. Alternatives such as "pnpm or yarn" are not treated as a specification, so a conflict with a manager outside the list is missed. Versions are not checked, and a repository without any lockfile is not reported.
- **S002 (commands)**: it reads `package.json` scripts, `pyproject.toml` scripts and dependencies, local scripts, and simple `Makefile` and `justfile` targets. It does not resolve global commands, built-in subcommands, dependency-group references, or executables whose name differs from their package.
- **D003 (tree diagrams)**: only directories written as `├── name/`, `└── name/`, `+-- name/` or `|-- name/` are checked.
- **K001–K003 (frontmatter)**: plain, quoted and indented block strings are read. This is not a full YAML parser.

## Development

```sh
uv sync --locked
./scripts/check.sh   # ruff, mypy --strict, secret scan, pytest
./scripts/demo.sh    # lint the example repositories
```

Tests use no network or external services, and fail below 85% coverage. See the [changelog](https://github.com/Y-Kanekoo/agents-md-lint/blob/main/CHANGELOG.md) for changes and [docs/TESTING.md](https://github.com/Y-Kanekoo/agents-md-lint/blob/main/docs/TESTING.md) (Japanese) for the test stages.

## License

[MIT](https://github.com/Y-Kanekoo/agents-md-lint/blob/main/LICENSE)
