# GHOSTLINK — Clean Rebuild

A browser-based Computer Networks demonstration with a Python WebSocket relay, browser-side AES-GCM encryption, authenticated members, and restricted unverified visitors.

## Requirements
- Windows 10/11
- Python 3.10+
- Cloudflare `cloudflared` installed for public HTTPS access (optional for localhost testing)

## One-time setup (PowerShell, project root)
```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## Every demonstration
```powershell
python run.py
```
The launcher starts Uvicorn on port 8765 and, if it finds `cloudflared` on PATH or at `C:\\Program Files (x86)\\cloudflared\\cloudflared.exe`, starts a Quick Tunnel. Copy the complete `https://....trycloudflare.com` URL printed in the terminal and share it with participants. Keep the terminal open.

If Cloudflare is not installed, open `http://localhost:8765` on the host laptop. For phones, use HTTPS; ordinary LAN HTTP may not permit Web Crypto.

## Demo flow
1. On Nova's device, open the HTTPS URL, enter alias `Nova`, room `GHOST-01`, a strong shared secret, and choose **Create room**.
2. On Echo's device, open the same URL, enter alias `Echo`, the same room and same secret, and choose **Join room**.
3. Both devices should show Nova and Echo in the verified roster. Send messages in both directions.
4. On Phantom's device, use alias `Phantom`, same room, and a deliberately incorrect secret. Phantom should appear under Unverified Visitors and receive private packets as ciphertext.
5. Verified members can send a visitor-line message. Visitors see it as “A group member”.
6. An unverified visitor can use the Visitor line to send a permission request. Verified members receive the request and can approve or reject it.
7. Approval does not grant membership by itself. The visitor must enter the correct room secret and pass the same HMAC challenge-response verification. Only then are they promoted to verified member and shown the roster/decrypted group messages.
8. While pending or rejected, the visitor roster remains hidden and private group packets remain ciphertext. Visitors cannot send private group messages.

## Automated integration tests
```powershell
python -m pytest -q
```
The tests cover member roster synchronization, two-way relay delivery, wrong-secret visitor admission, visitor restrictions, anonymous visitor messages, and the permission-request/approval/key-verification flow.

## Architecture
- `ghostlink/server.py` — room state, WebSocket protocol, authentication, presence, routing and history.
- `ghostlink/web/index.html` — UI.
- `ghostlink/web/assets/app.js` — browser Web Crypto and WebSocket client.
- `ghostlink/web/assets/style.css` — responsive interface.
- `tests/test_integration.py` — multi-client integration tests.
- `docs/CN_CONCEPTS.md` — CN viva notes and security boundaries.

## Important
This is an educational prototype. The relay can see metadata and visitor-channel content. It is not a production-audited messenger. The room state is in memory and is lost when the server stops.
