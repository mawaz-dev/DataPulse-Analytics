# Local container demonstration

Install Docker with Linux containers. From the repository root:

```sh
docker build -t datapulse-local .
docker run --rm --name datapulse-demo --read-only --tmpfs /tmp:rw,nosuid,nodev,noexec,size=64m --cap-drop ALL --security-opt no-new-privileges -p 127.0.0.1:8766:8766 datapulse-local
```

Open http://127.0.0.1:8766/ or /research. In a second terminal run
`python scripts/container_smoke.py` with Python 3.12 to reconcile the
HTTP report and research downloads against independently regenerated data.
Stop with Ctrl+C or `docker stop datapulse-demo`.

The container generates 1,200 fictional rows with seed 2026, imports and
audits the warehouse, marks the database read-only and computes the
startup research bundle before serving. No source database, host volume,
credentials or internet access is required at runtime. The image uses
Ubuntu 24.04, Python 3.12 and PHP 8.3 with PDO_SQLite; dependency patch
versions can change when rebuilding. Generation and reporting are
deterministic, not a claim of byte-identical images.

The server binds inside the container network namespace; publish **only**
to 127.0.0.1 as shown. It runs as UID 10001, with read-only root filesystem,
dropped capabilities and ephemeral /tmp. Do not publish to a LAN or the
internet or reuse the PHP development server in production. Container
restart regenerates the same fictional dataset. The local non-container
launcher remains loopback-only.
