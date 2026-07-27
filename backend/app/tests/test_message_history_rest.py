import uuid
import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app

@pytest.mark.asyncio
async def test_message_history_and_receipt_backfill():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        unique_id = uuid.uuid4().hex[:6]
        alice_user = f"alice_msg_{unique_id}"
        bob_user = f"bob_msg_{unique_id}"
        charlie_user = f"charlie_msg_{unique_id}"

        # 1. Register and OTP-verify Alice, Bob, and Charlie
        res_alice_reg = await client.post("/api/auth/register", json={
            "phone_or_username": alice_user, "display_name": "Alice Msg", "password": "Password123!"
        })
        assert res_alice_reg.status_code == 201, res_alice_reg.text
        alice_id = res_alice_reg.json()["user_id"]
        await client.post("/api/auth/verify-otp", json={"phone_or_username": alice_user, "otp": "123456"})

        res_bob_reg = await client.post("/api/auth/register", json={
            "phone_or_username": bob_user, "display_name": "Bob Msg", "password": "Password123!"
        })
        assert res_bob_reg.status_code == 201, res_bob_reg.text
        bob_id = res_bob_reg.json()["user_id"]
        await client.post("/api/auth/verify-otp", json={"phone_or_username": bob_user, "otp": "123456"})

        res_charlie_reg = await client.post("/api/auth/register", json={
            "phone_or_username": charlie_user, "display_name": "Charlie Msg", "password": "Password123!"
        })
        assert res_charlie_reg.status_code == 201, res_charlie_reg.text
        await client.post("/api/auth/verify-otp", json={"phone_or_username": charlie_user, "otp": "123456"})

        # 2. Log in all three users
        res_alice_login = await client.post("/api/auth/login", json={"phone_or_username": alice_user, "password": "Password123!"})
        alice_headers = {"Authorization": f"Bearer {res_alice_login.json()['access_token']}"}

        res_bob_login = await client.post("/api/auth/login", json={"phone_or_username": bob_user, "password": "Password123!"})
        bob_headers = {"Authorization": f"Bearer {res_bob_login.json()['access_token']}"}

        res_charlie_login = await client.post("/api/auth/login", json={"phone_or_username": charlie_user, "password": "Password123!"})
        charlie_headers = {"Authorization": f"Bearer {res_charlie_login.json()['access_token']}"}

        # 3. Alice creates a direct conversation with Bob
        res_create_conv = await client.post("/api/conversations/", json={
            "type": "DIRECT", "participant_user_ids": [bob_id]
        }, headers=alice_headers)
        assert res_create_conv.status_code == 201, res_create_conv.text
        conv_id = res_create_conv.json()["id"]

        # 4. Alice sends 3 messages via REST POST
        messages_to_send = [
            ("Hello Bob!", "temp-1"),
            ("How are you?", "temp-2"),
            ("Let's test Signal Clone!", "temp-3"),
        ]
        sent_ids = []
        for content, temp_id in messages_to_send:
            res_send = await client.post(f"/api/conversations/{conv_id}/messages", json={
                "content": content, "client_temp_id": temp_id
            }, headers=alice_headers)
            assert res_send.status_code == 201, res_send.text
            msg_data = res_send.json()
            assert isinstance(msg_data["id"], int)
            assert msg_data["conversation_id"] == conv_id
            assert msg_data["sender_id"] == alice_id
            assert msg_data["content"] == content
            # Since Bob is offline (no WS connection), status should be 'sent'
            assert msg_data["status"] == "sent"
            assert msg_data["client_temp_id"] == temp_id
            sent_ids.append(msg_data["id"])

        # 5. Alice lists messages — should see 3 messages, all with status 'sent'
        res_alice_list = await client.get(f"/api/conversations/{conv_id}/messages", headers=alice_headers)
        assert res_alice_list.status_code == 200, res_alice_list.text
        alice_msgs = res_alice_list.json()
        assert len(alice_msgs) == 3
        for m in alice_msgs:
            assert m["status"] == "sent"

        # 6. Bob lists messages — this should trigger automatic DELIVERED receipt backfill!
        res_bob_list = await client.get(f"/api/conversations/{conv_id}/messages", headers=bob_headers)
        assert res_bob_list.status_code == 200, res_bob_list.text
        bob_msgs = res_bob_list.json()
        assert len(bob_msgs) == 3
        for m in bob_msgs:
            # Bob sees status 'delivered' (or 'read') for incoming messages
            assert m["status"] == "delivered"

        # 7. Verify backfill in DB: Alice lists messages again and should NOW see status 'delivered' for her sent messages!
        res_alice_list_2 = await client.get(f"/api/conversations/{conv_id}/messages", headers=alice_headers)
        assert res_alice_list_2.status_code == 200, res_alice_list_2.text
        alice_msgs_2 = res_alice_list_2.json()
        assert len(alice_msgs_2) == 3
        for m in alice_msgs_2:
            assert m["status"] == "delivered", f"Expected 'delivered' after Bob's fetch, got {m['status']}"

        # 8. Test Unauthorized access by third user Charlie (403 Forbidden)
        res_charlie_list = await client.get(f"/api/conversations/{conv_id}/messages", headers=charlie_headers)
        assert res_charlie_list.status_code == 403, f"Expected 403 for non-participant read, got {res_charlie_list.status_code}"

        res_charlie_send = await client.post(f"/api/conversations/{conv_id}/messages", json={
            "content": "Intruder message!"
        }, headers=charlie_headers)
        assert res_charlie_send.status_code == 403, f"Expected 403 for non-participant send, got {res_charlie_send.status_code}"

        print("\nSUCCESS: Message history REST endpoint and DELIVERED receipt backfilling passed all tests!")
