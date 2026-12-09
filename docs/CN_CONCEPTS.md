# GHOSTLINK — Computer Networks Concepts

## Implemented concepts
- **Client–server architecture:** one Python ASGI server is authoritative for rooms, membership, routing and history.
- **TCP/IP and port addressing:** Uvicorn listens on TCP port 8765; Cloudflare Tunnel can expose it over HTTPS.
- **WebSocket full-duplex communication:** clients keep a persistent connection for simultaneous server/client events.
- **Concurrency:** FastAPI/ASGI handles multiple active WebSocket connections; per-peer send locks serialize writes.
- **Application protocol and framing:** JSON event envelopes (`create`, `join`, `challenge`, `welcome`, `roster`, `private`, `visitor_message`, `ping`).
- **Authentication:** PBKDF2-HMAC-SHA256 derives a verifier from the shared secret and room salt; HMAC challenge-response checks knowledge of the secret without sending it.
- **Confidentiality and integrity:** AES-256-GCM encrypts private message content in the browser. The relay stores and forwards ciphertext packets.
- **Presence:** WebSocket connect/disconnect events update the central roster; periodic ping events keep connections active.
- **Broadcast routing:** the relay forwards private ciphertext to every room participant, including unverified visitors.
- **History:** the relay stores a bounded list of opaque encrypted packets and replays them to joining peers.

## Security boundaries and limitations
- The shared secret is not sent to the server, but a weak secret is vulnerable to offline guessing if the verifier database is exposed. Use a long random demo secret.
- The relay sees aliases, room codes, IP/network metadata, timing and visitor-channel text. The visitor channel is anonymous to visitors, not confidential from the relay.
- Browser-to-relay transport should use the HTTPS Cloudflare URL for remote devices. Localhost is a secure context for development. Plain HTTP on a phone's LAN origin may block Web Crypto.
- This is an educational demonstration, not a production-audited secure messenger. Room state/history are in memory and disappear when the server stops.
- The wrong-secret visitor flow intentionally treats any failed proof as an unverified visitor. It does not reveal whether a guessed secret was almost correct.
