"""
Phase 5 WebSocket Integration Test
====================================

Tests 9 scenarios:
  1. A sends MESSAGE_SEND -> A gets ACK, B gets MESSAGE_NEW, A gets MESSAGE_STATUS(delivered)
  2. B sends MESSAGE_READ -> A gets MESSAGE_STATUS(read)
  3. B sends TYPING_START -> A gets TYPING_START (but B does NOT)
     Wait 6s without TYPING_STOP -> A gets implicit TYPING_STOP from expiry task
  4. A opens a SECOND connection. B sends another message -> BOTH of A's connections receive MESSAGE_NEW
  5. Disconnect one of A's connections -> A is still online (one connection left)
  6. Disconnect A's last connection -> B receives PRESENCE_UPDATE(is_online=False)
  7. Group-only co-participants (NOT contacts) presence updates: C and D share only a group conversation,
     confirm C going online/offline notifies D.
  8. Long idle connection check: Open WS connection, idle for 10 seconds without sending anything,
     then send MESSAGE_SEND -> verify ACK, MESSAGE_NEW, and DELIVERED status succeed.

Prereqs: server must already be running on BASE_URL.
Uses the `websockets` library for async WebSocket connections.
"""
import asyncio
import json
import sys
import time
import httpx
import websockets

BASE_URL = "http://127.0.0.1:8000"
WS_BASE = "ws://127.0.0.1:8000"
ts = int(time.time())
USER_A = f"ws_a_{ts}"
USER_B = f"ws_b_{ts}"
USER_C = f"ws_c_{ts}"
USER_D = f"ws_d_{ts}"
PASSWORD = "password123"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def check(label: str, condition: bool, detail: str = ""):
    status = "PASS" if condition else "FAIL"
    print(f"  [{status}] {label}" + (f"  —  {detail}" if detail else ""), flush=True)
    if not condition:
        sys.exit(1)


def setup_user(client: httpx.Client, username: str, name: str) -> dict:
    r = client.post("/api/auth/register", json={"phone_or_username": username, "display_name": name, "password": PASSWORD})
    assert r.status_code == 201, f"Register failed: {r.text}"
    r = client.post("/api/auth/verify-otp", json={"phone_or_username": username, "otp": "123456"})
    assert r.status_code == 200
    r = client.post("/api/auth/login", json={"phone_or_username": username, "password": PASSWORD})
    assert r.status_code == 200
    data = r.json()
    return {"user_id": data["user"]["id"], "token": data["access_token"]}


async def ws_connect(token: str) -> websockets.WebSocketClientProtocol:
    uri = f"{WS_BASE}/api/ws?token={token}"
    return await websockets.connect(uri, open_timeout=5)


async def recv_next(ws, timeout: float = 3.0) -> dict:
    raw = await asyncio.wait_for(ws.recv(), timeout=timeout)
    return json.loads(raw)


async def recv_type(ws, event_type: str, timeout: float = 3.0) -> dict:
    """Receive until we see an event of the desired type; discard others."""
    deadline = asyncio.get_event_loop().time() + timeout
    while True:
        remaining = deadline - asyncio.get_event_loop().time()
        if remaining <= 0:
            raise asyncio.TimeoutError(f"Timed out waiting for {event_type}")
        raw = await asyncio.wait_for(ws.recv(), timeout=remaining)
        msg = json.loads(raw)
        if msg["type"] == event_type:
            return msg


async def drain_unexpected(ws, window: float = 0.3) -> list[dict]:
    """Drain any messages that arrive within `window` seconds."""
    collected = []
    try:
        while True:
            raw = await asyncio.wait_for(ws.recv(), timeout=window)
            collected.append(json.loads(raw))
    except asyncio.TimeoutError:
        pass
    return collected


def send_ws(ws, event_type: str, payload: dict):
    """Synchronously queue a JSON send (used inside asyncio context)."""
    return ws.send(json.dumps({"type": event_type, "payload": payload, "meta": {}}))


