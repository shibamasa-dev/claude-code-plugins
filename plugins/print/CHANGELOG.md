# Changelog

Changes to the print plugin. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions are the `version` in plugin.json.

## [0.2.1] - 2026-12-08

### Fixed
- The job ID after printing (and the `To cancel: cancel <job>` line) is read by matching the queue name in `lp`'s output. In other locales `lp` puts a translated prefix right before the queue name with no space, and that prefix used to end up in the ID, so the cancel command did not work

## [0.2.0] - 2026-12-06

### Changed
- Saved printer defaults (`lpoptions -p <printer> -o ...`) are read with `lpoptions -p <printer>` and shown in the preview. Copies and pages per side are sent only when asked (`--copies` now has no default), so a saved default for them applies and the sheet count uses it, marked `(saved default)` when it is more than 1. A key that shows up twice in that output (a quote in the printer's description can make it unreadable) stops print.py instead of being guessed. The plugin's defaults that differ from CUPS's own (black and white, duplex long edge, A4, plain paper) are still always sent, and the preview marks a saved default they replace with `overrides saved KEY=VALUE`
- When the asked duplex setting can't be set, sheets are counted from the printer's `*` default in `lpoptions -l` (saved defaults included), and "Could not set" names it; a printer with no duplex option is still counted one-sided. A saved default equal to what is sent (`sides=two-sided-long-edge` and `Duplex=DuplexNoTumble`) is not reported as overridden
- `--2up` is replaced by `--number-up N` (1, 2, 4, 6, 9 or 16), so 1 page per side can be asked for over a saved default
- `--saved-options-file` reads a saved `lpoptions -p <printer>` output instead of asking CUPS (for tests)

### Security
- `to_pdf.sh` no longer runs scripts or reaches the network: a Content-Security-Policy put first in the page allows only local files, data: URLs and inline styles, an HTML file, or pandoc's HTML for Markdown, that may hold a `<meta http-equiv="refresh">` (which could move the page to another file, outside the policy) is refused with exit code 5, and Chrome sends every request to a closed local port and resolves no host name. The policy goes before anything but ASCII whitespace, so a file starting with a no-break space can't push it into `<body>`, where Chrome ignores it
- Chrome runs on a throwaway `--user-data-dir` inside the work directory, removed on exit (Chrome is stopped first, also on Ctrl-C), so the user's own Chrome profile is never opened. The wait ends once Chrome reports the PDF written
- The Python step runs as `python3 -I -`, so it imports nothing from the current directory or the user's site-packages

### Removed
- The Markdown fallback that rendered with marked from a CDN; without pandoc, Markdown prints as preformatted text

## [0.1.0] - 2026-11-26

### Added
- First release: the `print` skill, with its messages and skill body in English. It prints PDF, images, text, HTML and Markdown through CUPS `lp`, by default in black and white, duplex long edge, A4, plain paper, 1 page per side, with page numbers
- `scripts/print.py` picks the `-o` keys and values from the printer's own `lpoptions -l` (PPD keys such as `ColorModel` / `Duplex` and IPP keys such as `print-color-mode` / `sides`), leaves out what the printer doesn't accept and reports it under "Could not set". `--dry-run` shows pages, sheets, settings and the `lp` command without sending
- `scripts/to_pdf.sh` turns HTML, Markdown and text into PDF with headless Chrome and puts "page / pages" at the bottom center. A PDF without page numbers gets them overlaid with qpdf before printing
- No printer name is stored: the default printer comes from `lpstat -d`
- Each input is converted in its own work directory, so two inputs with the same file name don't overwrite each other, and the work directory is removed when the script ends (`--keep-pdf` keeps it for a look at the converted pages)
