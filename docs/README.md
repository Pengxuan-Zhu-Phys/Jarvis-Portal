# Jarvis-Portal Documentation

This directory contains the developer documentation for Jarvis-Portal.

Jarvis-Portal is the IO adapter and registry package used by the Jarvis ecosystem. Its documentation is organized around the practical work needed to maintain the package: local development, adapter design, testing, architecture, and release preparation.

## Layout

- [Development](development/DEVELOPMENT.md): local setup, core deps, V1/V2 surfaces, test commands, and build commands.
- [CLI](development/CLI.md): direct `jportal file`, `jportal man`, `-h`, and `-v` behavior and boundaries.
- [Architecture](design/ARCHITECTURE.md): package goals, ownership boundary with Jarvis-HEP, V1/V2 product surfaces, registry design, context objects, adapters, built-ins, and non-goals.
- [CLI Help Style](design/CLI_HELP_STYLE.md): Rich panel geometry, fixed column widths, colors, padding, and Jarvis2 forwarding contract.
- [Adapter Authoring](development/ADAPTER_AUTHORING.md): how to implement and register new format adapters on V1/V2 surfaces.
- [Format Catalog](development/FORMAT_CATALOG.md): per-format example directory structure, surface exposure, and Jarvis-HEP YAML alignment rules.
- [JSON Format Usage](development/JSON_FORMAT.md): Jarvis-HEP-compatible JSON input/output file-spec usage.
- [Table Formats Usage](development/TABLE_FORMATS.md): CSV, TSV, and DAT input/output file-spec usage.
- [Wolfram Format Usage](development/WOLFRAM_FORMAT.md): Wolfram Language Association input/output file-spec usage.
- [Improvements](development/IMPROVEMENTS.md): known improvement backlog for adapters and serialization.
- [Testing](development/TESTING.md): test layout, V1/V2 coverage notes, required adapter coverage, async test style, and CI expectations.
- [Release](release/RELEASE.md): version bump, build, GitHub release, PyPI Trusted Publishing, manual settings, and post-release checks.

For a short overview and install commands, start with the repository [README](../README.md).
