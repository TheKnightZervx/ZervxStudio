# Release readiness

This checklist is the source of truth for deciding whether a build may be called ready.
A green CI run is necessary, but it is not a production-release approval.

## Current verified build

- Latest checked commit: `9c296ca9e139e38f68af48429149dfaf15af1065`
- GitHub Actions run: [Windows CI #251](https://github.com/TheKnightZervx/ZervxStudio/actions/runs/52836104350)
- Python 3.11 tests: passed
- Python 3.12 tests: passed
- Speech-recognition integration check: passed
- Windows portable build: passed
- Windows installer install/launch/uninstall smoke test: passed
- All four CI jobs passed: Python 3.11, Python 3.12, speech-recognition integration, and Windows portable build/installer smoke test. The segment-seek regression test also passed in the Python 3.11 and 3.12 suites.
- Portable and installer artifacts were produced for this run. They are temporary CI artifacts, not a public release (14-day retention).

## Product blockers — do not mark release-ready

- [ ] In-app audio playback with reliable audio/video synchronization (implemented and tested with a stand-in device; needs a listening test on real Windows hardware).
- [x] Timeline-aware video preview: split, trim, move, reorder and playhead position are reflected in the video-only preview; automated coverage added for segment seek order and frame bounds.
- [ ] Full multitrack audio/video composition and synchronization behavior documented and tested, or clearly scoped out of the first release.
- [ ] YouTube OAuth and upload verified by the channel owner against a real account. Never commit OAuth client secrets or tokens.
- [ ] Confirm upload progress, cancellation, retry/recovery behavior and duplicate-upload safeguards with real-world testing.
- [ ] Verify FFmpeg/FFprobe setup and first-run guidance on a clean Windows machine.

## Windows release gates

- [ ] Build a fresh installer from the exact release tag.
- [ ] Install, launch, edit, export, uninstall and reinstall on a clean Windows 10/11 machine.
- [ ] Verify the installer and portable package contents; scan both and publish SHA-256 checksums.
- [ ] Decide how to handle unsigned-installer SmartScreen warnings. Do not claim the app is signed unless a valid signing certificate is used.
- [ ] Verify app version, publisher metadata, icon, license notices and bundled third-party notices.
- [ ] Verify backup/recovery behavior for projects and local credentials.
- [ ] Publish privacy policy, terms, support/bug-report instructions and clear system requirements.
- [ ] Publish release notes, screenshots and a short demo.
- [ ] Publish only through GitHub Releases initially. A website download page or Microsoft Store can follow after ownership, hosting and store requirements are ready.

## Cost and account safety

- No paid API, domain, certificate, hosting, or subscription service may be enabled without explicit owner approval.
- Do not collect payment until a supported provider, server-side entitlement checks, refund/support process and regional eligibility are verified.
- Do not ask the owner to paste passwords, OAuth secrets, refresh tokens or private credentials into chat or commit them to the repository.
- Clearly label preview-only features; never present subscription screens as active checkout.

## Release decision

The project remains a development/test build until every required product and Windows release gate above is either completed or explicitly removed from the first-release scope with matching user-facing documentation. Passing CI alone does not change this decision.
