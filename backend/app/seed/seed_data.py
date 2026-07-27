import asyncio
from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from app.db.session import engine, async_session_maker
from app.db.base import Base
from app.core.security import hash_secret
from app.models.user import User
from app.models.contact import Contact
from app.models.conversation import Conversation, ConversationType
from app.models.conversation_participant import ConversationParticipant, ParticipantRole
from app.models.message import Message
from app.models.message_receipt import MessageReceipt, ReceiptStatus


async def seed(force: bool = False):
    print("=== SEEDING SIGNAL CLONE DATABASE ===")
    
    # 1. Create tables if not existing (or drop and recreate if force=True)
    async with engine.begin() as conn:
        if force:
            print("[WARN] --force flag detected. Dropping existing tables...")
            await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    async with async_session_maker() as db:
        # Check if users already seeded (unless force is True)
        if not force:
            existing_users = await db.execute(select(User))
            if existing_users.scalars().first() is not None:
                print("[INFO] Database already contains data. Skipping seed. (Use --force to re-seed)")
                return


        now = datetime.now(timezone.utc)
        pwd_hash = hash_secret("password123")

        # 2. Create 5 pre-verified Users
        users_data = [
            {"phone_or_username": "alice", "display_name": "Alice Smith", "avatar_url": "https://api.dicebear.com/7.x/avataaars/svg?seed=Alice"},
            {"phone_or_username": "bob", "display_name": "Bob Jones", "avatar_url": "https://api.dicebear.com/7.x/avataaars/svg?seed=Bob"},
            {"phone_or_username": "charlie", "display_name": "Charlie Brown", "avatar_url": "https://api.dicebear.com/7.x/avataaars/svg?seed=Charlie"},
            {"phone_or_username": "diana", "display_name": "Diana Prince", "avatar_url": "https://api.dicebear.com/7.x/avataaars/svg?seed=Diana"},
            {"phone_or_username": "eve", "display_name": "Eve Adams", "avatar_url": "https://api.dicebear.com/7.x/avataaars/svg?seed=Eve"},
        ]

        users = []
        for u in users_data:
            user = User(
                phone_or_username=u["phone_or_username"],
                display_name=u["display_name"],
                avatar_url=u["avatar_url"],
                password_hash=pwd_hash,
                is_verified=True,
                is_online=True,
                last_seen_at=now,
            )
            db.add(user)
            users.append(user)

        await db.flush()
        print(f"[OK] Seeded {len(users)} users.")

        user_map = {u.phone_or_username: u for u in users}

        # 3. Create Mutual Contacts
        contacts_pairs = [
            ("alice", "bob"),
            ("bob", "alice"),
            ("alice", "charlie"),
            ("charlie", "alice"),
            ("bob", "charlie"),
            ("charlie", "bob"),
            ("diana", "eve"),
            ("eve", "diana"),
            ("alice", "diana"),
            ("diana", "alice"),
        ]

        for owner, target in contacts_pairs:
            db.add(Contact(owner_id=user_map[owner].id, contact_user_id=user_map[target].id))

        await db.flush()
        print(f"[OK] Seeded {len(contacts_pairs)} contact connections.")

        # 4. Create 2 Direct Conversations & 1 Group Conversation
        
        # Conv 1: Direct between Alice and Bob
        conv_alice_bob = Conversation(
            type=ConversationType.DIRECT,
            created_by=user_map["alice"].id,
            created_at=now - timedelta(days=2),
        )
        db.add(conv_alice_bob)
        await db.flush()

        part_alice_1 = ConversationParticipant(conversation_id=conv_alice_bob.id, user_id=user_map["alice"].id, role=ParticipantRole.MEMBER)
        part_bob_1 = ConversationParticipant(conversation_id=conv_alice_bob.id, user_id=user_map["bob"].id, role=ParticipantRole.MEMBER)
        db.add_all([part_alice_1, part_bob_1])

        # Conv 2: Direct between Alice and Charlie
        conv_alice_charlie = Conversation(
            type=ConversationType.DIRECT,
            created_by=user_map["alice"].id,
            created_at=now - timedelta(days=1),
        )
        db.add(conv_alice_charlie)
        await db.flush()

        part_alice_2 = ConversationParticipant(conversation_id=conv_alice_charlie.id, user_id=user_map["alice"].id, role=ParticipantRole.MEMBER)
        part_charlie_2 = ConversationParticipant(conversation_id=conv_alice_charlie.id, user_id=user_map["charlie"].id, role=ParticipantRole.MEMBER)
        db.add_all([part_alice_2, part_charlie_2])

        # Conv 3: Group "Project Signal" (Alice [Admin], Bob [Member], Charlie [Member], Diana [Member])
        conv_group = Conversation(
            type=ConversationType.GROUP,
            name="Project Signal Core Team",
            avatar_url="https://api.dicebear.com/7.x/identicon/svg?seed=SignalGroup",
            created_by=user_map["alice"].id,
            created_at=now - timedelta(hours=12),
        )
        db.add(conv_group)
        await db.flush()

        part_g_alice = ConversationParticipant(conversation_id=conv_group.id, user_id=user_map["alice"].id, role=ParticipantRole.ADMIN)
        part_g_bob = ConversationParticipant(conversation_id=conv_group.id, user_id=user_map["bob"].id, role=ParticipantRole.MEMBER)
        part_g_charlie = ConversationParticipant(conversation_id=conv_group.id, user_id=user_map["charlie"].id, role=ParticipantRole.MEMBER)
        part_g_diana = ConversationParticipant(conversation_id=conv_group.id, user_id=user_map["diana"].id, role=ParticipantRole.MEMBER)
        db.add_all([part_g_alice, part_g_bob, part_g_charlie, part_g_diana])

        await db.flush()
        print("[OK] Seeded 3 conversations.")

        # 5. Add Messages with staggered timestamps
        
        # Messages in Alice <-> Bob (6 messages)
        msgs_alice_bob = []
        base_time_1 = now - timedelta(hours=5)
        texts_1 = [
            ("alice", "Hey Bob, did you check the Signal Clone design docs?"),
            ("bob", "Hi Alice! Yes, I read through the database schema."),
            ("alice", "Awesome! Everything looks solid for SQLAlchemy 2.0."),
            ("bob", "Indeed. Are we implementing WebSockets next?"),
            ("alice", "Yep! Real-time messaging and status receipts coming right up."),
            ("bob", "Sounds great. Catch you later!"),
        ]

        for idx, (sender, text) in enumerate(texts_1):
            msg = Message(
                conversation_id=conv_alice_bob.id,
                sender_id=user_map[sender].id,
                content=text,
                created_at=base_time_1 + timedelta(minutes=idx * 5),
            )
            db.add(msg)
            msgs_alice_bob.append(msg)

        # Messages in Alice <-> Charlie (5 messages)
        msgs_alice_charlie = []
        base_time_2 = now - timedelta(hours=3)
        texts_2 = [
            ("charlie", "Hey Alice, welcome to the Signal Clone workspace."),
            ("alice", "Thanks Charlie! Looking forward to pair programming."),
            ("charlie", "Let me know if you need any seed data or API testing."),
            ("alice", "Will do! Running integration tests right now."),
            ("charlie", "Awesome, let me know if all tests pass."),
        ]

        for idx, (sender, text) in enumerate(texts_2):
            msg = Message(
                conversation_id=conv_alice_charlie.id,
                sender_id=user_map[sender].id,
                content=text,
                created_at=base_time_2 + timedelta(minutes=idx * 10),
            )
            db.add(msg)
            msgs_alice_charlie.append(msg)

        # Messages in Group "Project Signal" (8 messages)
        msgs_group = []
        base_time_3 = now - timedelta(hours=1)
        texts_3 = [
            ("alice", "Welcome everyone to Project Signal Core Team!"),
            ("bob", "Hey everyone! Glad to be here."),
            ("charlie", "Hello team! Excited to build this monorepo."),
            ("diana", "Hi team! Diana reporting in."),
            ("alice", "Our DB layer and REST endpoints for contacts and conversations are now live."),
            ("bob", "I can see the unread counts working nicely."),
            ("charlie", "Group management routes are looking super clean too."),
            ("diana", "Ready for WebSocket real-time messaging next!"),
        ]

        for idx, (sender, text) in enumerate(texts_3):
            msg = Message(
                conversation_id=conv_group.id,
                sender_id=user_map[sender].id,
                content=text,
                created_at=base_time_3 + timedelta(minutes=idx * 2),
            )
            db.add(msg)
            msgs_group.append(msg)

        await db.flush()
        print("[OK] Seeded 19 messages across conversations.")

        # Set last_read_message_id for some participants to simulate read/unread state
        part_alice_1.last_read_message_id = msgs_alice_bob[-1].id  # Alice read all in direct 1
        part_bob_1.last_read_message_id = msgs_alice_bob[2].id     # Bob has unread messages in direct 1

        part_alice_2.last_read_message_id = msgs_alice_charlie[-1].id  # Alice read all in direct 2
        part_charlie_2.last_read_message_id = msgs_alice_charlie[2].id # Charlie has unread in direct 2

        part_g_alice.last_read_message_id = msgs_group[-1].id      # Alice read all in group
        part_g_bob.last_read_message_id = msgs_group[4].id         # Bob has 3 unread in group
        part_g_charlie.last_read_message_id = msgs_group[2].id     # Charlie has 5 unread in group
        part_g_diana.last_read_message_id = None                   # Diana has all unread in group

        await db.commit()
        print("[OK] Set participant last_read_message_id markers for unread counts.")

        # 6. Seed MessageReceipt records for realistic checkmark statuses
        receipts = []
        for msg in msgs_alice_bob:
            recipient_id = user_map["bob"].id if msg.sender_id == user_map["alice"].id else user_map["alice"].id
            last_read = part_bob_1.last_read_message_id if recipient_id == user_map["bob"].id else part_alice_1.last_read_message_id
            status = ReceiptStatus.READ if (last_read and msg.id <= last_read) else ReceiptStatus.DELIVERED
            receipts.append(MessageReceipt(message_id=msg.id, user_id=recipient_id, status=status, updated_at=now))

        for msg in msgs_alice_charlie:
            recipient_id = user_map["charlie"].id if msg.sender_id == user_map["alice"].id else user_map["alice"].id
            last_read = part_charlie_2.last_read_message_id if recipient_id == user_map["charlie"].id else part_alice_2.last_read_message_id
            status = ReceiptStatus.READ if (last_read and msg.id <= last_read) else ReceiptStatus.DELIVERED
            receipts.append(MessageReceipt(message_id=msg.id, user_id=recipient_id, status=status, updated_at=now))

        for msg in msgs_group:
            for member in [part_g_alice, part_g_bob, part_g_charlie, part_g_diana]:
                if member.user_id == msg.sender_id:
                    continue
                last_read = member.last_read_message_id
                status = ReceiptStatus.READ if (last_read and msg.id <= last_read) else ReceiptStatus.DELIVERED
                receipts.append(MessageReceipt(message_id=msg.id, user_id=member.user_id, status=status, updated_at=now))

        db.add_all(receipts)
        await db.commit()
        print(f"[OK] Seeded {len(receipts)} message receipt checkmarks.")

    print("\n============================================================")
    print("SEEDED USERS & CREDENTIALS (All passwords: 'password123')")
    print("============================================================")
    for u in users_data:
        print(f"  - Username/Phone: {u['phone_or_username']:<10} | Name: {u['display_name']:<15} | Password: password123")
    print("============================================================")


if __name__ == "__main__":
    import sys
    force_flag = "--force" in sys.argv
    if force_flag:
        print("[WARN] --force flag detected. Database tables will be re-created from scratch.")
    asyncio.run(seed(force=force_flag))

