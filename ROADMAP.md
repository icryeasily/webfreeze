# Roadmap

The current release is 0.3.0, an alpha. Before 1.0:

- Validate real-world authorized captures across macOS, Windows and Linux.
- Improve CSS parsing and resource recovery, including complex fonts and open shadow roots.
- Add larger, bounded site collections and independent resource deduplication.
- Improve visual auditing beyond the first viewport and add regression fixtures.
- Evaluate established archive formats and adapters, without bundling unnecessary dependencies.
- Complete dependency licensing and independent security review.

Offline archives remain read-only by design. Backend reconstruction and arbitrary live JavaScript are out of scope.


## 0.4.0
Linked navigation implemented and verified using in-memory Chromium fixtures. Real HTTP capture and direct file opening still require an unrestricted browser test. Next: improve resource fidelity, discovery coverage and supported declarative interactions.
