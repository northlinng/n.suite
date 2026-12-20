# Contributing

## Repository layout

| Directory | Contents |
|---|---|
| n.ui/ | Terminal UI library, manifest at n.ui/nui/suite.json |
| n.proxy/ | Shared nproxy library |
| n.core/ | Suite manager, nsuite |
| n.stk/, n.exp/, n.mail/, n.bots/, n.panel/, n.watchdog/ | Applications |
| tools/ | Test runner and release helpers |
| docs/ | Installation, architecture, security and release documentation |

Each application has its own install.sh, package, tests/, README.md and CHANGELOG.md. See docs/ARCHITECTURE.md for details.

## Code requirements

- Python 3.10+; use the standard library only. Do not add external Python dependencies.
- The application interface and user-facing messages are currently in Russian; use formal address.
- Do not use emoji in code or documentation. Exceptions are Telegram bot messages and documented file/folder icons in n.exp and STK permissions. The rule is checked by tools/noemoji.py.
- Change an application's version only in its package __init__.py: update __version__ and __build__. Do not duplicate version values in install.sh or the manifest.
- Test interface changes at narrow terminal widths. Desktop layout is enabled at 60 columns and above.

## Tests

Run the complete test suite:

    tools/run_tests.sh

Run tests for one application:

    cd n.core && python3 -B -m unittest discover -s tests

Some tests (STK and the web panel) require a server-like environment. CI installs python3-pil, openssh-server and ufw; see .github/workflows/tests.yml. Before submitting changes, tools/run_tests.sh must pass.

## Commit conventions

The main branch should contain only meaningful changes.

- Regular update: [VERSION] Update: short summary, for example [1.0] Update: add the scheduler section to the web panel.
- Bug fix: [FIX - VERSION] Fix: what was fixed, for example [FIX - 1.0] Fix: validate certificates against the shared domain.
- Squash related work into one commit before merging into main.
- VERSION refers to the suite version stored in the VERSION file.
- Commits must be authored by the person who made the change. Do not add unrelated service signatures or tags.

The prototype branch preserves the development history from before version numbering was reset. Do not modify it.

## Reporting issues

Use the repository Issues page for bugs and feature requests. Report security issues only through the process described in docs/SECURITY.md.
