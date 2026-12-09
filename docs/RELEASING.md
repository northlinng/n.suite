# Release Process

Releases are published manually by the repository owner after verifying that the documentation and contents of main are ready. Releases are not created automatically.

## Suite version

- The suite version is stored in VERSION using the X.Y format (for example, 1.0).
- Every package uses the suite version as __version__. Each application has its own __build__ number. The relationship is checked by n.core/tests/test_suite.py.
- Release tags use vX.Y (vX.Y.Z is also accepted) and must match VERSION. For version 1.0, use the v1.0 tag.

## Automation

The release workflow (.github/workflows/release.yml) is started manually with workflow_dispatch, accepts a tag input and runs only on main.

It:

1. Validates the tag format and checks it against VERSION.
2. Runs tools/run_tests.sh.
3. Runs python3 -B tools/build_release.py "$TAG" dist.
4. Creates a GitHub release with gh release create, attaches files from dist and generates release notes.

The tools/build_release.py script creates these files in dist:

| File | Contents |
|---|---|
| n.suite-<tag>.tar.gz | Archive of HEAD, created with git archive |
| n.suite-<tag>.tar.gz.sha256 | Archive checksum |
| manifest.json | Tag, archive name, SHA-256, suite_version and every component version in machine-readable 1.0+N format |

By default, nsuite update uses the latest GitHub release tag.

## Pre-release checklist

1. main contains the intended release and the working tree is clean.
2. The tests CI workflow passed on the latest main commit.
3. Run tools/run_tests.sh locally and run python3 -B -m unittest discover -s tests in each application directory.
4. VERSION, __version__ and __build__ values are current.
5. The root and application CHANGELOG.md files contain the release section; replace any unreleased marker with the release date.
6. README.md, docs/ and ROADMAP.md describe the actual behavior.
7. Run python3 -B tools/noemoji.py and confirm that no prohibited symbols are found.
8. Repository URLs in get.sh, install.sh and documentation point to northlinng/n.suite.
9. Test installation on a clean server: get.sh, nsuite setup, nsuite status and nsuite update.

## Publishing

1. Complete the checklist.
2. Open GitHub Actions, select the release workflow, choose Run workflow and enter a tag such as v1.0.
3. After the workflow finishes, verify the published files and checksum.
4. Test nsuite update on a test server.

## Fixes after a release

Group fixes into one commit titled [FIX - VERSION] Fix: short description and include them in the next release. See CONTRIBUTING.md for commit conventions.
