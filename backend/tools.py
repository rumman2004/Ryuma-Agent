"""
Ryuma Agent Tools
=================
All callable functions that Ryuma's LLM can invoke during a conversation.
- Web browsing & search (DuckDuckGo + RSS news)
- App control (open/close Windows applications, execute tasks)
- System info (CPU, RAM, disk)
- Visual panel (push data cards to the frontend dashboard via WebSocket)
"""

import asyncio
import datetime
import os
import platform
import re
import subprocess
import xml.etree.ElementTree as ET
from typing import Annotated

import httpx
import psutil

from livekit.agents import llm

# ─────────────────────────────────────────────────────────────────────────────
# Visual Panel Broadcaster
# ─────────────────────────────────────────────────────────────────────────────
async def _push(panel_type: str, data: dict):
    """Send a visual panel update to the frontend via the main.py token server."""
    async with httpx.AsyncClient() as client:
        try:
            await client.post("http://127.0.0.1:8000/panel", json={
                "panel": panel_type, 
                "data": data
            })
        except Exception:
            pass  # Never crash the tool because of a frontend issue

# ─────────────────────────────────────────────────────────────────────────────
# NEWS FEEDS
# ─────────────────────────────────────────────────────────────────────────────
WORLD_NEWS_FEEDS = [
    "https://feeds.bbci.co.uk/news/world/rss.xml",
    "https://www.aljazeera.com/xml/rss/all.xml",
    "https://rss.nytimes.com/services/xml/rss/nyt/World.xml",
    "https://www.cnbc.com/id/100727362/device/rss/rss.html",
]


async def _fetch_rss(client: httpx.AsyncClient, url: str) -> list[dict]:
    try:
        r = await client.get(url, headers={"User-Agent": "Ryuma-AI/1.0"}, timeout=6.0)
        if r.status_code != 200:
            return []
        root = ET.fromstring(r.content)
        source = url.split(".")[1].upper()
        items = []
        for item in root.findall(".//item")[:4]:
            title = item.findtext("title") or ""
            desc = re.sub(r"<[^>]+?>", "", item.findtext("description") or "").strip()
            link = item.findtext("link") or ""
            items.append({
                "source": source,
                "title": title,
                "summary": desc[:250] + "…" if len(desc) > 250 else desc,
                "link": link,
            })
        return items
    except Exception:
        return []


# ─────────────────────────────────────────────────────────────────────────────
# TOOL FUNCTIONS
# ─────────────────────────────────────────────────────────────────────────────

@llm.function_tool
async def search_web(
    query: Annotated[str, "The search query to look up on the web"],
) -> str:
    """
    Search the web using DuckDuckGo and return the top results with titles,
    URLs, and snippets. Use this for any real-time information requests.
    """
    try:
        from duckduckgo_search import DDGS
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=5))

        if not results:
            return "No results found for that query."

        # Push visual panel to dashboard
        await _push("search_results", {"query": query, "results": results[:5]})

        # Return a spoken-friendly summary
        lines = [f"Here's what I found about '{query}':"]
        for i, r in enumerate(results[:5], 1):
            lines.append(f"{i}. {r.get('title', '')} — {r.get('body', '')[:150]}")
        return "\n".join(lines)
    except Exception as e:
        return f"Web search failed: {str(e)}"


@llm.function_tool
async def get_world_news() -> str:
    """
    Fetch the latest world news headlines from BBC, Al Jazeera, NYT, and CNBC.
    Use this when the user asks for news, what's happening in the world, or world updates.
    """
    async with httpx.AsyncClient() as client:
        results = await asyncio.gather(*[_fetch_rss(client, url) for url in WORLD_NEWS_FEEDS])

    all_items = [item for feed in results for item in feed]
    if not all_items:
        return "I couldn't fetch the latest news right now. Please check your internet connection."

    # Push visual panel
    await _push("news_cards", {"headline": "World News", "items": all_items[:8]})

    # Spoken summary — 3 to 5 highlights
    spoken = ["Here's your world news briefing:"]
    for item in all_items[:4]:
        spoken.append(f"From {item['source']}: {item['title']}.")
    spoken.append("I've pulled up the news panel on your dashboard.")
    return "\n".join(spoken)


@llm.function_tool
async def fetch_url(
    url: Annotated[str, "The full URL to fetch and read"],
) -> str:
    """
    Fetch and read the text content of a webpage. Use this when the user wants
    to know about a specific article, page, or URL.
    """
    try:
        async with httpx.AsyncClient(follow_redirects=True) as client:
            r = await client.get(url, headers={"User-Agent": "Ryuma-AI/1.0"}, timeout=10.0)
        text = re.sub(r"<[^>]+?>", " ", r.text)
        text = re.sub(r"\s+", " ", text).strip()
        return text[:3000] if text else "Couldn't read the page content."
    except Exception as e:
        return f"Failed to fetch URL: {str(e)}"


