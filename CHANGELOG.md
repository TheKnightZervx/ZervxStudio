# Changelog

## 6.1.0
- Fixed filename/import mismatch by making `ZervxStudio.py` the canonical entry point and keeping lowercase and legacy launchers.
- Added `/doctor` installation self-check.
- Added passive HTTPS security-header review with `/webcheck`.
- Added loopback-only common-port diagnostics with `/ports`.
- Added local SHA-256 file integrity command `/sha256` (100 MiB cap).
- Expanded regression tests and updated all version documentation.
