# Changelog

## 0.4.0 — Linked website

- Reconnect captured same-origin pages inside a single HTML, including linked logos and project cards.
- Add fragment navigation, browser history, redirect aliases and a navigation coverage report.
- Make linked website mode the default (12 pages, maximum 24).
- Preview the entire archive and prevent the provenance banner from intercepting clicks.
- Keep site scripts and active forms disabled; use a fixed, CSP-hash-pinned local bridge.
- Add regression tests for navigation, unsafe links, sandboxed preview and downloaded files.


## 0.3.0

- Added bounded same-origin collections in a single offline HTML reader.
- Added deep capture for compatible canvas images and dynamic styles, and extended lazy scrolling.
- Added ZIP export, CLI, capture SHA-256 and report download without requiring a visual audit.
- Added capture budgets, redirect resource aliases and CSS serialization hardening.
- Added Windows launcher and cross-platform CI configuration.
- Added collection, HTTP contract, CLI and browser tests.

## 0.2.0

- Added viewport screenshots, pixel comparison, difference overlay and JSON metrics.

## 0.1.0

- Initial local studio, static HTML capture, resource embedding and isolated preview.