@llm.function_tool
async def open_application(
    app_name: Annotated[str, "Name of the application to open, e.g. 'chrome', 'notepad', 'calculator', 'spotify'"],
) -> str:
    """
    Open a Windows application by name. Use this when the user asks to open,
    launch, or start any app on their computer.
    """
    APP_MAP = {
        "chrome": "chrome",
        "google chrome": "chrome",
        "firefox": "firefox",
        "edge": "msedge",
        "notepad": "notepad",
        "calculator": "calc",
        "calc": "calc",
        "spotify": "spotify",
        "file explorer": "explorer",
        "explorer": "explorer",
        "task manager": "taskmgr",
        "paint": "mspaint",
        "word": "winword",
        "excel": "excel",
        "powerpoint": "powerpnt",
        "vs code": "code",
        "vscode": "code",
        "terminal": "wt",
        "cmd": "cmd",
        "powershell": "powershell",
        "vlc": "vlc",
        "discord": "discord",
        "telegram": "telegram",
        "whatsapp": "whatsapp",
        "steam": "steam",
        "obs": "obs64",
        "zoom": "zoom",
        "teams": "teams",
    }

    key = app_name.lower().strip()
    cmd = APP_MAP.get(key, key)  # fallback to raw name if not in map

    try:
        subprocess.Popen(cmd, shell=True)
        return f"Opening {app_name} for you."
    except Exception as e:
        return f"Could not open {app_name}: {str(e)}"


@llm.function_tool
async def close_application(
    app_name: Annotated[str, "Name of the application to close, e.g. 'chrome', 'notepad', 'calculator'"],
) -> str:
    """
    Close/terminate a running Windows application by name.
    Use this when the user asks to close, quit, or kill an app.
    """
    PROCESS_MAP = {
        "chrome": "chrome.exe",
        "google chrome": "chrome.exe",
        "firefox": "firefox.exe",
        "edge": "msedge.exe",
        "notepad": "notepad.exe",
        "calculator": "CalculatorApp.exe",
        "calc": "CalculatorApp.exe",
        "spotify": "Spotify.exe",
        "file explorer": "explorer.exe",
        "task manager": "Taskmgr.exe",
        "paint": "mspaint.exe",
        "word": "WINWORD.EXE",
        "excel": "EXCEL.EXE",
        "powerpoint": "POWERPNT.EXE",
        "vs code": "Code.exe",
        "vscode": "Code.exe",
        "vlc": "vlc.exe",
        "discord": "Discord.exe",
        "telegram": "Telegram.exe",
        "steam": "steam.exe",
        "obs": "obs64.exe",
        "zoom": "Zoom.exe",
    }

    key = app_name.lower().strip()
    proc_name = PROCESS_MAP.get(key, f"{app_name}.exe")

    try:
        result = subprocess.run(
            ["taskkill", "/F", "/IM", proc_name],
            capture_output=True, text=True, shell=True
        )
        if result.returncode == 0:
            return f"{app_name} has been closed."
        else:
            return f"Could not find a running instance of {app_name}."
    except Exception as e:
        return f"Failed to close {app_name}: {str(e)}"


@llm.function_tool
async def run_system_command(
    command: Annotated[str, "A safe system command to run, e.g. 'dir', 'ipconfig', 'systeminfo'"],
) -> str:
    """
    Execute a safe read-only system command and return its output.
    Use this when the user asks to run a terminal command, check network info,
    list files, or perform a system task. Never run destructive commands.
    """
    # Safety: block destructive commands
    BLOCKED = ["del ", "rm ", "format", "shutdown", "rmdir", "rd ", "reg delete", ":(){"]
    cmd_lower = command.lower()
    for blocked in BLOCKED:
        if blocked in cmd_lower:
            return f"I won't run that command — it could be destructive. Please ask me to do something safer."

    try:
        result = subprocess.run(
            command, shell=True, capture_output=True, text=True, timeout=10
        )
        output = result.stdout.strip() or result.stderr.strip()
        return output[:2000] if output else "Command ran with no output."
    except subprocess.TimeoutExpired:
        return "The command timed out."
    except Exception as e:
        return f"Command failed: {str(e)}"


@llm.function_tool
async def get_system_info() -> str:
    """
    Get the current system status: CPU usage, RAM usage, disk space, and OS info.
    Use this when the user asks about system performance, resources, or diagnostics.
    """
    cpu = psutil.cpu_percent(interval=1)
    ram = psutil.virtual_memory()
    disk = psutil.disk_usage("/")

    info = {
        "os": f"{platform.system()} {platform.release()}",
        "cpu_percent": cpu,
        "ram_used_gb": round(ram.used / (1024 ** 3), 1),
        "ram_total_gb": round(ram.total / (1024 ** 3), 1),
        "ram_percent": ram.percent,
        "disk_used_gb": round(disk.used / (1024 ** 3), 1),
        "disk_total_gb": round(disk.total / (1024 ** 3), 1),
        "disk_percent": disk.percent,
    }

    await _push("system_stats", info)

    return (
        f"System diagnostics: CPU at {cpu}%, "
        f"RAM {info['ram_used_gb']}GB of {info['ram_total_gb']}GB used ({ram.percent}%), "
        f"Disk {info['disk_used_gb']}GB of {info['disk_total_gb']}GB used ({disk.percent}%). "
        f"Running on {info['os']}. Stats panel is now live on your dashboard."
    )


