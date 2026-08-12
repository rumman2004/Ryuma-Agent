from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request
from fastapi.middleware.cors import CORSMiddleware
from livekit import api
import os
import uuid
import json
from dotenv import load_dotenv
import tools as ryuma_tools

load_dotenv()

app = FastAPI(title="Ryuma Core", description="Token server for LiveKit")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Visual Panel WebSocket Manager ───────────────────────────────────────────
class VisualConnectionManager:
    def __init__(self):
        self.active: list[WebSocket] = []

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active.append(ws)

    def disconnect(self, ws: WebSocket):
        if ws in self.active:
            self.active.remove(ws)

    async def broadcast(self, message: dict):
        dead = []
        for ws in self.active:
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)

visual_manager = VisualConnectionManager()

visual_manager = VisualConnectionManager()


@app.get("/")
def read_root():
    return {"status": "Ryuma Core Token Server Online"}

@app.post("/panel")
async def receive_panel_data(request: Request):
    """Receive panel updates from agent.py or tools.py and broadcast to frontend."""
    data = await request.json()
    await visual_manager.broadcast({
        "type": "visual_panel",
        "panel": data.get("panel"),
        "data": data.get("data")
    })
    return {"success": True}

@app.get("/token")
async def get_token(room: str = None, identity: str = None):
    if not room:
        room = f"ryuma-session-{uuid.uuid4().hex[:8]}"
    if not identity:
        identity = f"user-{uuid.uuid4().hex[:8]}"
        
    token = api.AccessToken() \
        .with_identity(identity) \
        .with_name("User") \
        .with_grants(api.VideoGrants(
            room_join=True,
            room=room,
        ))
    
    return {
        "token": token.to_jwt(),
        "url": os.getenv("LIVEKIT_URL")
    }

@app.websocket("/ws/visual")
async def visual_websocket(websocket: WebSocket):
    """WebSocket endpoint for real-time visual panel updates from Ryuma's tools."""
    await visual_manager.connect(websocket)
    try:
        while True:
            # Keep connection alive — frontend sends pings
            await websocket.receive_text()
    except WebSocketDisconnect:
        visual_manager.disconnect(websocket)

