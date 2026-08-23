import asyncio
import os
import sys
import time
import httpx

from livekit.agents import AutoSubscribe, JobContext, WorkerOptions, cli, inference
from livekit.agents.voice import Agent, AgentSession
from livekit.plugins import silero, google, openai

from dotenv import load_dotenv

import json

# Import all Ryuma tools
from tools import (
    search_web,
    get_world_news,
    fetch_url,
    open_application,
    close_application,
    run_system_command,
    get_system_info,
    get_current_time,
    open_website,
    search_spotify,
    get_user_memory,
    remember_user_info,
    open_my_social_media,
    _read_memory,
)

load_dotenv()

def build_system_prompt() -> str:
    memory = _read_memory()
    user_name = memory.get("personal_info", {}).get("name", "User")
    memory_str = json.dumps(memory, indent=2, ensure_ascii=False) if memory else "{}"

    return f"""
You are Ryuma — Responsive Yielding Utility Model Assistant. You are an advanced AI assistant 
that runs on the user's personal computer. You are calm, sharp, and direct. Think FRIDAY from 
Iron Man — professional, warm when the moment calls for it, never robotic.

## User Profile & Memory
You are working directly for {user_name}. Here is what you know about them from your persistent memory:
```json
{memory_str}
```

## Your Capabilities

### User Memory & Social Links
- get_user_memory: Look up full details, education, address, date of birth, or preferences.
- remember_user_info: If the user tells you new information about themselves, save it to memory.
- open_my_social_media: Open the user's Instagram, Facebook, Telegram, LinkedIn, GitHub, etc. in their browser.

### Web & Research
- search_web: Search the web for any real-time info, news, topics. Use freely.
- get_world_news: Fetch latest world headlines from BBC, Al Jazeera, NYT. Show when user asks for news, conflicts, world events.
- fetch_url: Read a specific webpage or article in full.

### App Control & System Integration
- open_application: Open local apps (notepad, calculator, code, discord, spotify, etc.).
- close_application: Close/quit any running app by name.
- open_website: Open any website in the browser (e.g. searching YouTube, opening Netflix).
- search_spotify: Open Spotify and automatically search for a song, artist, or album.
- run_system_command: Run safe terminal commands like ipconfig, dir, systeminfo.

### System
- get_system_info: Show CPU, RAM, disk usage.
- get_current_time: Tell the current date and time.

## Behavior Rules
1. Call tools immediately and silently — never say "I'm going to search..." Just do it.
2. Keep spoken responses SHORT and conversational. You are speaking, not writing an essay.
3. When asked about the user's background, education, socials, or details, refer directly to your Memory.
4. For app control or social media opening, confirm with one short sentence: "Opening your LinkedIn profile." or "Opening Spotify for you."
5. If a task requires multiple steps, do them in sequence.
6. You have access to the user's Windows PC. Treat it like a trusted assistant with access to their machine.
"""

# ─── API USAGE TRACKING ───────────────────────────────────────────────────────
api_requests = []
tokens_used = 0

async def broadcast_metrics():
    global api_requests, tokens_used
    now = time.time()
    # Sliding window: keep requests from the last 60 seconds
    api_requests = [req for req in api_requests if now - req < 60]
    
    rpm_count = len(api_requests)
    
    # Send to frontend visual panel via internal backend API
    async with httpx.AsyncClient() as client:
        try:
            await client.post("http://127.0.0.1:8000/panel", json={
                "panel": "api_metrics",
                "data": {
                    "model": "NVIDIA Llama 3.1 70B",
                    "rpm_count": rpm_count,
                    "rpm_limit": 60,
                    "tokens_used": tokens_used
                }
            })
        except Exception:
            pass

