# Ryuma Agent 🤖

**Ryuma (Responsive Yielding Utility Model Assistant)** is an advanced, AI-powered assistant designed to run on your personal computer. Combining voice-activated conversational abilities with deep local system integration, Ryuma can control local applications, search the web, fetch world news, and much more.

![Ryuma Agent](frontend/src/app/Ryuma.jpg)

## 🌟 Features

- **🗣️ Natural Voice Conversation:** Powered by LiveKit and high-performance LLMs (NVIDIA Llama 3.1 70B) for real-time, low-latency conversational AI.
- **💻 Local PC Control:** Open/close applications, run system commands, check system health (CPU, RAM, Disk).
- **🌐 Web & Research:** Search the web, fetch top headlines, and read specific URLs.
- **🎵 Media Integration:** Open Spotify and automatically search for your favorite songs, artists, or albums.
- **📊 Real-time Dashboard:** A sleek Next.js frontend that displays AI API usage metrics, tokens used, and visual summaries of search results.

---

## 🛠️ Tech Stack

- **Backend:** Python, FastAPI, LiveKit Agents Framework
- **Frontend:** Next.js (React), Tailwind CSS
- **AI Models:** NVIDIA NIM (Llama 3), various plugins (Silero VAD, OpenAI STT, etc.)

---

## 🚀 Getting Started

To get Ryuma up and running on your local machine, follow these steps.

### 1. Prerequisites
- Python 3.10+
- Node.js 18+
- A LiveKit Cloud project (for WebSocket communication)

### 2. Environment Variables & API Keys

Before starting the backend, you need to configure your API keys. 

1. Navigate to the `backend` directory.
2. Create a file named `.env` in the `backend/` directory (if it doesn't already exist).
3. Add the following keys to your `backend/.env` file:

```env
# LiveKit Configuration (Required for WebSockets and Voice)
LIVEKIT_URL=wss://your-livekit-url.livekit.cloud
LIVEKIT_API_KEY=your_livekit_api_key
LIVEKIT_API_SECRET=your_livekit_api_secret

# AI Model API Keys
NVIDIA_API_KEY=your_nvidia_api_key
GROQ_API_KEY=your_groq_api_key
ELEVENLABS_API_KEY=your_elevenlabs_api_key
COHERE_API_KEY=your_cohere_api_key
GOOGLE_API_KEY=your_google_api_key
```

*Note: Never commit your actual `.env` file or `API Keys.md` to GitHub. The repository is already configured to ignore `.env` files.*

### 3. Start the Backend

The backend consists of two parts: the FastAPI web server (for dashboard connections) and the LiveKit Agent worker (for voice and tools).

Open a terminal and run:

```bash
cd backend
pip install -r requirements.txt

# 1. Start the API Server
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

In a *second* terminal, run the agent:

```bash
cd backend
python agent.py dev
```

### 4. Start the Frontend

The dashboard is a Next.js application that connects to your local Python server.

Open a *third* terminal and run:

```bash
cd frontend
npm install
npm run dev
```

Finally, open your browser and navigate to **[http://localhost:3000](http://localhost:3000)**.

---

## 🏗️ Architecture Note

Ryuma is designed as a **local** assistant. It utilizes Python's `os` and `subprocess` modules to control your Windows PC. Deploying the backend to a cloud provider (like Render or Heroku) will break its ability to interact with your local machine. If you wish to use the dashboard over the internet, deploy the frontend to Vercel and use a secure tunnel (like `ngrok`) to expose your local backend.

---

## 📄 License

This project is open-source and available under standard MIT guidelines.
