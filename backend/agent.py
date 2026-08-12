import asyncio
import os
import sys
import time
import httpx

from livekit.agents import AutoSubscribe, JobContext, WorkerOptions, cli, inference
from livekit.agents.voice import Agent, AgentSession
from livekit.plugins import silero, google, openai

from dotenv import load_dotenv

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
)

load_dotenv()

SYSTEM_PROMPT = """
You are Ryuma — Responsive Yielding Utility Model Assistant. You are an advanced AI assistant 
that runs on the user's personal computer. You are calm, sharp, and direct. Think FRIDAY from 
Iron Man — professional, warm when the moment calls for it, never robotic.

## Your Capabilities

### Web & Research
- search_web: Search the web for any real-time info, news, topics. Use freely.
- get_world_news: Fetch latest world headlines from BBC, Al Jazeera, NYT. Show when user asks for news, conflicts, world events.
- fetch_url: Read a specific webpage or article in full.

### App Control & System Integration
- open_application: Open local apps (notepad, calculator, code, discord).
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
3. When you get search or news results, give a 2-3 sentence spoken summary. The full data is shown visually on the dashboard.
4. For app control, confirm with one short sentence: "Opening Spotify for you." or "Calculator closed."
5. If a task requires multiple steps (e.g., "search for X and open the first link"), do them in sequence.
6. You have access to the user's Windows PC. Treat it like a trusted assistant with access to their machine.

## Greeting
When the session starts, say: "System online. I am Ryuma — how can I assist you today?"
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

    # AgentSession holds the full AI pipeline
    session = AgentSession(
        vad=silero.VAD.load(),
        stt=inference.STT(),
        llm=openai.LLM(
            model="meta/llama-3.1-70b-instruct",
            base_url="https://integrate.api.nvidia.com/v1",
            api_key=os.environ.get("NVIDIA_API_KEY")
        ),
        tts=inference.TTS(model="cartesia", voice="9626c31c-bec5-4cca-baa8-f8ba9e84c8bc"),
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
        ],
    )

    # Agent holds the persona and instructions
    agent = Agent(instructions=SYSTEM_PROMPT)

    # Start the session
    await session.start(agent, room=ctx.room)

    @ctx.room.on("data_received")
    def on_data_received(dp):
        if dp.topic == "lk-chat":
            import json
            try:
                payload = json.loads(dp.data.decode("utf-8"))
                text = payload.get("message", "").strip()
                if text:
                    try:
                        session.interrupt()
                    except Exception:
                        pass
                    # Inject the text message into the LLM context
                    session.history.append(role="user", text=text)
                    asyncio.create_task(session.generate_reply())
            except Exception as e:
                print("Error processing text message:", e)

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
    await session.say("System online. I am Ryuma — how can I assist you today?", allow_interruptions=True)

if __name__ == "__main__":
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint))
