# Security

Webfreeze is intended for local use by a single operator against authorized public content. It is not a hardened public crawling service.

## Controls

- Loopback binding, host/origin validation and a per-process request token.
- Fresh Chromium contexts without existing browser credentials; service workers and downloads disabled.
- Public-address checks, GET/HEAD-only browser requests, bounded capture and no deliberate authentication or access-control bypass.
- Read-only exports: original scripts, external frames, active forms and external link destinations removed; a hash-pinned local navigation controller and bridge are the only scripts in collections; restrictive Content Security Policy.
- Sandboxed previews and collection frames with scripts permitted only by hash-based CSP; no same-origin access, popups or form submission permissions. Navigation messages are restricted to the active frame and indexed local routes. No automatic publication.

## Known gaps

DNS checks do not pin resolved IPs. DNS rebinding, redirect handling, browser or parser vulnerabilities, oversized responses and browser-level resource exhaustion remain risks. The crawler's path filtering is heuristic; it cannot guarantee that a GET request is free of side effects. Captures may retain visible personal information and embedded data. URL strings in reports can include query parameters. Inspect output before sharing. Run as a normal user, keep Chromium and dependencies updated, and archive only trusted, authorized content. Do not expose this service publicly. No independent security audit has been performed.

Report vulnerabilities privately to the repository maintainer once contact details are available; avoid including captured personal information or credentials in public issues.
