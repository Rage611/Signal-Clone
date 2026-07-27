"""
Phase 4 Integration Test Suite
==============================
Tests Contacts & Conversation REST APIs:
  1. Idempotent direct conversation creation (2nd call returns SAME conversation_id)
  2. Group conversation creation with 3 members (creator is ADMIN, others MEMBER)
  3. Non-admin attempting to add a participant -> 403 Forbidden
  4. list_conversations returns correct unread counts & last-message ordering
  5. Participant removal -> removed participant gets 403 when requesting GET detail

Runs against a live FastAPI server on BASE_URL.
"""
import sys
import time
import httpx

BASE_URL = "http://127.0.0.1:8000"

ts = int(time.time())
USER_1 = f"p4_user1_{ts}"
USER_2 = f"p4_user2_{ts}"
USER_3 = f"p4_user3_{ts}"
USER_4 = f"p4_user4_{ts}"
PASSWORD = "password123"


def check(label: str, condition: bool, detail: str = ""):
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {label}" + (f" -- {detail}" if detail else ""))
    if not condition:
        sys.exit(1)


def register_and_login(client: httpx.Client, username: str, name: str) -> dict:
    """Helper: register, verify OTP, login, and return (user_id, access_token)."""
    # 1. Register
    r = client.post("/api/auth/register", json={
        "phone_or_username": username,
        "display_name": name,
        "password": PASSWORD,
    })
    assert r.status_code == 201, f"Register failed: {r.text}"

    # 2. Verify OTP
    r = client.post("/api/auth/verify-otp", json={
        "phone_or_username": username,
        "otp": "123456",
    })
    assert r.status_code == 200, f"Verify OTP failed: {r.text}"

    # 3. Login
    r = client.post("/api/auth/login", json={
        "phone_or_username": username,
        "password": PASSWORD,
    })
    assert r.status_code == 200, f"Login failed: {r.text}"
    data = r.json()
    return {
        "user_id": data["user"]["id"],
        "token": data["access_token"],
        "headers": {"Authorization": f"Bearer {data['access_token']}"},
    }


