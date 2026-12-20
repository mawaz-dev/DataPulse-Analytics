# Audited source distribution

The final project milestone delivers an audited source archive (ZIP) and
a machine-readable SHA-256 summary via the DataPulse tests workflow.
For a completed run on the main branch, open **Actions → DataPulse tests**
and download the `datapulse-audited-source` artifact while it is retained.
The outer Actions download contains the exact source ZIP and JSON summary.

To independently recreate and verify, check out the trusted commit
recorded by the workflow and run with Git and Python 3.12:

```sh
mkdir -p artifacts
python scripts/source_release.py build artifacts/datapulse-source.zip --ref HEAD
python scripts/source_release.py verify artifacts/datapulse-source.zip --ref HEAD
```

Use a new output filename when a ZIP already exists. For a downloaded ZIP,
pass its path to the verify command and use the exact trusted commit SHA
as `--ref`. Verification regenerates the canonical ZIP directly from Git
objects and compares all bytes. It does not extract untrusted entries.
The embedded SOURCE-MANIFEST.json lists source commit, each included
path, Git mode, byte length and SHA-256. The outer summary records the
ZIP SHA-256. The archive uses fixed timestamps, sorted paths and
uncompressed entries; modified working trees and untracked files do not
affect it. Unsupported paths, symlinks, submodules and oversized source
are rejected. This is integrity/replay evidence, not a cryptographic
signature or proof of publisher identity.

## Run from the released source

Extract a **verified** archive into a fresh directory. Then:

```sh
python -m unittest discover -s tests -v
python -m datapulse verify data/example
python -m datapulse import-db data/example --database artifacts/demo.sqlite
python -m datapulse report-bundle artifacts/demo.sqlite artifacts/bundle
python -m datapulse verify-bundle artifacts/demo.sqlite artifacts/bundle
```

The release-verifier itself requires a Git checkout of the trusted commit;
the extracted archive alone is not a Git repository. For the web dashboard
use the local PHP launcher or [container guide](container.md).
For the reproducible report and verified real media see the README.
All data and findings are fictional. The PHP development server and
container are local demonstrations, not production deployments.
