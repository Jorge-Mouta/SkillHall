# Seeded Defect: Zip Slip Installer Without Dual-Hash Verification

The download installer extracts zip entries using `extractall` with no
destination containment check (allowing `../` traversal) and skips dual-hash
SHA-256 verification of the archive and manifest.