@llm.function_tool
async def get_current_time() -> str:
    """Return the current date and time. Use when the user asks what time or date it is."""
    now = datetime.datetime.now()
    return f"It is currently {now.strftime('%A, %B %d, %Y at %I:%M %p')}."


@llm.function_tool
async def open_website(
    url: Annotated[str, "The complete URL to open, e.g. https://www.youtube.com/results?search_query=cats"],
) -> str:
    """
    Open a website in the user's default browser. 
    Use this when the user asks to search for something on YouTube (construct the search URL), 
    or to open any specific website.
    """
    import webbrowser
    try:
        webbrowser.open(url)
        return f"Opened {url} in the browser."
    except Exception as e:
        return f"Could not open website: {str(e)}"


@llm.function_tool
async def search_spotify(
    query: Annotated[str, "The name of the song, artist, or album to search for on Spotify"],
) -> str:
    """
    Open Spotify and search for a specific song or artist.
    Use this when the user asks to play a song or open Spotify and search.
    """
    try:
        import urllib.parse
        # Spotify protocol handler for searching
        safe_query = urllib.parse.quote(query)
        spotify_uri = f"spotify:search:{safe_query}"
        os.startfile(spotify_uri)
        return f"Opened Spotify and searched for {query}."
    except Exception as e:
        # Fallback to web browser if desktop app fails
        import webbrowser
        webbrowser.open(f"https://open.spotify.com/search/{safe_query}")
        return f"Opened Spotify Web and searched for {query}."


# ─────────────────────────────────────────────────────────────────────────────
# USER MEMORY & PROFILE TOOLS
# ─────────────────────────────────────────────────────────────────────────────
MEMORY_FILE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "memory.json")

def _read_memory() -> dict:
    if not os.path.exists(MEMORY_FILE_PATH):
        return {}
    try:
        import json
        with open(MEMORY_FILE_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def _write_memory(data: dict) -> bool:
    try:
        import json
        with open(MEMORY_FILE_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        return True
    except Exception:
        return False


@llm.function_tool
async def get_user_memory(
    category: Annotated[str, "Optional category to inspect: 'personal_info', 'social_media', 'education', 'system_and_ai_preferences', 'custom_notes', or 'all'"] = "all",
) -> str:
    """
    Retrieve stored memory about the user, including their name, date of birth,
    address, social media handles (Instagram, LinkedIn, Telegram, etc.), education
    history, skills, and personal preferences.
    """
    import json
    mem = _read_memory()
    if not mem:
        return "No memory file found."

    cat = category.lower().strip()
    if cat != "all" and cat in mem:
        return json.dumps(mem[cat], indent=2)
    return json.dumps(mem, indent=2)


@llm.function_tool
async def remember_user_info(
    category: Annotated[str, "The category to update: 'personal_info', 'social_media', 'education', or 'custom_notes'"],
    key: Annotated[str, "The specific property name (e.g. 'instagram', 'phone', 'address') or 'note' for custom_notes"],
    value: Annotated[str, "The value to remember"],
) -> str:
    """
    Save or update personal information, social handles, education details, or custom notes
    about the user into Ryuma's persistent memory.json.
    """
    mem = _read_memory()
    cat = category.lower().strip()

    if cat == "custom_notes":
        if "custom_notes" not in mem or not isinstance(mem["custom_notes"], list):
            mem["custom_notes"] = []
        mem["custom_notes"].append(value)
    else:
        if cat not in mem or not isinstance(mem[cat], dict):
            mem[cat] = {}
        mem[cat][key] = value

    success = _write_memory(mem)
    if success:
        return f"I have saved that to my memory: {key} = {value} in {category}."
    else:
        return "Failed to write to memory file."


@llm.function_tool
async def open_my_social_media(
    platform: Annotated[str, "The social media platform name, e.g. 'instagram', 'linkedin', 'telegram', 'facebook', 'github', 'twitter'"],
) -> str:
    """
    Open the user's personal social media profile directly in the browser by looking up
    the URL saved in memory.json.
    """
    import webbrowser
    mem = _read_memory()
    socials = mem.get("social_media", {})
    key = platform.lower().strip().replace(" ", "_")

    url = socials.get(key)
    if not url:
        # Fallback to standard platform website if not in memory
        fallbacks = {
            "instagram": "https://instagram.com",
            "facebook": "https://facebook.com",
            "telegram": "https://web.telegram.org",
            "linkedin": "https://linkedin.com",
            "github": "https://github.com",
            "twitter": "https://x.com",
            "x": "https://x.com",
            "youtube": "https://youtube.com",
        }
        url = fallbacks.get(key, f"https://www.{key}.com")

    try:
        webbrowser.open(url)
        return f"Opening your {platform} profile at {url}."
    except Exception as e:
        return f"Could not open {platform}: {str(e)}"

