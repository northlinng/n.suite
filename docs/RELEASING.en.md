# Releasing

The repository owner creates releases manually after verifying that the documentation and contents of `main` are ready for publication. Releases are not created automatically.

## Suite version

- The suite version is stored in `VERSION` in `X.Y` format (for example, `1.0`).
- Every package uses the same `__version__`; each application maintains its own `__build__`. The relationship is checked by `n.core/tests/test_suite.py`.
- Release tags use `vX.Y` (or `vX.Y.Z`) and must match `VERSION`. For suite version `1.0`, use tag `v1.0`.

## Automation

The `release` workflow (`.github/workflows/release.yml`) is started manually with `workflow_dispatch`, using the `tag` input, and runs only on `main`:

1. Validates the tag format and checks it against `VERSION`.
2. Runs `tools/run_tests.sh`.
3. Runs `python3 -B tools/build_release.py "$TAG" dist`.
4. Creates a GitHub release with `gh release create`, attaches the files from `dist` and generates release notes.

The `tools/build_release.py` script creates:

| File | Contents |
|---|---|
| `n.suite-<tag>.tar.gz` | Archive of the `HEAD` state (`git archive`) |
| `n.suite-<tag>.tar.gz.sha256` | Archive checksum |
| `manifest.json` | Tag, archive name, SHA-256, `suite_version` and component versions in machine-readable `1.0+N` format |

By default, `nsuite update` uses the latest GitHub release tag.

## Pre-release checklist

1. `main` contains the intended release and the working tree is clean.
2. The latest `tests` CI run for `main` has passed.
3. Run `tools/run_tests.sh` locally and execute `python3 -B -m unittest discover -s tests` in every application directory.
4. Verify `VERSION`, `__version__` and `__build__` values in the packages.
5. The root and application `CHANGELOG.md` files contain the release section; replace any unreleased status with the release date.
6. `README.md`, `README.ru.md`, `docs/` and `ROADMAP.md` describe the actual behavior.
7. `python3 -B tools/noemoji.py` reports no prohibited symbols.
8. Repository URLs in `get.sh`, `install.sh` and documentation point to `northlinng/n.suite`.
9. Test installation on a clean server: `get.sh`, `nsuite setup`, `nsuite status` and `nsuite update`.

## Release procedure

1. Confirm that the checklist is complete.
2. In GitHub, open Actions, select the `release` workflow, choose **Run workflow** and enter a tag (for example, `v1.0`).
3. After the workflow finishes, verify the published files and checksum.
4. Test `nsuite update` on a test server.

## Post-release fixes

Group post-release fixes into one commit with a header in the format `[FIX - VERSION] Fix: description`. They are included in the next release. Commit conventions are documented in `CONTRIBUTING.md`.