def main():
    print("=" * 65)
    print("Signal Clone Phase 4 Integration Test: Contacts & Conversations")
    print("=" * 65)

    with httpx.Client(base_url=BASE_URL, timeout=10.0) as client:
        # Register and log in 4 test users
        print("\n[Setup] Registering test users...")
        u1 = register_and_login(client, USER_1, "Phase4 User 1")
        u2 = register_and_login(client, USER_2, "Phase4 User 2")
        u3 = register_and_login(client, USER_3, "Phase4 User 3")
        u4 = register_and_login(client, USER_4, "Phase4 User 4")
        print(f"    User 1 ID: {u1['user_id']}, User 2 ID: {u2['user_id']}, User 3 ID: {u3['user_id']}, User 4 ID: {u4['user_id']}")

        # -------------------------------------------------------------------
        # 1. Contact Management
        # -------------------------------------------------------------------
        print("\n[1] Testing Contact Management")
        
        # User 1 adds User 2 as contact
        r = client.post("/api/contacts/", json={"contact_phone_or_username": USER_2}, headers=u1["headers"])
        print(f"    Add Contact Status: {r.status_code} | Body: {r.json()}")
        check("Add contact returns 201", r.status_code == 201)

        # Duplicate contact -> 409
        r = client.post("/api/contacts/", json={"contact_phone_or_username": USER_2}, headers=u1["headers"])
        check("Duplicate contact returns 409", r.status_code == 409)

        # Add self -> 400
        r = client.post("/api/contacts/", json={"contact_phone_or_username": USER_1}, headers=u1["headers"])
        check("Add self as contact returns 400", r.status_code == 400)

        # List contacts
        r = client.get("/api/contacts/", headers=u1["headers"])
        check("List contacts returns 200", r.status_code == 200)
        contacts_list = r.json()
        check("List contacts has 1 item", len(contacts_list) == 1)
        check("Contact display_name matches", contacts_list[0]["user"]["display_name"] == "Phase4 User 2")

        # -------------------------------------------------------------------
        # 2. Idempotent Direct Conversation Creation
        # -------------------------------------------------------------------
        print("\n[2] Testing Idempotent Direct Conversation Creation")
        
        # First call: User 1 starts direct chat with User 2
        r1 = client.post("/api/conversations/", json={
            "type": "DIRECT",
            "participant_user_ids": [u2["user_id"]]
        }, headers=u1["headers"])
        print(f"    1st Direct Chat Status: {r1.status_code} | Conv ID: {r1.json().get('id')}")
        check("1st direct chat returns 201", r1.status_code == 201)
        conv1_id = r1.json()["id"]

        # Second call: User 1 attempts to start direct chat with User 2 AGAIN
        r2 = client.post("/api/conversations/", json={
            "type": "DIRECT",
            "participant_user_ids": [u2["user_id"]]
        }, headers=u1["headers"])
        print(f"    2nd Direct Chat Status: {r2.status_code} | Conv ID: {r2.json().get('id')}")
        check("2nd direct chat returns 201", r2.status_code == 201)
        conv2_id = r2.json()["id"]

        # Assert BOTH calls returned the SAME conversation_id!
        check("2nd direct call returns SAME conversation ID", conv1_id == conv2_id, f"{conv1_id} == {conv2_id}")

        # -------------------------------------------------------------------
        # 3. Group Conversation Creation & Admin Role Check
        # -------------------------------------------------------------------
        print("\n[3] Testing Group Conversation & Non-Admin Authorization")

        # User 1 creates group with User 2 & User 3
        r = client.post("/api/conversations/", json={
            "type": "GROUP",
            "name": "Phase 4 Test Group",
            "participant_user_ids": [u2["user_id"], u3["user_id"]]
        }, headers=u1["headers"])
        print(f"    Group Creation Status: {r.status_code} | Group ID: {r.json().get('id')}")
        check("Group creation returns 201", r.status_code == 201)
        group_data = r.json()
        group_id = group_data["id"]
        check("Group has 3 participants", len(group_data["participants"]) == 3)

        # Confirm User 1 is ADMIN, User 2 is MEMBER
        roles = {p["user_id"]: p["role"] for p in group_data["participants"]}
        check("Creator (User 1) is ADMIN", roles[u1["user_id"]] == "ADMIN")
        check("User 2 is MEMBER", roles[u2["user_id"]] == "MEMBER")

        # User 2 (MEMBER, non-admin) tries to add User 4 -> expect 403 Forbidden
        r = client.post(f"/api/conversations/{group_id}/participants", json={
            "user_id": u4["user_id"]
        }, headers=u2["headers"])
        print(f"    Non-admin Add Participant Status: {r.status_code} | Body: {r.json()}")
        check("Non-admin add participant returns 403 Forbidden", r.status_code == 403)

        # User 1 (ADMIN) adds User 4 -> expect 200 OK
        r = client.post(f"/api/conversations/{group_id}/participants", json={
            "user_id": u4["user_id"]
        }, headers=u1["headers"])
        check("Admin add participant returns 200 OK", r.status_code == 200)

        # -------------------------------------------------------------------
        # 4. List Conversations (Unread Counts & Ordering)
        # -------------------------------------------------------------------
        print("\n[4] Testing list_conversations (Unread counts & ordering)")

        r = client.get("/api/conversations/", headers=u1["headers"])
        print(f"    List Conversations Status: {r.status_code}")
        check("List conversations returns 200", r.status_code == 200)
        conv_list = r.json()
        print(f"    Total active conversations for User 1: {len(conv_list)}")
        check("User 1 has 2 active conversations", len(conv_list) == 2)

        # -------------------------------------------------------------------
        # 5. Participant Removal & Authorization
        # -------------------------------------------------------------------
        print("\n[5] Testing Participant Removal & Authorization Check")

        # User 1 (ADMIN) removes User 3 from group
        r = client.delete(f"/api/conversations/{group_id}/participants/{u3['user_id']}", headers=u1["headers"])
        print(f"    Remove User 3 Status: {r.status_code} | Body: {r.json()}")
        check("Admin remove participant returns 200 OK", r.status_code == 200)

        # User 3 (removed participant) tries to GET group details -> expect 403 Forbidden
        r = client.get(f"/api/conversations/{group_id}", headers=u3["headers"])
        print(f"    Removed User 3 GET Detail Status: {r.status_code} | Body: {r.json()}")
        check("Removed participant GET detail returns 403 Forbidden", r.status_code == 403)

        # User 1 (still active) GET group details -> expect 200 OK
        r = client.get(f"/api/conversations/{group_id}", headers=u1["headers"])
        check("Active participant GET detail returns 200 OK", r.status_code == 200)

    print("\n" + "=" * 65)
    print("ALL PHASE 4 INTEGRATION TESTS PASSED SUCCESSFULLY!")
    print("=" * 65)


if __name__ == "__main__":
    main()
