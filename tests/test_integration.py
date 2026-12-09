import asyncio, hashlib, hmac, json, base64
from fastapi.testclient import TestClient
from ghostlink.server import app, hub

def derive(secret, salt):
    return hashlib.pbkdf2_hmac("sha256", secret.encode(), base64.b64decode(salt), 250000, dklen=32)

def create(client, alias="Nova", room="GHOST-01", secret="correct horse"):
    salt=base64.b64encode(b"0123456789abcdef").decode()
    verifier=derive(secret,salt).hex()
    ws=client.websocket_connect("/ws")
    ws.__enter__()
    ws.send_json({"action":"create","alias":alias,"room":room,"salt":salt,"verifier":verifier})
    welcome=ws.receive_json()
    assert welcome["type"]=="welcome" and welcome["role"]=="member"
    return ws, welcome, verifier

def join(client, alias, room, secret):
    ws=client.websocket_connect("/ws")
    ws.__enter__()
    ws.send_json({"action":"join","alias":alias,"room":room})
    challenge=ws.receive_json()
    key=derive(secret,challenge["salt"])
    proof=hmac.new(key,challenge["nonce"].encode(),hashlib.sha256).hexdigest()
    ws.send_json({"proof":proof})
    welcome=ws.receive_json()
    assert welcome["type"]=="welcome"
    return ws,welcome

def test_roster_sync_and_two_way_encrypted_packet_broadcast():
    with TestClient(app) as c:
        nova,nw,_=create(c)
        echo,ew=join(c,"Echo","GHOST-01","correct horse")
        # Roster is sent to both clients after Echo joins.
        n_roster=nova.receive_json(); e_roster=echo.receive_json()
        assert n_roster["type"]==e_roster["type"]=="roster"
        assert {p["alias"] for p in n_roster["members"]}=={"Nova","Echo"}
        packet={"type":"private","id":"m1","iv":"aWlpaWlpaWlpaWlp","ciphertext":"ZW5jcnlwdGVk"}
        echo.send_json(packet)
        from_nova=nova.receive_json(); from_echo=echo.receive_json()
        assert from_nova["id"]==from_echo["id"]=="m1"
        nova.send_json({"type":"private","id":"m2","iv":"aWlpaWlpaWlpaWlp","ciphertext":"cmVwbHk="})
        assert echo.receive_json()["id"]=="m2"
        nova.close(); echo.close()

def test_wrong_secret_joins_as_visitor_and_receives_ciphertext():
    with TestClient(app) as c:
        nova,_,_=create(c)
        visitor,vw=join(c,"Phantom","GHOST-01","wrong secret")
        assert vw["role"]=="visitor"
        # consume roster notifications
        nova.receive_json(); visitor.receive_json()
        packet={"type":"private","id":"cipher-1","iv":"aWlpaWlpaWlpaWlp","ciphertext":"c2VjcmV0"}
        nova.send_json(packet)
        assert visitor.receive_json()["id"]=="cipher-1"
        nova.close(); visitor.close()

def test_visitor_cannot_send_private_or_visitor_messages():
    with TestClient(app) as c:
        nova,_,_=create(c)
        visitor,_=join(c,"Phantom","GHOST-01","wrong secret")
        nova.receive_json(); visitor.receive_json()
        visitor.send_json({"type":"private","id":"bad","iv":"aWlpaWlpaWlpaWlp","ciphertext":"eA=="})
        assert visitor.receive_json()["type"]=="error"
        visitor.send_json({"type":"visitor_message","text":"intrude"})
        assert visitor.receive_json()["type"]=="error"
        nova.close(); visitor.close()

def test_member_visitor_message_is_anonymous():
    with TestClient(app) as c:
        nova,_,_=create(c)
        visitor,_=join(c,"Phantom","GHOST-01","wrong secret")
        nova.receive_json(); visitor.receive_json()
        nova.send_json({"type":"visitor_message","text":"Please leave"})
        received=visitor.receive_json()
        assert received["type"]=="visitor_message"
        assert received["text"]=="Please leave"
        assert "sender" not in received
        nova.close(); visitor.close()


def test_visitor_can_request_permission_and_become_member_only_after_correct_key():
    with TestClient(app) as c:
        nova,_,verifier=create(c)
        visitor,vw=join(c,"Phantom","GHOST-01","wrong secret")
        # Consume roster updates caused by visitor joining.
        nova.receive_json(); visitor.receive_json()

        visitor.send_json({"type":"visitor_request","text":"Hello, I would like permission to join."})
        request=nova.receive_json()
        assert request["type"]=="visitor_request"
        assert request["alias"]=="Phantom"
        assert request["text"]=="Hello, I would like permission to join."
        assert visitor.receive_json()["type"]=="request_sent"

        nova.send_json({"type":"visitor_decision","visitor_id":request["visitor_id"],"decision":"approve"})
        challenge=visitor.receive_json()
        assert challenge["type"]=="approval_challenge"

        # Approval alone does not grant membership; a wrong key must fail.
        wrong_key=derive("still wrong",challenge["salt"])
        wrong_proof=hmac.new(wrong_key,challenge["nonce"].encode(),hashlib.sha256).hexdigest()
        visitor.send_json({"type":"approval_proof","proof":wrong_proof})
        failed=visitor.receive_json()
        assert failed["type"]=="approval_failed"

        # Visitor can request again, then complete verification with the correct key.
        visitor.send_json({"type":"visitor_request","text":"I have the correct key now."})
        retry_request=nova.receive_json()
        assert retry_request["type"]=="visitor_request"
        assert visitor.receive_json()["type"]=="request_sent"
        nova.send_json({"type":"visitor_decision","visitor_id":retry_request["visitor_id"],"decision":"approve"})
        retry_challenge=visitor.receive_json()
        assert retry_challenge["type"]=="approval_challenge"
        key=derive("correct horse",retry_challenge["salt"])
        proof_value=hmac.new(key,retry_challenge["nonce"].encode(),hashlib.sha256).hexdigest()
        visitor.send_json({"type":"approval_proof","proof":proof_value})
        promoted=visitor.receive_json()
        assert promoted["type"]=="promoted"
        assert promoted["role"]=="member"

        visitor_roster=visitor.receive_json()
        nova_roster=nova.receive_json()
        assert visitor_roster["type"]==nova_roster["type"]=="roster"
        assert {p["alias"] for p in visitor_roster["members"]}=={"Nova","Phantom"}
        assert not visitor_roster["visitors"]
        nova.close(); visitor.close()
