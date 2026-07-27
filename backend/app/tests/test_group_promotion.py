"""
Phase 5 Group Auto-Promotion Integration Test Suite
===================================================

Tests the 5 required auto-promotion verification cases:
  1. Last-admin departure: Admin leaves group with remaining active members -> longest-tenured member promoted to ADMIN, PARTICIPANT_ROLE_CHANGED broadcast to remaining members.
  2. Tenure-based promotion: Group has Admin A, Member B (joined earlier), Member C (joined later). Admin A leaves -> B is promoted (not C).
  3. Multi-admin case: Group has Admin A, Admin B, Member C. Admin A leaves -> no promotion occurs (since Admin B is still active admin). No PARTICIPANT_ROLE_CHANGED broadcast.
  4. Terminal empty group state: Group has Admin A as the ONLY active member. Admin A leaves -> group becomes empty, no promotion attempted, no error.
  5. Direct conversation exclusion: Direct chat between A and B. A leaves -> no promotion logic triggered.

Prereqs: FastAPI server running on BASE_URL (http://127.0.0.1:8000).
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
PASSWORD = "password123"


def check(label: str, condition: bool, detail: str = ""):
    status = "PASS" if condition else "FAIL"
    print(f"  [{status}] {label}" + (f"  —  {detail}" if detail else ""), flush=True)
    if not condition:
        sys.exit(1)


def setup_user(client: httpx.Client, prefix: str) -> dict:
    username = f"{prefix}_{ts}_{int(time.time() * 1000) % 100000}"
    r = client.post("/api/auth/register", json={"phone_or_username": username, "display_name": prefix, "password": PASSWORD})
    assert r.status_code == 201, f"Register failed: {r.text}"
    r = client.post("/api/auth/verify-otp", json={"phone_or_username": username, "otp": "123456"})
    assert r.status_code == 200
    r = client.post("/api/auth/login", json={"phone_or_username": username, "password": PASSWORD})
    assert r.status_code == 200
    data = r.json()
    return {"user_id": data["user"]["id"], "token": data["access_token"], "headers": {"Authorization": f"Bearer {data['access_token']}"}}


async def ws_connect(token: str) -> websockets.WebSocketClientProtocol:
    uri = f"{WS_BASE}/api/ws?token={token}"
    return await websockets.connect(uri, open_timeout=5)


async def drain_ws(ws, window: float = 0.5) -> list[dict]:
    collected = []
    try:
        while True:
            raw = await asyncio.wait_for(ws.recv(), timeout=window)
            collected.append(json.loads(raw))
    except asyncio.TimeoutError:
        pass
    return collected


async def test_case_1_last_admin_departure(client: httpx.Client):
    print("\n--- Test Case 1: Last-admin departure ---")
    user_a = setup_user(client, "tc1_admin_a")
    user_b = setup_user(client, "tc1_member_b")

    # Create group with A (admin) and B (member)
    r = client.post(
        "/api/conversations/",
        json={"type": "group", "name": "TC1 Group", "participant_user_ids": [user_b["user_id"]]},
        headers=user_a["headers"]
    )
    assert r.status_code == 201, f"Create group failed: {r.text}"
    conv_id = r.json()["id"]

    # Connect B via WebSocket
    async with await ws_connect(user_b["token"]) as ws_b:
        await drain_ws(ws_b, 0.2) # clear presence/initial events

        # Admin A removes self (leaves group)
        r = client.delete(f"/api/conversations/{conv_id}/participants/{user_a['user_id']}", headers=user_a["headers"])
        check("Admin A voluntarily left the group", r.status_code == 200, r.text)

        # Check WebSocket broadcast to B
        events = await drain_ws(ws_b, 1.0)
        role_events = [e for e in events if e.get("type") == "PARTICIPANT_ROLE_CHANGED"]
        check(
            "Member B received PARTICIPANT_ROLE_CHANGED WebSocket event",
            len(role_events) == 1 and role_events[0]["payload"]["user_id"] == user_b["user_id"] and role_events[0]["payload"]["new_role"] == "ADMIN",
            f"received: {role_events}"
        )

    # Verify in DB via REST endpoint that B is now ADMIN
    r = client.get(f"/api/conversations/{conv_id}", headers=user_b["headers"])
    assert r.status_code == 200
    detail = r.json()
    b_part = next(p for p in detail["participants"] if p["user_id"] == user_b["user_id"])
    check("Member B is confirmed as ADMIN via REST detail endpoint", b_part["role"] == "ADMIN")


async def test_case_2_tenure_based_promotion(client: httpx.Client):
    print("\n--- Test Case 2: Tenure-based promotion ---")
    user_a = setup_user(client, "tc2_admin_a")
    user_b = setup_user(client, "tc2_member_b")
    user_c = setup_user(client, "tc2_member_c")

    # Create group with A (admin) and ONLY B (member) first so B has earlier joined_at
    r = client.post(
        "/api/conversations/",
        json={"type": "group", "name": "TC2 Tenure Group", "participant_user_ids": [user_b["user_id"]]},
        headers=user_a["headers"]
    )
    assert r.status_code == 201
    conv_id = r.json()["id"]

    # Wait 1 second, then add C so C definitely has later joined_at timestamp
    await asyncio.sleep(1.0)
    r = client.post(
        f"/api/conversations/{conv_id}/participants",
        json={"user_id": user_c["user_id"]},
        headers=user_a["headers"]
    )
    assert r.status_code == 200, f"Add C failed: {r.text}"

    # Connect B and C via WebSocket
    async with await ws_connect(user_b["token"]) as ws_b, await ws_connect(user_c["token"]) as ws_c:
        await drain_ws(ws_b, 0.2)
        await drain_ws(ws_c, 0.2)

        # Admin A leaves
        r = client.delete(f"/api/conversations/{conv_id}/participants/{user_a['user_id']}", headers=user_a["headers"])
        check("Admin A left group with 2 members of differing tenure", r.status_code == 200)

        # Check WebSocket broadcasts
        events_b = await drain_ws(ws_b, 1.0)
        events_c = await drain_ws(ws_c, 1.0)
        role_b = [e for e in events_b if e.get("type") == "PARTICIPANT_ROLE_CHANGED"]
        role_c = [e for e in events_c if e.get("type") == "PARTICIPANT_ROLE_CHANGED"]

        check(
            "Both B and C received event promoting B (the longest-tenured member, not C)",
            len(role_b) == 1 and role_b[0]["payload"]["user_id"] == user_b["user_id"] and
            len(role_c) == 1 and role_c[0]["payload"]["user_id"] == user_b["user_id"],
            f"B events: {role_b}, C events: {role_c}"
        )

    # Verify via REST and print exact joined_at timestamps
    r = client.get(f"/api/conversations/{conv_id}", headers=user_c["headers"])
    detail = r.json()
    b_part = next(p for p in detail["participants"] if p["user_id"] == user_b["user_id"])
    c_part = next(p for p in detail["participants"] if p["user_id"] == user_c["user_id"])

    print(f"    B.joined_at = {b_part['joined_at']}", flush=True)
    print(f"    C.joined_at = {c_part['joined_at']}", flush=True)

    check("Deliberate time gap present (B.joined_at < C.joined_at)", b_part["joined_at"] < c_part["joined_at"], f"{b_part['joined_at']} < {c_part['joined_at']}")
    check("B is ADMIN and C remains MEMBER in DB", b_part["role"] == "ADMIN" and c_part["role"] == "MEMBER")


async def test_case_3_multi_admin_case(client: httpx.Client):
    print("\n--- Test Case 3: Multi-admin case ---")
    user_a = setup_user(client, "tc3_admin_a")
    user_b = setup_user(client, "tc3_admin_b")
    user_c = setup_user(client, "tc3_member_c")

    # Create group with A and B
    r = client.post(
        "/api/conversations/",
        json={"type": "group", "name": "TC3 Multi Admin", "participant_user_ids": [user_b["user_id"], user_c["user_id"]]},
        headers=user_a["headers"]
    )
    conv_id = r.json()["id"]

    # Promote B to ADMIN so group has Admin A and Admin B
    r = client.patch(
        f"/api/conversations/{conv_id}/participants/{user_b['user_id']}",
        json={"role": "ADMIN"},
        headers=user_a["headers"]
    )
    assert r.status_code == 200

    async with await ws_connect(user_c["token"]) as ws_c:
        await drain_ws(ws_c, 0.2)

        # Admin A leaves
        r = client.delete(f"/api/conversations/{conv_id}/participants/{user_a['user_id']}", headers=user_a["headers"])
        check("Admin A left group where Admin B is still active", r.status_code == 200)

        # Confirm NO PARTICIPANT_ROLE_CHANGED event is broadcast
        events_c = await drain_ws(ws_c, 1.0)
        role_events = [e for e in events_c if e.get("type") == "PARTICIPANT_ROLE_CHANGED"]
        check("No auto-promotion event broadcast since another admin remains", len(role_events) == 0, f"received: {role_events}")

    # Verify via REST that C is still MEMBER
    r = client.get(f"/api/conversations/{conv_id}", headers=user_b["headers"])
    detail = r.json()
    c_part = next(p for p in detail["participants"] if p["user_id"] == user_c["user_id"])
    check("Member C is still MEMBER in DB", c_part["role"] == "MEMBER")


async def test_case_4_terminal_empty_group(client: httpx.Client):
    print("\n--- Test Case 4: Terminal empty group state ---")
    user_a = setup_user(client, "tc4_admin_a")
    user_b = setup_user(client, "tc4_member_b")

    # Create group and immediately remove B so A is the ONLY active member
    r = client.post(
        "/api/conversations/",
        json={"type": "group", "name": "TC4 Empty Group", "participant_user_ids": [user_b["user_id"]]},
        headers=user_a["headers"]
    )
    conv_id = r.json()["id"]
    client.delete(f"/api/conversations/{conv_id}/participants/{user_b['user_id']}", headers=user_a["headers"])

    # Now A (last remaining admin and last active participant) leaves
    r = client.delete(f"/api/conversations/{conv_id}/participants/{user_a['user_id']}", headers=user_a["headers"])
    check("Admin A left as the sole remaining active member without error", r.status_code == 200, r.text)

    # Verify A gets 403 NotAParticipantError when trying to view detail
    r = client.get(f"/api/conversations/{conv_id}", headers=user_a["headers"])
    check("Group is terminal/empty; former admin gets 403 when querying detail", r.status_code == 403)


async def test_case_5_direct_conversation_exclusion(client: httpx.Client):
    print("\n--- Test Case 5: Direct conversation exclusion ---")
    user_a = setup_user(client, "tc5_user_a")
    user_b = setup_user(client, "tc5_user_b")

    # Create direct conversation
    r = client.post(
        "/api/conversations/",
        json={"type": "direct", "participant_user_ids": [user_b["user_id"]]},
        headers=user_a["headers"]
    )
    assert r.status_code == 201
    conv_id = r.json()["id"]

    async with await ws_connect(user_b["token"]) as ws_b:
        await drain_ws(ws_b, 0.2)

        # User A leaves direct conversation
        r = client.delete(f"/api/conversations/{conv_id}/participants/{user_a['user_id']}", headers=user_a["headers"])
        check("User A left direct conversation without error", r.status_code == 200)

        # Confirm NO PARTICIPANT_ROLE_CHANGED event broadcast (not a group)
        events_b = await drain_ws(ws_b, 1.0)
        role_events = [e for e in events_b if e.get("type") == "PARTICIPANT_ROLE_CHANGED"]
        check("No auto-promotion event broadcast for direct conversation", len(role_events) == 0, f"received: {role_events}")


async def main():
    print("====================================================")
    print("Phase 5 Group Auto-Promotion Integration Test Suite")
    print("====================================================")
    with httpx.Client(base_url=BASE_URL, timeout=5.0) as client:
        # Quick health check
        try:
            r = client.get("/api/health")
            if r.status_code != 200:
                raise Exception(f"Status {r.status_code}")
        except Exception as e:
            print(f"FAIL: Server not reachable at {BASE_URL}. Is it running? ({e})")
            sys.exit(1)

        await test_case_1_last_admin_departure(client)
        await test_case_2_tenure_based_promotion(client)
        await test_case_3_multi_admin_case(client)
        await test_case_4_terminal_empty_group(client)
        await test_case_5_direct_conversation_exclusion(client)

    print("\n====================================================")
    print("ALL 5 AUTO-PROMOTION TEST CASES PASSED SUCCESSFULLY!")
    print("====================================================")


if __name__ == "__main__":
    asyncio.run(main())
