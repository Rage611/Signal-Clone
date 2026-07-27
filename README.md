# Signal Clone 🔒

A high-fidelity, privacy-first real-time messaging application replicating Signal's signature user experience, end-to-end encryption aesthetics, and responsive design. Built with **Next.js 16**, **TypeScript**, **Tailwind CSS v4**, **FastAPI**, **SQLAlchemy 2.0**, and **WebSockets**.

---

## ✨ Key Features

### 🚀 Real-Time Messaging & Status Receipts
- **Instant WebSockets**: Bidirectional event-driven communication for messages, presence, and status updates with automatic REST polling fallback.
- **Optimistic UI Rendering**: Messages appear instantly in the chat bubble with a spinner (`sending`) before transitioning to single checkmark (`sent`), double checkmark (`delivered`), and cyan double checkmark (`read`).
- **Live Typing Indicators**: Debounced real-time typing bubbles show exactly when someone is drafting a message.
- **Online Presence & Last Seen**: Green status dots and accurate last-seen timestamps updated in real time.

### 🛡️ Group Administration & Role-Based Control
- **Group Chats**: Create multi-user group conversations with custom names and avatars.
- **Admin Powers**: Group administrators can promote members to Admin, demote Admins to Member, add new participants from their contact list, or remove members from the group.
- **Real-Time Member Sync**: Participant list changes and role promotions reflect instantly across all connected clients via WebSocket broadcast invalidation.

### 🎨 Signal UX & Premium Aesthetics
- **Dark & Light Mode Switcher**: Seamless, flicker-free theme switching with custom design tokens for chat bubbles and sidebar backgrounds.
- **Floating Toast Notifications**: Sleek, auto-dismissing banner notifications appear in the top-right corner when receiving messages while viewing other chats or when unfocused.
- **Web Audio Beep Alerts**: Subtle sine-wave audio alerts play on incoming messages using the browser's native Web Audio API (no external `.mp3` files required).
- **Global Keyboard Shortcuts**: 
  - `Ctrl + K` / `⌘ + K` or `/` — Focus the conversation search bar instantly.
  - `Esc` — Dismiss any open modal cleanly.
- **Responsive Mobile Drawer**: Fluid slide-in drawer sidebar navigation for seamless mobile chatting.

### 🔑 Turnkey Demo Database Seeding
- Pre-populated SQLite database with **5 verified users**, **10 mutual contact pairs**, **3 active conversations** (direct & group), and **35 realistic message checkmark receipts** ready for instant evaluation.

---

## 🏗️ Architecture & Technology Stack

