# CLI Help Style

This document defines the visual contract for the `jportal` help pages. It is
intentionally based on the Rich/Typer help layout used by Jarvis-Lit and
Jarvis-HEP-v2, so help output remains recognizable across Jarvis command-line
tools.

## Scope

The contract applies to:

- `jportal -h` and `jportal --help`
- `jportal man -h` and `jportal man --help`
- the same pages when rendered through `Jarvis2 portal ...`

It controls presentation only. File execution, manual lookup, accepted
arguments, exit codes, and version output remain unchanged.

## Width model

The renderer obtains the terminal width with
`shutil.get_terminal_size().columns` and clamps it to a minimum of 80:

```text
terminal_width = max(80, shutil.get_terminal_size().columns)
```

The Rich `Console` and every outer `Panel` use that exact `terminal_width`.
Therefore, all panels on one help page have the same outer width, including
the Usage, Commands/Arguments, and Options panels. There is no hard maximum;
on a wider terminal the panels expand to the terminal width.

The visible outer border occupies exactly `terminal_width` terminal cells,
including the left border, right border, and panel interior. Rich is
responsible for display-cell width when styled text or wide Unicode text is
introduced.

## Panel geometry

Every panel uses the following geometry:

| Property | Value |
|---|---|
| Border | Rich rounded box (`Panel` default box) |
| Border style | `dim` |
| Title alignment | `left` |
| Title style | `bold magenta` |
| Outer width | `terminal_width` |
| Panel content padding | Rich `Panel` default: one cell left/right, zero cells top/bottom |

The Usage panel contains a styled text block. The Commands/Arguments and
Options panels contain a borderless Rich `Table` inside the rounded panel.
The table is configured as follows:

| Table property | Value |
|---|---|
| Header | Hidden (`show_header=False`) |
| Expansion | Full panel content width (`expand=True`) |
| Internal table box | None (`box=None`) |
| Edge padding | Disabled (`pad_edge=False`) |
| Cell padding | `(top/bottom=0, left/right=1)` |
| Description overflow | Fold/wrap (`overflow="fold"`) |

`pad_edge=False` is significant: it prevents an additional leading cell
before the first column. This keeps the first visible command or option
character at the same horizontal position as Jarvis-Lit and Jarvis-HEP-v2.

## Fixed columns

The two label columns are fixed in every Commands/Arguments and Options
panel:

| Column | Width | Alignment | Style |
|---|---:|---|---|
| Primary command/parameter name | 24 cells | Left, no wrap | `bold cyan` |
| Short option/alias | 6 cells | Left, no wrap | `bold cyan` |
| Description | Remaining ratio (`ratio=1`) | Left | Default text |

The primary column is called the command column in the Commands panel and the
parameter column in the Arguments panel, but its width is always 24. The
description column is not fixed: its width is the remaining panel width after
the fixed columns, cell padding, and Rich border/content padding have been
accounted for.

The `man` help page uses the primary column for `FORMAT`. Its type-like
argument label uses `bold yellow`; the Options panel keeps the normal
`bold cyan` option styling. Root Commands use `bold cyan` for `file` and
`man`.

## Usage panel

The Usage label uses `yellow`. The invocation lines use `bold yellow`.

Root help lists the existing invocation forms as separate lines:

```text
Usage:
jportal file
jportal man
jportal -h
jportal -v
```

The program name is injected through `prog`, so the same layout renders:

```text
Usage:
Jarvis2 portal file
Jarvis2 portal man
Jarvis2 portal -h
Jarvis2 portal -v
```

The manual-command help uses the existing format terminology:

```text
Usage:
jportal man [FORMAT]
```

`FORMAT` is the only named argument introduced by the help page. The layout
must not replace Portal's established `file` and `man` terminology with
ambiguous names such as `target` or `topic`.

## Content layout

Root help has five panels in this order:

1. `Jarvis-Portal` / `Usage`
2. `Commands`: `file`, `man`
3. `Input formats`: supported input formats and one-line descriptions
4. `Output formats`: supported output formats and one-line descriptions
5. `Options`: `--help`/`-h`, `--version`/`-v`

`jportal man -h` has three panels in this order:

