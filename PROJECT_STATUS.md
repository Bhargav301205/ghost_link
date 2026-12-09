# Project status

This version preserves the existing GHOSTLINK interface, role model, encrypted group channel, visitor line, and roster privacy.

## Added: visitor permission request
- Unverified visitors can send a permission request through the existing Visitor line.
- The request is delivered only to verified members, who can approve or reject it.
- Approval sends a one-time challenge; it does not grant membership.
- The visitor must enter the correct room secret and complete HMAC challenge-response verification.
- Only after successful verification is the visitor promoted to a verified member and given the verified roster and decrypted-message capability.
- Pending/rejected visitors continue to see ciphertext only and no member roster.

## Validation
- Python source syntax and browser JavaScript syntax were checked.
- The integration test suite includes a new approval-flow test. Running TestClient WebSocket integration tests in the current build environment timed out, including a pre-existing baseline test; therefore the full suite is not marked as passed.
- Before demonstration, run `python -m pytest -q` on the Windows project environment and test the three-device flow.
