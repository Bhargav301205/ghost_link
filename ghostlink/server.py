from __future__ import annotations
import asyncio, base64, hashlib, hmac, json, secrets, time, uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

WEB = Path(__file__).parent / "web"
app = FastAPI(title="GHOSTLINK")
app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")

@dataclass(eq=False)
class Peer:
    ws: WebSocket
    alias: str
    role: str
    peer_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    send_lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    last_seen: float = field(default_factory=time.time)
    request_pending: bool = False
    approval_nonce: str | None = None

@dataclass
class Room:
    code: str
    salt: str
    verifier: str
    members: dict[str, Peer] = field(default_factory=dict)
    visitors: dict[str, Peer] = field(default_factory=dict)
    history: list[dict[str, Any]] = field(default_factory=list)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)

class Hub:
    def __init__(self):
        self.rooms: dict[str, Room] = {}
        self.lock = asyncio.Lock()

    async def send(self, peer: Peer, event: dict):
        async with peer.send_lock:
            await peer.ws.send_json(event)

    async def broadcast(self, room: Room, event: dict, include_visitors=True):
        peers = list(room.members.values())
        if include_visitors:
            peers += list(room.visitors.values())
        await asyncio.gather(*(self.send(p, event) for p in peers), return_exceptions=True)

    async def roster(self, room: Room):
        # Only verified members receive participant identities.
        member_event = {
            "type": "roster",
            "members": [{"id": p.peer_id, "alias": p.alias, "online": True} for p in room.members.values()],
            "visitors": [{"id": p.peer_id, "alias": p.alias, "online": True} for p in room.visitors.values()],
        }
        # Do not disclose aliases or participant counts to unverified visitors.
        visitor_event = {
            "type": "roster",
            "members": [],
            "visitors": [],
            "identity_visibility": "hidden",
        }
        await asyncio.gather(
            *(self.send(p, member_event) for p in list(room.members.values())),
            *(self.send(p, visitor_event) for p in list(room.visitors.values())),
            return_exceptions=True,
        )

hub = Hub()

@app.get("/")
async def index():
    return FileResponse(WEB / "index.html")

@app.get("/health")
async def health():
    return JSONResponse({"ok": True, "service": "ghostlink", "protocol": "websocket"})

async def safe_error(ws: WebSocket, message: str):
    try: await ws.send_json({"type": "error", "message": message})
    except Exception: pass

