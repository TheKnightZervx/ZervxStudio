# Zervx Claude Security Lab

A small, offline, educational lab for understanding why client-side subscription flags are not proof of a paid entitlement.

## What it does
- Runs entirely in your browser; no account, API key, network request, or Claude login is used.
- Simulates a toy subscription service and checks server-authoritative entitlement decisions.
- Includes scenarios for a forged local "Pro" flag, mismatched account, expired plan, replayed response, and a valid active subscription.
- Shows a local test report and explains each result.

## What it does NOT do
- It does not connect to Claude or Anthropic.
- It does not unlock Claude Pro/Max, create subscriptions, modify APKs, steal tokens, or test Anthropic's live systems.
- The simulated signing key and service are teaching examples, not production cryptography or a security product.

## Run on Android or desktop
1. Download and extract the `Zervx-Claude-Security-Lab.zip` GitHub Actions artifact.
2. Open `index.html` in a browser. It works offline.
3. Tap **Run all tests** or select an individual scenario.

## Tests
The lab verifies that a client-side flag alone never grants access, and that the simulated service rejects invalid account, expiry, and replay conditions.

## Build
GitHub Actions packages this folder as a ZIP artifact on pushes to the `claude-security-lab` branch and on manual workflow runs. The artifact is temporary and is not a signed Android APK or Windows installer.

## Responsible research
Anthropic's responsible disclosure policy: https://www.anthropic.com/responsible-disclosure-policy

The GitHub Actions artifact is a single ZIP download; extract it once and open `security-lab/index.html`.