# ---------------------------------------------------------------------------
# Test
# ---------------------------------------------------------------------------

async def main():
    print("=" * 65)
    print("Signal Clone Phase 5 WebSocket Integration Test")
    print("=" * 65)

    # Setup: Register users & create shared direct conversation
    print("\n[Setup] Registering users and creating direct conversation…")
    with httpx.Client(base_url=BASE_URL, timeout=10) as client:
        a = setup_user(client, USER_A, "WS User A")
        b = setup_user(client, USER_B, "WS User B")

        # Mutual contacts (so presence updates are broadcast)
        client.post("/api/contacts/", json={"contact_phone_or_username": USER_B},
                    headers={"Authorization": f"Bearer {a['token']}"})
        client.post("/api/contacts/", json={"contact_phone_or_username": USER_A},
                    headers={"Authorization": f"Bearer {b['token']}"})

        r = client.post("/api/conversations/",
                        json={"type": "DIRECT", "participant_user_ids": [b["user_id"]]},
                        headers={"Authorization": f"Bearer {a['token']}"})
        assert r.status_code == 201
        conv_id = r.json()["id"]

    print(f"    User A id={a['user_id']}, User B id={b['user_id']}, conv_id={conv_id}")

    # Connect both users over WebSocket
    ws_a = await ws_connect(a["token"])
    ws_b = await ws_connect(b["token"])
    # Give server a moment for PRESENCE_UPDATE broadcasts to settle
    await asyncio.sleep(0.3)

    # -----------------------------------------------------------------------
    print("\n[Step 1] A sends MESSAGE_SEND, expects ACK + B gets MESSAGE_NEW + A gets DELIVERED status")
    temp_id = f"tmp-{ts}"
    await send_ws(ws_a, "MESSAGE_SEND", {
        "conversation_id": conv_id,
        "content": "Hello from A!",
        "client_temp_id": temp_id,
    })

    ack = await recv_type(ws_a, "MESSAGE_ACK")
    check("A received MESSAGE_ACK", ack["type"] == "MESSAGE_ACK")
    check("ACK client_temp_id matches", ack["payload"]["client_temp_id"] == temp_id,
          f"got {ack['payload']['client_temp_id']}")
    first_msg_id = ack["payload"]["message_id"]
    check("ACK has real message_id", isinstance(first_msg_id, int) and first_msg_id > 0,
          str(first_msg_id))

    new_msg = await recv_type(ws_b, "MESSAGE_NEW")
    check("B received MESSAGE_NEW", new_msg["type"] == "MESSAGE_NEW")
    check("MESSAGE_NEW content correct", new_msg["payload"]["content"] == "Hello from A!")
    check("MESSAGE_NEW sender_id correct", new_msg["payload"]["sender_id"] == a["user_id"])

    status_msg = await recv_type(ws_a, "MESSAGE_STATUS", timeout=4.0)
    check("A received MESSAGE_STATUS", status_msg["type"] == "MESSAGE_STATUS")
    check("Status is 'delivered'", status_msg["payload"]["status"] == "delivered",
          status_msg["payload"]["status"])
    check("Status user_id is B", status_msg["payload"]["user_id"] == b["user_id"])
    check("Status message_id matches", status_msg["payload"]["message_id"] == first_msg_id)

    # -----------------------------------------------------------------------
    print("\n[Step 2] B sends MESSAGE_READ, expects A gets MESSAGE_STATUS(read)")
    await send_ws(ws_b, "MESSAGE_READ", {
        "conversation_id": conv_id,
        "up_to_message_id": first_msg_id,
    })

    read_status = await recv_type(ws_a, "MESSAGE_STATUS", timeout=4.0)
    check("A received MESSAGE_STATUS(read)", read_status["type"] == "MESSAGE_STATUS")
    check("Status is 'read'", read_status["payload"]["status"] == "read",
          read_status["payload"]["status"])
    check("Read status user_id is B", read_status["payload"]["user_id"] == b["user_id"])

    # -----------------------------------------------------------------------
    print("\n[Step 3] B sends TYPING_START -> A gets it, B does NOT. Wait 6s for implicit TYPING_STOP")
    await send_ws(ws_b, "TYPING_START", {"conversation_id": conv_id})

    typing_msg = await recv_type(ws_a, "TYPING_START", timeout=3.0)
    check("A received TYPING_START", typing_msg["type"] == "TYPING_START")
    check("Typing user_id is B", typing_msg["payload"]["user_id"] == b["user_id"])

    # B should NOT have received its own TYPING_START
    unexpected = await drain_unexpected(ws_b, window=0.4)
    b_typing_echoes = [m for m in unexpected if m["type"] == "TYPING_START"]
    check("B did NOT receive its own TYPING_START", len(b_typing_echoes) == 0,
          f"got {len(b_typing_echoes)} echo(s)")

    print("    Waiting 6s for implicit TYPING_STOP from expiry task…")
    implicit_stop = await recv_type(ws_a, "TYPING_STOP", timeout=10.0)
    check("A received implicit TYPING_STOP", implicit_stop["type"] == "TYPING_STOP")
    check("Implicit stop user_id is B", implicit_stop["payload"]["user_id"] == b["user_id"])

    # -----------------------------------------------------------------------
    print("\n[Step 4] A opens a SECOND connection. B sends message -> BOTH A connections get MESSAGE_NEW")
    ws_a2 = await ws_connect(a["token"])
    await asyncio.sleep(0.3)  # let server register the second connection

    temp_id2 = f"tmp2-{ts}"
    await send_ws(ws_b, "MESSAGE_SEND", {
        "conversation_id": conv_id,
        "content": "Hello to both A tabs!",
        "client_temp_id": temp_id2,
    })

    # B should get its own ACK
    b_ack = await recv_type(ws_b, "MESSAGE_ACK", timeout=3.0)
    check("B received MESSAGE_ACK", b_ack["type"] == "MESSAGE_ACK")

    # Both A connections should get MESSAGE_NEW
    new1 = await recv_type(ws_a, "MESSAGE_NEW", timeout=3.0)
    new2 = await recv_type(ws_a2, "MESSAGE_NEW", timeout=3.0)
    check("A's 1st connection got MESSAGE_NEW", new1["type"] == "MESSAGE_NEW")
    check("A's 2nd connection got MESSAGE_NEW", new2["type"] == "MESSAGE_NEW")
    check("Both carry same content",
          new1["payload"]["content"] == new2["payload"]["content"] == "Hello to both A tabs!")

    # -----------------------------------------------------------------------
    print("\n[Step 5] Disconnect ONE of A's connections -> A still online")
    await ws_a2.close()
    await asyncio.sleep(0.4)

    # The server's connection_manager should still have ws_a registered
    # We verify indirectly: send B a message and confirm A's remaining connection gets it
    temp_id3 = f"tmp3-{ts}"
    await send_ws(ws_b, "MESSAGE_SEND", {
        "conversation_id": conv_id,
        "content": "A still online?",
        "client_temp_id": temp_id3,
    })
    await recv_type(ws_b, "MESSAGE_ACK", timeout=3.0)
    still_online_msg = await recv_type(ws_a, "MESSAGE_NEW", timeout=3.0)
    check("A's remaining connection got MESSAGE_NEW (still online)",
          still_online_msg["payload"]["content"] == "A still online?")

    # -----------------------------------------------------------------------
    print("\n[Step 6] Disconnect A's LAST connection -> B gets PRESENCE_UPDATE(is_online=False)")
    # Drain any pending delivery-status events on ws_b before we listen for PRESENCE_UPDATE
    await drain_unexpected(ws_b, window=0.5)

    await ws_a.close()
    # Give the server time to process disconnect and broadcast presence
    presence = await recv_type(ws_b, "PRESENCE_UPDATE", timeout=5.0)
    check("B received PRESENCE_UPDATE", presence["type"] == "PRESENCE_UPDATE")
    check("Presence user_id is A", presence["payload"]["user_id"] == a["user_id"])
    check("A is now offline", presence["payload"]["is_online"] is False,
          str(presence["payload"]["is_online"]))

    await ws_b.close()

    # -----------------------------------------------------------------------
    print("\n[Step 7] Group-only co-participants (NOT contacts) presence updates")
    with httpx.Client(base_url=BASE_URL, timeout=10) as client:
        c = setup_user(client, USER_C, "WS User C")
        d = setup_user(client, USER_D, "WS User D")

        # Note: Do NOT add C and D as contacts! They share ONLY a group conversation.
        r = client.post("/api/conversations/",
                        json={"type": "GROUP", "name": "Co-participants Group", "participant_user_ids": [d["user_id"]]},
                        headers={"Authorization": f"Bearer {c['token']}"})
        assert r.status_code == 201
        group_conv_id = r.json()["id"]

    # D connects first
    ws_d = await ws_connect(d["token"])
    await asyncio.sleep(0.2)

    # C connects second -> D should get PRESENCE_UPDATE(is_online=True) for C despite not being contacts
    ws_c = await ws_connect(c["token"])
    c_online_presence = await recv_type(ws_d, "PRESENCE_UPDATE", timeout=5.0)
    check("D received PRESENCE_UPDATE(is_online=True) for C (group co-participant)",
          c_online_presence["type"] == "PRESENCE_UPDATE")
    check("Presence user_id is C", c_online_presence["payload"]["user_id"] == c["user_id"])
    check("C is online", c_online_presence["payload"]["is_online"] is True)

    # C disconnects -> D should get PRESENCE_UPDATE(is_online=False) for C
    await ws_c.close()
    c_offline_presence = await recv_type(ws_d, "PRESENCE_UPDATE", timeout=5.0)
    check("D received PRESENCE_UPDATE(is_online=False) for C when C disconnects",
          c_offline_presence["type"] == "PRESENCE_UPDATE")
    check("Presence user_id is C", c_offline_presence["payload"]["user_id"] == c["user_id"])
    check("C is offline", c_offline_presence["payload"]["is_online"] is False)

    await ws_d.close()

    # -----------------------------------------------------------------------
    print("\n[Step 8] Long idle connection check (10s idle then send MESSAGE_SEND)")
    # Re-connect C and D
    ws_c = await ws_connect(c["token"])
    ws_d = await ws_connect(d["token"])
    await asyncio.sleep(0.3)
    await drain_unexpected(ws_c, window=0.2)
    await drain_unexpected(ws_d, window=0.2)

    print("    Idling connection for 10 seconds…")
    await asyncio.sleep(10.0)

    idle_temp_id = f"tmp-idle-{ts}"
    await send_ws(ws_c, "MESSAGE_SEND", {
        "conversation_id": group_conv_id,
        "content": "Message after 10s idle!",
        "client_temp_id": idle_temp_id,
    })

    c_idle_ack = await recv_type(ws_c, "MESSAGE_ACK", timeout=5.0)
    check("C received MESSAGE_ACK after 10s idle", c_idle_ack["type"] == "MESSAGE_ACK")
    check("ACK client_temp_id matches", c_idle_ack["payload"]["client_temp_id"] == idle_temp_id)

    d_idle_msg = await recv_type(ws_d, "MESSAGE_NEW", timeout=5.0)
    check("D received MESSAGE_NEW after 10s idle", d_idle_msg["type"] == "MESSAGE_NEW")
    check("Message content correct", d_idle_msg["payload"]["content"] == "Message after 10s idle!")

    c_idle_delivered = await recv_type(ws_c, "MESSAGE_STATUS", timeout=5.0)
    check("C received MESSAGE_STATUS(delivered) after 10s idle", c_idle_delivered["payload"]["status"] == "delivered")

    await ws_c.close()
    await ws_d.close()

    print("\n" + "=" * 65)
    print("ALL 9 WebSocket integration steps PASSED!")
    print("=" * 65)


if __name__ == "__main__":
    asyncio.run(main())
