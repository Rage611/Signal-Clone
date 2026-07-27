from app.ws.protocol import WSMessage


class ConnectionManager:
    async def connect(self, websocket, user_id: str):
        raise NotImplementedError("ConnectionManager.connect is not implemented yet.")

    async def disconnect(self, websocket, user_id: str):
        raise NotImplementedError("ConnectionManager.disconnect is not implemented yet.")

    async def broadcast_to_conversation(self, conversation_id: str, message: WSMessage):
        raise NotImplementedError("ConnectionManager.broadcast_to_conversation is not implemented yet.")

    async def send_to_user(self, user_id: str, message: WSMessage):
        raise NotImplementedError("ConnectionManager.send_to_user is not implemented yet.")
