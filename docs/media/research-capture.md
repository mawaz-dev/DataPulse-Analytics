# Actual research dashboard captures

These images and recording originate from Chromium running the real PHP
application against 1,200 fictional transaction lines (seed 2026).
They are not generated mockups.

- [Passing browser workflow, Patch 11](https://github.com/mawaz-dev/DataPulse-Analytics/actions/runs/50574175671)
- Artifact ID 17345425685; SHA-256 of downloaded ZIP:
  `98c2d19715cafcaa100f11b51dca2d64da71a823077c612bb4ea6821479080d7`.
- `research.jpg`: desktop forecast chart with linear trend selected.
- `research-anomalies.jpg`: step-two backtest and warmup/deviation evidence.
- `research-mobile.jpg`: 390px responsive research page, full-height.
- `research-walkthrough.mp4`: actual 8.12-second browser recording covering
  overview, drill-down and research controls, converted from the original
  WebM to H.264/MP4, 960x662. Decode and image dimensions were verified.

These captures predate the Patch 12 download controls. Run
`python scripts/dashboard_walkthrough.py` to reproduce the current
application and verify the exported analysis bundle.
