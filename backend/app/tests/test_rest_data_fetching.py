import uuid
import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app

@pytest.mark.asyncio
async def test_rest_data_fetching_and_schema_parity():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        unique_id = uuid.uuid4().hex[:6]
        alice_user = f"alice_{unique_id}"
        bob_user = f"bob_{unique_id}"

        # 1. Register Alice and Bob
        res_alice_reg = await client.post("/api/auth/register", json={
            "phone_or_username": alice_user,
            "display_name": "Alice Rest",
            "password": "Password123!"
        })
        assert res_alice_reg.status_code == 201, res_alice_reg.text
        alice_id = res_alice_reg.json()["user_id"]

        res_bob_reg = await client.post("/api/auth/register", json={
            "phone_or_username": bob_user,
            "display_name": "Bob Rest",
            "password": "Password123!"
        })
        assert res_bob_reg.status_code == 201, res_bob_reg.text
        bob_id = res_bob_reg.json()["user_id"]

        # Verify OTP for Alice and Bob
        res_alice_otp = await client.post("/api/auth/verify-otp", json={
            "phone_or_username": alice_user,
            "otp": "123456"
        })
        assert res_alice_otp.status_code == 200, res_alice_otp.text

        res_bob_otp = await client.post("/api/auth/verify-otp", json={
            "phone_or_username": bob_user,
            "otp": "123456"
        })
        assert res_bob_otp.status_code == 200, res_bob_otp.text

        # 2. Log in both users
        res_alice_login = await client.post("/api/auth/login", json={
            "phone_or_username": alice_user,
            "password": "Password123!"
        })
        assert res_alice_login.status_code == 200, res_alice_login.text
        alice_token = res_alice_login.json()["access_token"]
        alice_headers = {"Authorization": f"Bearer {alice_token}"}

        res_bob_login = await client.post("/api/auth/login", json={
            "phone_or_username": bob_user,
            "password": "Password123!"
        })
        assert res_bob_login.status_code == 200, res_bob_login.text

        # 3. Test Cannot Add Self as Contact (400 Bad Request)
        res_self_contact = await client.post("/api/contacts/", json={
            "contact_phone_or_username": alice_user
        }, headers=alice_headers)
        assert res_self_contact.status_code == 400, f"Expected 400 when adding self, got {res_self_contact.status_code}"

        # 4. Alice adds Bob as a contact
        res_add_contact = await client.post("/api/contacts/", json={
            "contact_phone_or_username": bob_user
        }, headers=alice_headers)
        assert res_add_contact.status_code == 201, res_add_contact.text
        contact_data = res_add_contact.json()

        # Verify ContactResponse schema fields match frontend interface
        assert isinstance(contact_data["id"], int)
        assert isinstance(contact_data["created_at"], str)
        user_in_contact = contact_data["user"]
        assert user_in_contact["id"] == bob_id
        assert user_in_contact["phone_or_username"] == bob_user
        assert user_in_contact["display_name"] == "Bob Rest"
        assert "avatar_url" in user_in_contact
        assert isinstance(user_in_contact["is_online"], bool)
        assert "last_seen_at" in user_in_contact

        # 5. List Alice's contacts
        res_list_contacts = await client.get("/api/contacts/", headers=alice_headers)
        assert res_list_contacts.status_code == 200, res_list_contacts.text
        contacts_list = res_list_contacts.json()
        assert len(contacts_list) >= 1
        assert any(c["user"]["id"] == bob_id for c in contacts_list)

        # 6. Test Cannot Create Direct Chat with Self (400 Bad Request)
        res_self_chat = await client.post("/api/conversations/", json={
            "type": "DIRECT",
            "participant_user_ids": [alice_id]
        }, headers=alice_headers)
        assert res_self_chat.status_code == 400, f"Expected 400 when creating chat with self, got {res_self_chat.status_code}"

        # 7. Alice creates a direct conversation with Bob
        res_create_conv = await client.post("/api/conversations/", json={
            "type": "DIRECT",
            "participant_user_ids": [bob_id]
        }, headers=alice_headers)
        assert res_create_conv.status_code == 201, res_create_conv.text
        conv_detail = res_create_conv.json()

        # Verify ConversationDetail schema fields match frontend interface
        assert isinstance(conv_detail["id"], int)
        assert conv_detail["type"].upper() == "DIRECT"
        assert "name" in conv_detail
        assert "avatar_url" in conv_detail
        assert conv_detail["created_by"] == alice_id
        assert isinstance(conv_detail["created_at"], str)
        assert isinstance(conv_detail["participants"], list)
        assert len(conv_detail["participants"]) == 2

        # Check ParticipantSummary schema
        part_user_ids = [p["user_id"] for p in conv_detail["participants"]]
        assert alice_id in part_user_ids
        assert bob_id in part_user_ids
        for p in conv_detail["participants"]:
            assert isinstance(p["display_name"], str)
            assert "avatar_url" in p
            assert p["role"] in ("ADMIN", "MEMBER", "admin", "member")
            assert isinstance(p["is_online"], bool)
            assert "joined_at" in p

        conv_id = conv_detail["id"]

        # 8. List Alice's conversations
        res_list_convs = await client.get("/api/conversations/", headers=alice_headers)
        assert res_list_convs.status_code == 200, res_list_convs.text
        convs_list = res_list_convs.json()
        assert len(convs_list) >= 1
        target_conv_list_item = next((c for c in convs_list if c["id"] == conv_id), None)
        assert target_conv_list_item is not None

        # Verify ConversationListItem schema fields match frontend interface
        assert isinstance(target_conv_list_item["id"], int)
        assert target_conv_list_item["type"].upper() == "DIRECT"
        # Verify backend contract: for Direct chats, name defaults to partner's display name
        assert target_conv_list_item["name"] == "Bob Rest"
        assert "avatar_url" in target_conv_list_item
        assert "last_message" in target_conv_list_item
        assert isinstance(target_conv_list_item["unread_count"], int)
        assert isinstance(target_conv_list_item["updated_at"], str)

        # 9. Fetch Conversation Detail via GET /api/conversations/{id}
        res_get_detail = await client.get(f"/api/conversations/{conv_id}", headers=alice_headers)
        assert res_get_detail.status_code == 200, res_get_detail.text
        fetched_detail = res_get_detail.json()
        assert fetched_detail["id"] == conv_id
        assert len(fetched_detail["participants"]) == 2

        print("\nSUCCESS: All REST data fetching endpoints and schema parity checks passed!")