@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    room = None
    peer = None
    try:
        first = await ws.receive_json()
        action = first.get("action")
        code = str(first.get("room", "")).strip().upper()
        alias = str(first.get("alias", "")).strip()[:24]
        if not alias or not code or len(code) > 32:
            await safe_error(ws, "Enter a display alias and valid room code.")
            await ws.close(code=1008)
            return

        if action == "create":
            salt = str(first.get("salt", ""))
            verifier = str(first.get("verifier", ""))
            if len(salt) < 16 or len(verifier) != 64:
                await safe_error(ws, "Invalid room key material.")
                await ws.close(code=1008)
                return
            async with hub.lock:
                if code in hub.rooms:
                    await safe_error(ws, "That room already exists. Join it instead.")
                    await ws.close(code=1008)
                    return
                room = Room(code=code, salt=salt, verifier=verifier)
                hub.rooms[code] = room
            role = "member"
        elif action == "join":
            async with hub.lock:
                room = hub.rooms.get(code)
            if room is None:
                await safe_error(ws, "Room not found. Ask the creator to create it first.")
                await ws.close(code=1008)
                return
            nonce = secrets.token_hex(24)
            await ws.send_json({"type": "challenge", "salt": room.salt, "nonce": nonce})
            proof_msg = await ws.receive_json()
            supplied = str(proof_msg.get("proof", ""))
            expected = hmac.new(bytes.fromhex(room.verifier), nonce.encode(), hashlib.sha256).hexdigest()
            role = "member" if hmac.compare_digest(supplied, expected) else "visitor"
        else:
            await safe_error(ws, "Unknown room action.")
            await ws.close(code=1008)
            return

        peer = Peer(ws=ws, alias=alias, role=role)
        async with room.lock:
            target = room.members if role == "member" else room.visitors
            # A duplicate alias is allowed; identity is the generated peer id.
            target[peer.peer_id] = peer
            if role == "member":
                # Replay encrypted packets to this member only. It decrypts locally.
                for packet in room.history:
                    await hub.send(peer, packet)
            else:
                # Visitors receive the same encrypted private packets as ciphertext.
                for packet in room.history:
                    await hub.send(peer, packet)
            await hub.send(peer, {"type": "welcome", "role": role, "alias": alias, "room": code, "peer_id": peer.peer_id})
            await hub.roster(room)

        while True:
            event = await ws.receive_json()
            peer.last_seen = time.time()
            kind = event.get("type")
            if kind == "ping":
                await hub.send(peer, {"type": "pong", "time": peer.last_seen})
            elif kind == "private":
                if role != "member":
                    await safe_error(ws, "Unverified visitors cannot send private group messages.")
                    continue
                packet = {
                    "type": "private",
                    "id": str(event.get("id", uuid.uuid4().hex))[:80],
                    "iv": str(event.get("iv", "")),
                    "ciphertext": str(event.get("ciphertext", "")),
                    "sender_id": peer.peer_id,
                    "sent_at": time.time(),
                }
                # Basic envelope validation. Ciphertext content remains opaque to the relay.
                if not packet["iv"] or not packet["ciphertext"] or len(packet["ciphertext"]) > 20000:
                    await safe_error(ws, "Invalid encrypted message packet.")
                    continue
                async with room.lock:
                    room.history.append(packet)
                    room.history = room.history[-200:]
                    await hub.broadcast(room, packet)
            elif kind == "visitor_message":
                if role != "member":
                    await safe_error(ws, "Visitors cannot send messages to this channel.")
                    continue
                message = str(event.get("text", "")).strip()[:1000]
                if message:
                    # Visitor-channel text is intentionally anonymous to visitors.
                    await hub.broadcast(room, {"type": "visitor_message", "text": message, "sent_at": time.time()}, include_visitors=True)
            elif kind == "visitor_request":
                if role != "visitor":
                    await safe_error(ws, "Only unverified visitors can request membership.")
                    continue
                message = str(event.get("text", "")).strip()[:500]
                if not message:
                    await safe_error(ws, "Write a short message with your request.")
                    continue
                if peer.request_pending:
                    await safe_error(ws, "Your permission request is already pending.")
                    continue
                peer.request_pending = True
                request_event = {
                    "type": "visitor_request",
                    "visitor_id": peer.peer_id,
                    "alias": peer.alias,
                    "text": message,
                    "sent_at": time.time(),
                }
                await asyncio.gather(
                    *(hub.send(member, request_event) for member in list(room.members.values())),
                    return_exceptions=True,
                )
                await hub.send(peer, {"type": "request_sent", "message": "Your request was sent to the verified members."})
            elif kind == "visitor_decision":
                if role != "member":
                    await safe_error(ws, "Only verified members can review visitor requests.")
                    continue
                visitor_id = str(event.get("visitor_id", ""))
                decision = str(event.get("decision", ""))
                async with room.lock:
                    visitor = room.visitors.get(visitor_id)
                    if not visitor or not visitor.request_pending:
                        await safe_error(ws, "That visitor request is no longer pending.")
                        continue
                    if decision == "reject":
                        visitor.request_pending = False
                        visitor.approval_nonce = None
                        await hub.send(visitor, {"type": "request_rejected", "message": "Your request was declined. You may send another request."})
                    elif decision == "approve":
                        visitor.approval_nonce = secrets.token_hex(24)
                        await hub.send(visitor, {"type": "approval_challenge", "salt": room.salt, "nonce": visitor.approval_nonce})
                    else:
                        await safe_error(ws, "Unknown visitor decision.")
            elif kind == "approval_proof":
                if role != "visitor" or not peer.approval_nonce:
                    await safe_error(ws, "There is no active approval challenge.")
                    continue
                supplied = str(event.get("proof", ""))
                expected = hmac.new(bytes.fromhex(room.verifier), peer.approval_nonce.encode(), hashlib.sha256).hexdigest()
                peer.approval_nonce = None
                if not hmac.compare_digest(supplied, expected):
                    peer.request_pending = False
                    await hub.send(peer, {"type": "approval_failed", "message": "The room key was incorrect. You remain an unverified visitor."})
                    continue
                async with room.lock:
                    room.visitors.pop(peer.peer_id, None)
                    peer.role = "member"
                    peer.request_pending = False
                    role = "member"
                    room.members[peer.peer_id] = peer
                    await hub.send(peer, {"type": "promoted", "role": "member", "peer_id": peer.peer_id})
                    # The now-verified member can decrypt the retained ciphertext history locally.
                    for packet in room.history:
                        await hub.send(peer, packet)
                    await hub.roster(room)
            else:
                await safe_error(ws, "Unknown event type.")
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        try: await safe_error(ws, f"Connection error: {type(exc).__name__}")
        except Exception: pass
    finally:
        if room and peer:
            async with room.lock:
                room.members.pop(peer.peer_id, None)
                room.visitors.pop(peer.peer_id, None)
                await hub.roster(room)
                if not room.members and not room.visitors:
                    async with hub.lock:
                        if hub.rooms.get(room.code) is room:
                            hub.rooms.pop(room.code, None)
