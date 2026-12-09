# 👻 GHOSTLINK
### Privacy-Aware Secure Group Communication System

**GHOSTLINK** is a browser-based secure group communication prototype built to demonstrate Computer Networks concepts through encrypted messaging, WebSocket communication, anonymous visitor interaction, and controlled room access.

It introduces three participant roles — **Nova, Echo, and Phantom** — to demonstrate how verified members and unverified visitors interact within the same communication room while maintaining different access privileges.

---

## ✨ Key Features

- **Encrypted Group Messaging:** Private group messages are encrypted in the browser using AES-256-GCM before being relayed through the server.
- **Real-Time Communication:** Persistent WebSocket connections enable real-time, bidirectional messaging.
- **Verified Member Authentication:** PBKDF2-based key derivation and HMAC challenge-response verification validate knowledge of the shared room secret.
- **Anonymous Visitor Interaction:** Verified members can communicate with unverified visitors through a separate visitor channel without revealing the sender's identity to the visitor.
- **Permission Request System:** Unverified visitors can request access to the group. Verified members can approve or reject requests.
- **Key-Based Access Approval:** Approval alone does not grant membership. The visitor must still provide the correct room secret and pass verification.
- **Roster Privacy:** Unverified visitors cannot view the identities of verified group members.
- **Ciphertext Visibility:** Visitors receive private group packets as encrypted data instead of readable messages.
- **Message History:** Encrypted message packets are retained temporarily and replayed to joining participants.

---

## 🧩 How GHOSTLINK Works

GHOSTLINK demonstrates three different participant roles:

| Role | Description |
|---|---|
| **Nova** | Creates the communication room and becomes a verified member. |
| **Echo** | Joins using the correct room secret and becomes a verified member. |
| **Phantom** | Joins without the correct secret and remains an unverified visitor. |

### Visitor Access Workflow

1. Phantom joins a room using an incorrect room secret.
2. Phantom is classified as an unverified visitor.
3. Phantom can see encrypted group packets but cannot access the member roster or read private messages.
4. Phantom sends a permission request through the Visitor Line.
5. Verified members receive the request and can approve or reject it.
6. If approved, Phantom is prompted to enter the correct room secret.
7. The server verifies the visitor through an HMAC challenge-response process.
8. Only after successful verification is Phantom promoted to a verified member.

**Important:** Approval does not automatically grant access. Correct-key verification is still required.

---

## 🛠️ Technologies Used

| Technology | Purpose |
|---|---|
| Python | Backend implementation |
| FastAPI | WebSocket server and communication handling |
| Uvicorn | ASGI server |
| HTML5 | Frontend structure |
| CSS3 | Interface styling |
| JavaScript | Client-side logic and communication |
| Web Crypto API | Browser-side cryptographic operations |
| AES-256-GCM | Message encryption |
| PBKDF2 | Shared-secret key derivation |
| HMAC-SHA256 | Challenge-response verification |
| Cloudflare Tunnel | Optional public HTTPS access |

---

## 🏗️ System Architecture

```text
       NOVA                 ECHO
   (Verified Member)   (Verified Member)
          \                 /
           \               /
            \             /
          ┌───────────────────┐
          │   FASTAPI SERVER  │
          │   WebSocket Relay│
          └───────────────────┘
                    |
                    |
                PHANTOM
             (Unverified Visitor)
                    |
          Permission Request
                    |
          Approval / Rejection
                    |
          Correct-Key Verification
                    |
          Verified Member Promotion
```

### Project Structure

```text
GHOSTLINK/
│
├── ghostlink/
│   ├── server.py
│   └── web/
│       ├── index.html
│       └── assets/
│           ├── app.js
│           └── style.css
│
├── tests/
│   └── test_integration.py
│
├── docs/
│   └── CN_CONCEPTS.md
│
├── requirements.txt
├── run.py
├── PROJECT_STATUS.md
└── README.md
```

---

## 🚀 Getting Started

### Prerequisites

- Windows 10/11
- Python 3.10 or later
- Internet connection for installing dependencies
- Cloudflare `cloudflared` for optional public HTTPS access

### 1. Clone the Repository

```bash
git clone https://github.com/Bhargav301205/ghost_link.git
cd ghost_link
```

### 2. Create a Virtual Environment

```powershell
py -3 -m venv .venv
```

### 3. Activate the Environment

```powershell
.\.venv\Scripts\Activate.ps1
```

### 4. Install Dependencies

```bash
pip install -r requirements.txt
```

### 5. Start GHOSTLINK

```bash
python run.py
```

The application starts the FastAPI server on:

```text
http://localhost:8765
```

The launcher also attempts to start a Cloudflare Quick Tunnel if `cloudflared` is available.

For remote devices, copy the actual HTTPS URL printed in the terminal and share it with participants. Keep the terminal open while demonstrating.

If Cloudflare tunnel creation fails, the local server can still work. Quick Tunnels may be temporarily rate-limited.

---

## 🎮 Demonstration Guide

For the best demonstration, use three devices.

**Device 1 — Nova**
- Open the application.
- Enter an alias, room ID and shared secret.
- Select Create Room.

**Device 2 — Echo**
- Open the same application URL.
- Enter a different alias.
- Use the same room ID and correct secret.
- Select Join Room.

**Device 3 — Phantom**
- Open the same application URL.
- Enter another alias and the same room ID.
- Enter an incorrect secret.
- Join as an unverified visitor.

Now demonstrate:

1. Send messages between Nova and Echo.
2. Observe the encrypted packets received by Phantom.
3. Send an anonymous message through the Visitor Line.
4. Request access as Phantom.
5. Approve or reject the request as a verified member.
6. After approval, enter the correct room secret.
7. Observe Phantom becoming a verified member with access to the roster and readable group messages.

---

## 🌐 Computer Networks Concepts Demonstrated

GHOSTLINK connects practical implementation with the following concepts:

- Client–Server Architecture
- TCP/IP Communication
- Port Addressing
- WebSocket Full-Duplex Communication
- Real-Time Data Transmission
- Concurrent Client Handling
- Message Routing and Broadcasting
- Authentication and Access Control
- Encryption and Decryption
- Challenge-Response Authentication
- Network Tunnelling

For additional explanations and viva preparation, see [`docs/CN_CONCEPTS.md`](docs/CN_CONCEPTS.md).

---

## 🧪 Testing

Run the integration tests using:

```bash
python -m pytest -q
```

The tests cover WebSocket communication, member synchronization, visitor restrictions, anonymous visitor messages, and the permission-request and key-verification workflow.

---

## 🔐 Security Notes and Limitations

GHOSTLINK is an **educational prototype**, not a production-audited secure messaging application.

- The shared room secret is not transmitted directly to the server.
- Private message content is encrypted in the browser before relay.
- The relay can still observe metadata such as aliases, room identifiers, IP/network information and message timing.
- Visitor Line messages are visible to the relay; the channel is not end-to-end encrypted.
- Room state and message history are stored in memory and disappear when the server stops.
- Use a long, random shared secret for demonstrations.
- Use HTTPS when accessing the application remotely.

---

## 🎯 Project Objective

The objective of GHOSTLINK is to make Computer Networks concepts easier to understand through a practical, multi-device communication system that demonstrates encryption, authentication, real-time communication, access control and privacy-aware interaction.

**Built as a Computer Networks academic project.**

---

## 👨‍💻 Author

**Bhargav P**

GitHub: [@Bhargav301205](https://github.com/Bhargav301205)

Project: [GHOSTLINK](https://github.com/Bhargav301205/ghost_link)