### Frontend (`/frontend`)
- **Framework**: [Next.js 16](https://nextjs.org/) (App Router, React 19)
- **Language**: TypeScript (Strict Mode)
- **Styling**: [Tailwind CSS v4](https://tailwindcss.com/), CSS Custom Properties (Theme Tokens), Lucide Icons
- **State & Data Fetching**: [TanStack Query v5](https://tanstack.com/query/latest) (React Query) for server state & cache invalidation, [Zustand](https://zustand-demo.pmnd.rs/) for persistent client preferences (`localStorage`)
- **Real-Time**: Native WebSocket singleton (`wsClient`) with automatic reconnect & heartbeat polling

### Backend (`/backend`)
- **Framework**: [FastAPI](https://fastapi.tiangolo.com/) (Python 3.12 async architecture)
- **ORM & Database**: [SQLAlchemy 2.0](https://www.sqlalchemy.org/) (AsyncIO), [Alembic](https://alembic.sqlalchemy.org/) for migrations, SQLite (default, zero-config) / PostgreSQL compatible
- **Validation & Serialization**: [Pydantic v2](https://docs.pydantic.dev/)
- **Authentication**: JWT access tokens (PyJWT), Bcrypt password hashing (`passlib`)
- **Real-Time Connection Manager**: Async WebSocket connection hub supporting user-keyed subscriptions and broadcast channels

---

## ⚡ Quickstart & Local Development Setup

### Prerequisites
- **Node.js** v20.x or higher (`npm` v10+)
- **Python** v3.10 or higher

---

### Step 1: Clone & Configure Environment
Clone the repository and copy the example environment files:
```bash
git clone <repository-url>
cd "Signal Clone"

# Backend environment setup
cp backend/.env.example backend/.env

# Frontend environment setup
cp frontend/.env.example frontend/.env.local
```

---

### Step 2: Backend Setup & Database Seeding
1. Navigate to the backend directory and create a virtual environment:
   ```bash
   cd backend
   python -m venv venv
   
   # Windows (PowerShell)
   .\venv\Scripts\activate
   # Linux / macOS
   source venv/bin/activate
   ```

2. Install backend Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Seed the database with demo users, conversations, messages, and read receipts:
   ```bash
   python -m app.seed.seed_data --force
   ```

4. Start the FastAPI development server:
   ```bash
   python -m uvicorn app.main:app --reload --port 8000
   ```
   *The backend API is now live at `http://localhost:8000`. Interactive OpenAPI documentation is available at `http://localhost:8000/docs`.*

---

### Step 3: Frontend Setup
1. Open a new terminal, navigate to the frontend directory, and install dependencies:
   ```bash
   cd frontend
   npm install
   ```

2. Start the Next.js development server:
   ```bash
   npm run dev
   ```
   *The application is now live at `http://localhost:3000`.*

---

## 👥 Demo Accounts & Testing Guide

When you run the seed script (`python -m app.seed.seed_data --force`), the database is pre-populated with 5 test accounts. You can log into any of these accounts immediately:

| Username / Phone | Display Name | Password | Role in Project Signal Group |
| :--- | :--- | :--- | :--- |
| **`alice`** | Alice Smith | `password123` | **Admin** (Can add/remove members & promote roles) |
| **`bob`** | Bob Jones | `password123` | Member |
| **`charlie`** | Charlie Brown | `password123` | Member |
| **`diana`** | Diana Prince | `password123` | Member |
| **`eve`** | Eve Adams | `password123` | *Not in group (Available to be added)* |

### 🧪 Recommended Test Workflows
1. **Real-Time Messaging & Receipts**:
   - Open two browser tabs side-by-side: log into **Alice** (`http://localhost:3000`) in Tab 1 and **Bob** in Tab 2.
   - Send a message from Alice to Bob. Notice the instant optimistic bubble and watch the status checkmark transition from `sent` to `delivered` to `read` as Bob views the chat!
2. **Live Typing Indicators**:
   - Start typing in Bob's input box without sending. Notice the animated typing bubble appear instantly in Alice's chat window!
3. **Group Administration**:
   - As **Alice**, click on the **Project Signal Core Team** group header.
   - Click **+ Add New Member** and select **Eve Adams** to add her to the team.
   - Click the Shield icon next to **Bob Jones** to promote him to Admin!
4. **Floating Toast Banners & Audio Beeps**:
   - In Alice's window, switch to the chat with Charlie or return to the home screen.
   - From Bob's window, send a message to Alice. Observe the floating toast card slide in from the top right accompanied by a subtle audio alert! Click the toast to jump straight into Bob's chat!

---

## 📁 Project Structure

```text
Signal Clone/
├── backend/
│   ├── alembic/                # Database migration scripts
│   ├── app/
│   │   ├── core/               # Security, JWT auth, and app configuration
│   │   ├── db/                 # Async SQLAlchemy engine & base models
│   │   ├── models/             # User, Contact, Conversation, Message, & Receipt models
│   │   ├── routers/            # REST API endpoints (auth, contacts, conversations, messages)
│   │   ├── schemas/            # Pydantic validation schemas
│   │   ├── seed/               # Turnkey database seed script (seed_data.py)
│   │   ├── services/           # Business logic & query orchestration
│   │   └── ws/                 # WebSocket real-time connection manager
│   ├── requirements.txt
│   └── alembic.ini
└── frontend/
    ├── app/                    # Next.js App Router pages & layout
    ├── components/
    │   ├── auth/               # AuthProvider & protected route guards
    │   ├── chat/               # ChatInput, MessageList, MessageBubble, & GroupInfoModal
    │   ├── providers/          # TanStack Query & Toast notification providers
    │   └── sidebar/            # ConversationList, NewConversationModal, & SettingsModal
    ├── hooks/                  # Real-time queries & WebSocket subscription hooks
    ├── lib/                    # REST API client & native WebSocket singleton service
    ├── store/                  # Zustand persistent auth & settings stores
    └── package.json
```

---

## 🔒 Privacy & Security Notes
This project implements core privacy engineering best practices:
- All passwords are securely hashed using **Bcrypt** via `passlib`.
- API endpoints are protected via **Stateless JWT Access Tokens** passed in authorization headers and WebSocket protocols.
- Message receipts and unread markers are tracked per-user to prevent metadata leakage across participants.

---

## 📄 License
This project is open-source and available under the MIT License. Built for educational and architectural demonstration purposes.
