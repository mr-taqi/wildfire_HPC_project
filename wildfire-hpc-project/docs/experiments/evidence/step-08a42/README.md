# Step 08A.4.2 evidence

Original and corrected executable logs and manifests are preserved separately. The full manifests reference the original workspace layouts, including binary arrays. The eight original arrays are retained locally under `results/geospatial/step-08a42/`; the corrected runs reproduced all eight SHA-256 hashes, so a duplicate binary copy is not committed. The corrected arrays also remain in the ignored closure build workspace.

The `archive.sha256` manifest covers the compact tracked archive. The original and revalidated `SHA256SUMS` manifests are provenance records; their binary entries can be checked against the retained results directory.