1. `Manual command` / `Usage`
2. `Arguments`: `FORMAT`
3. `Options`: `--help`/`-h`

### Format panels

The Input formats and Output formats panels are separate two-column views.
The first column uses the same fixed 24-cell primary column as Commands and
the second column uses the same remaining-width description column; the alias
column is intentionally blank for these rows. Format names and direction
membership come from the active registry, so standalone `jportal` shows the
V1 surface while `Jarvis2 portal` shows the V2 surface. Descriptions are
short CLI-owned labels keyed by format name; an installed unknown entry-point
format falls back to `registered Jarvis-Portal IO format`.

## Manual pages

`jportal man` uses the same rounded-panel renderer as `-h`:

1. `Jarvis-Portal manual`: supported input/output summary
2. `Input formats`: format names and one-line descriptions
3. `Output formats`: format names and one-line descriptions
4. `Format manuals`: available manual names and one-line descriptions
5. `Usage`: the existing `file`, `man`, `-h`, and `-v` forms

Each format topic is a card page, rather than a single framed text block. It
uses first-level `Input` and `Output` sections, rendered as full-width dim
rules with bold-magenta headings. Cards within a section are subsections. The
card sequence is:

1. `<FORMAT> format manual`: one-line capability summary
2. `Input` section (input-capable formats only):
   - `Observables`: the Python dictionary of values used by input
   expressions and operations (input-capable formats that declare values only)
   - `YAML card`: a directly usable input format-spec example
     that lists every supported action as a visible `actions` entry; Notes must
     state any action-order or terminal-action behavior
   - `File slice · <path>`: the file state **Before execution** and
     **After execution**
   - `Notes`: input-specific constraints and guidance
3. `Output` section (output-capable formats only):
   - `YAML card`: a directly usable output format-spec example
   - `File slice · <path>`: a representative on-disk file slice; formats with
     multiple outputs render one card per file
   - `Output observables`: one Python dictionary that combines every value
     read by the output entries
   - `Notes`: output-specific constraints and guidance

Each Input / Output section heading is preceded by one blank line.

The card content is declarative package data under
`src/jarvis_portal/manual_cards/`; there is one YAML resource per format.
`cli.py` loads these resources through `importlib.resources` and owns only the
shared Rich rendering, so example content can be updated without changing CLI
control flow.

The Text adapter is input-only, so it intentionally has no output card.
xSLHA is output-only, so it intentionally has no input transition card. Each
card uses the same `terminal_width`, `dim` rounded border, left-aligned
`bold magenta` title, and Panel padding as the help pages. YAML and file
slices use Rich syntax rendering; the surrounding card geometry remains
stable when syntax coloring is disabled for captured output.

Interactive YAML cards replace leading indentation spaces with dim `·` markers
of the same width. They make nesting visible without changing the actual YAML
shape; non-interactive output retains ordinary spaces for machine-friendly
capture and regression tests.

Descriptions must stay short enough to preserve useful alignment on an 80
column terminal. Rich folds a description if it exceeds the remaining width;
the fixed primary and alias columns must not be allowed to wrap.

## Terminal color behavior

The renderer uses `force_terminal=sys.stdout.isatty()` and enables the
standard Rich color system only for a TTY. Interactive terminals therefore
receive the configured title, Usage, type, and option colors. Captured or
redirected output remains readable plain text while retaining the rounded
Unicode panel geometry.

## Jarvis2 forwarding contract

Jarvis-HEP-v2 must not duplicate or reinterpret this layout. Its existing
`dispatch_portal` path calls `jarvis_portal.cli.main` and injects only:

- the V2 registry factory; and
- `prog="Jarvis2 portal"`.

Consequently, `Jarvis2 portal -h` and `jportal -h` must have identical panel
geometry, column widths, styles, and row descriptions. Only the program name
in Usage and command examples may differ.

## Regression requirements

Changes to this contract must keep tests covering:

- `jportal -h`
- `jportal man -h`
- `jportal -v`
- equal outer widths for all rendered panels
- fixed primary and alias columns

When changing a width or padding value, compare a real wide-terminal render
and a captured non-TTY render. The expected result is that panel borders stay
equal in width and the first characters in the fixed columns stay aligned.