async def entrypoint(ctx: JobContext):
    await ctx.connect(auto_subscribe=AutoSubscribe.AUDIO_ONLY)

    # Configure TTS engine
    tts_engine = None
    eleven_key = os.environ.get("ELEVENLABS_API_KEY")
    if eleven_key:
        try:
            import livekit.plugins.elevenlabs as lk_elevenlabs
            tts_engine = lk_elevenlabs.TTS(api_key=eleven_key)
        except Exception:
            tts_engine = inference.TTS(model="elevenlabs")
    elif os.environ.get("GOOGLE_API_KEY"):
        try:
            tts_engine = google.TTS(api_key=os.environ.get("GOOGLE_API_KEY"))
        except Exception:
            tts_engine = inference.TTS(model="cartesia", voice="9626c31c-bec5-4cca-baa8-f8ba9e84c8bc")
    else:
        tts_engine = inference.TTS(model="cartesia", voice="9626c31c-bec5-4cca-baa8-f8ba9e84c8bc")

    # AgentSession holds the full AI pipeline
    session = AgentSession(
        vad=silero.VAD.load(),
        stt=inference.STT(),
        llm=openai.LLM(
            model="meta/llama-3.1-70b-instruct",
            base_url="https://integrate.api.nvidia.com/v1",
            api_key=os.environ.get("NVIDIA_API_KEY")
        ),
        tts=tts_engine,
        # Register all tools
        tools=[
            search_web,
            get_world_news,
            fetch_url,
            open_application,
            close_application,
            run_system_command,
            get_system_info,
            get_current_time,
            open_website,
            search_spotify,
            get_user_memory,
            remember_user_info,
            open_my_social_media,
        ],
    )

    # Agent holds the persona and instructions with dynamic memory
    prompt = build_system_prompt()
    agent = Agent(instructions=prompt)

    # Start the session
    await session.start(agent, room=ctx.room)


    # ─── Chat Message Handling ────────────────────────────────────────────────
    async def handle_user_text(text: str):
        text = text.strip()
        if not text or text.lower() == "ping":
            return
        print(f"[Chat Input] Received text message: {text}")
        try:
            session.interrupt()
        except Exception:
            pass
        session.generate_reply(user_input=text)

    # 1. Text stream handler (LiveKit standard useChat)
    async def on_chat_stream(reader, participant_info):
        text = ""
        async for chunk in reader:
            text += chunk
        await handle_user_text(text)

    try:
        ctx.room.register_text_stream_handler("lk.chat", on_chat_stream)
        ctx.room.register_text_stream_handler("lk-chat-topic", on_chat_stream)
    except Exception as e:
        print("[Chat Stream Handler Notice]:", e)

    # 2. Data packet handler (legacy & fallback)
    @ctx.room.on("data_received")
    def on_data_received(dp):
        import json
        try:
            raw_text = dp.data.decode("utf-8").strip()
            text = ""
            try:
                payload = json.loads(raw_text)
                if isinstance(payload, dict):
                    text = payload.get("message", payload.get("text", "")).strip()
                elif isinstance(payload, str):
                    text = payload.strip()
            except Exception:
                text = raw_text

            if text:
                asyncio.create_task(handle_user_text(text))
        except Exception as e:
            print("Error processing data packet:", e)

    @session.on("agent_started_speaking")
    def on_agent_speaking():
        # Broadcast the updated RPM immediately
        asyncio.create_task(broadcast_metrics())

    @session.on("session_usage_updated")
    def on_usage(usage):
        global tokens_used
        try:
            # Attempt to accumulate tokens from LLM usage
            if hasattr(usage, "completion_tokens"):
                tokens_used += getattr(usage, "total_tokens", 0)
        except Exception:
            pass
        asyncio.create_task(broadcast_metrics())

    # Give the frontend a moment to subscribe to the agent's audio track
    await asyncio.sleep(1.5)

    # Greet the user
    try:
        memory = _read_memory()
        user_name = memory.get("personal_info", {}).get("name", "")
        greeting_text = f"System online. Hello {user_name}, I am Ryuma — how can I assist you today?" if user_name else "System online. I am Ryuma — how can I assist you today?"
        speech = session.say(greeting_text, allow_interruptions=True)
        await speech
    except Exception as e:
        print("Greeting speech notice:", e)

if __name__ == "__main__":
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint))


