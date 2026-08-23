"use client";

import { motion, AnimatePresence } from "framer-motion";
import { Globe, Search, Cpu, X, Volume2, Send, Database, Zap, Clock } from "lucide-react";
import { useEffect, useState, useRef } from "react";
import { 
  LiveKitRoom, 
  RoomAudioRenderer, 
  VoiceAssistantControlBar, 
  useVoiceAssistant,
  useConnectionState,
  useChat
} from "@livekit/components-react";
import "@livekit/components-styles";

// ─── Types ─────────────────────────────────────────────────────────────────────
interface NewsItem { source: string; title: string; summary: string; link?: string; }
interface SearchResult { title: string; href?: string; body?: string; }
interface SystemStats { os: string; cpu_percent: number; ram_used_gb: number; ram_total_gb: number; ram_percent: number; disk_used_gb: number; disk_total_gb: number; disk_percent: number; }
type VisualPanel =
  | { type: "news_cards"; data: { headline: string; items: NewsItem[] } }
  | { type: "search_results"; data: { query: string; results: SearchResult[] } }
  | { type: "system_stats"; data: SystemStats }
  | null;

// ─── API Metrics Tracker ────────────────────────────────────────────────────────
function APIMetricsTracker({ data }: { data: any }) {
  const [timeLeft, setTimeLeft] = useState(0);

  useEffect(() => {
    if (data.rpm_count >= data.rpm_limit) {
      setTimeLeft(60);
    } else if (data.rpm_count === 0) {
      setTimeLeft(0);
    }
  }, [data.rpm_count, data.rpm_limit]);

  useEffect(() => {
    if (timeLeft > 0) {
      const timer = setInterval(() => setTimeLeft(t => t - 1), 1000);
      return () => clearInterval(timer);
    }
  }, [timeLeft]);

  const percentage = (data.rpm_count / data.rpm_limit) * 100;
  const isWarning = percentage > 80;
  
  return (
    <div className="absolute top-6 left-6 z-50 flex flex-col gap-2 pointer-events-none">
      <div className="bg-black/50 border border-white/10 backdrop-blur-md rounded-lg p-3 shadow-lg flex items-center gap-4">
        <div>
          <div className="text-[10px] text-gray-400 uppercase tracking-widest font-mono mb-1 flex items-center gap-1">
            <Cpu size={10} /> {data.model}
          </div>
          <div className="flex items-center gap-3">
            <div className="flex flex-col">
              <span className="text-[10px] text-gray-400">Tokens</span>
              <span className="text-xs font-mono font-bold text-white flex items-center gap-1">
                <Database size={10} /> {data.tokens_used.toLocaleString()}
              </span>
            </div>
            <div className="w-px h-6 bg-white/20" />
            <div className="flex flex-col">
              <span className="text-[10px] text-gray-400">Rate Limit</span>
              <span className={`text-xs font-mono font-bold flex items-center gap-1 ${isWarning ? 'text-red-500' : 'text-white'}`}>
                <Zap size={10} /> {data.rpm_count} / {data.rpm_limit} RPM
              </span>
            </div>
          </div>
        </div>
      </div>
      
      {/* Cooldown Timer Alert */}
      <AnimatePresence>
        {timeLeft > 0 && (
          <motion.div 
            initial={{ opacity: 0, y: -10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            className="bg-red-500/20 border border-red-500/50 backdrop-blur-md rounded-lg p-2 flex items-center gap-2 text-red-400 shadow-[0_0_15px_rgba(239,68,68,0.3)]"
          >
             <Clock size={12} className="animate-pulse" />
             <span className="text-xs font-mono font-bold">Cooldown: {timeLeft}s</span>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

// ─── Visual Panel Components ────────────────────────────────────────────────────
function NewsPanel({ data, onClose }: { data: { headline: string; items: NewsItem[] }; onClose: () => void }) {
  return (
    <motion.div initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: 20 }}
      className="hud-panel p-5 relative w-80 max-h-[60vh] flex flex-col pointer-events-auto">
      <button onClick={onClose} className="absolute top-4 right-4 text-gray-400 hover:text-white transition-colors"><X size={16} /></button>
      <h3 className="text-sm text-white font-medium flex items-center gap-2 mb-4 border-b border-white/10 pb-3">
        <Globe size={16} className="text-blue-400" /> News: {data.headline}
      </h3>
      <div className="space-y-3 overflow-y-auto pr-1 flex-1">
        {data.items.map((item, i) => (
          <div key={i} className="border border-white/10 rounded-xl p-3 bg-white/5 hover:bg-white/10 transition-colors">
            <div className="flex items-center gap-2 mb-1">
              <span className="text-[10px] text-gray-400 font-mono tracking-wider">{item.source}</span>
            </div>
            <p className="text-sm text-white font-medium leading-relaxed">{item.title}</p>
            {item.summary && <p className="text-gray-400 text-xs mt-1.5 leading-relaxed">{item.summary}</p>}
          </div>
        ))}
      </div>
    </motion.div>
  );
}

function SearchPanel({ data, onClose }: { data: { query: string; results: SearchResult[] }; onClose: () => void }) {
  return (
    <motion.div initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: 20 }}
      className="hud-panel p-5 relative w-80 max-h-[60vh] flex flex-col pointer-events-auto">
      <button onClick={onClose} className="absolute top-4 right-4 text-gray-400 hover:text-white transition-colors"><X size={16} /></button>
      <h3 className="text-sm text-white font-medium flex items-center gap-2 mb-4 border-b border-white/10 pb-3">
        <Search size={16} className="text-blue-400" /> Search: {data.query}
      </h3>
      <div className="space-y-3 overflow-y-auto pr-1 flex-1">
        {data.results.map((r, i) => (
          <div key={i} className="border border-white/10 rounded-xl p-3 bg-white/5 hover:bg-white/10 transition-colors">
            <p className="text-sm text-white font-medium mb-1.5">{r.title}</p>
            {r.body && <p className="text-gray-400 text-xs leading-relaxed">{r.body?.slice(0, 150)}...</p>}
            {r.href && <a href={r.href} target="_blank" rel="noopener noreferrer" className="text-blue-400 hover:text-blue-300 text-[10px] mt-2 block truncate transition-colors">{r.href}</a>}
          </div>
        ))}
      </div>
    </motion.div>
  );
}

function SystemStatsPanel({ data, onClose }: { data: SystemStats; onClose: () => void }) {
  const Bar = ({ label, value }: { label: string; value: number }) => (
    <div>
      <div className="flex justify-between text-xs text-gray-300 mb-1.5"><span>{label}</span><span className="font-mono">{value}%</span></div>
      <div className="h-2 bg-white/5 rounded-full overflow-hidden border border-white/10">
        <motion.div className="h-full bg-blue-500 rounded-full" initial={{ width: 0 }} animate={{ width: `${value}%` }} transition={{ type: "spring", bounce: 0 }} />
      </div>
    </div>
  );
  return (
    <motion.div initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: 20 }}
      className="hud-panel p-5 relative w-80 pointer-events-auto">
      <button onClick={onClose} className="absolute top-4 right-4 text-gray-400 hover:text-white transition-colors"><X size={16} /></button>
      <h3 className="text-sm text-white font-medium flex items-center gap-2 mb-4 border-b border-white/10 pb-3">
        <Cpu size={16} className="text-blue-400" /> System Diagnostics
      </h3>
      <div className="space-y-4">
        <p className="text-xs text-gray-400 uppercase tracking-widest font-mono">{data.os}</p>
        <Bar label="CPU" value={data.cpu_percent} />
        <Bar label={`RAM  ${data.ram_used_gb}GB / ${data.ram_total_gb}GB`} value={data.ram_percent} />
        <Bar label={`DISK  ${data.disk_used_gb}GB / ${data.disk_total_gb}GB`} value={data.disk_percent} />
      </div>
    </motion.div>
  );
}

// ─── Orb Visualizer ─────────────────────────────────────────────────────────────
function GlowingOrb({ state }: { state: string }) {
  const isSpeaking = state === "speaking";
  const isThinking = state === "thinking";

  const color = isThinking ? "rgba(255, 255, 255, 1)" : "rgba(255, 255, 255, 0.9)"; 
  const shadowColor = isThinking ? "rgba(255, 255, 255, 1)" : "rgba(255, 255, 255, 0.8)";

  // Irregular border-radius values to create the "wavy/fluid" circle look
  const blobShapes = [
    "45% 55% 40% 60% / 55% 45% 60% 40%",
    "50% 50% 40% 60% / 45% 55% 40% 60%",
    "40% 60% 55% 45% / 60% 40% 50% 50%",
    "60% 40% 45% 55% / 50% 60% 40% 50%",
    "55% 45% 50% 50% / 40% 50% 60% 50%",
    "50% 50% 55% 45% / 55% 45% 50% 50%",
    "45% 55% 60% 40% / 50% 50% 45% 55%",
    "55% 45% 40% 60% / 60% 40% 55% 45%"
  ];

  return (
    <motion.div 
      className="relative w-[300px] h-[300px] flex items-center justify-center"
      animate={{
        rotate: [0, 360],
      }}
      transition={{
        rotate: { duration: 30, repeat: Infinity, ease: "linear" },
      }}
    >
      {/* Core Ambient Glow */}
      <motion.div 
        animate={{ 
          scale: isSpeaking ? [1, 1.25, 1] : isThinking ? [1, 1.05, 1] : [1, 1.02, 1],
          opacity: isSpeaking ? [0.4, 0.6, 0.4] : isThinking ? 0.3 : 0.1
        }}
        transition={{ duration: isSpeaking ? 1 : 4, repeat: Infinity, ease: "easeInOut" }}
        className="absolute inset-0 rounded-full blur-[60px]"
        style={{ background: isThinking ? "rgba(255, 255, 255, 0.4)" : "rgba(180, 180, 180, 0.4)" }}
      />
      
      {/* Wavy Energy Lines */}
      <div className="absolute inset-2">
        {blobShapes.map((borderRadius, i) => (
          <motion.div
            key={i}
            className="absolute inset-0 border-[2px] mix-blend-screen"
            style={{
              borderColor: color,
              borderRadius: borderRadius,
              boxShadow: `0 0 15px ${shadowColor}, inset 0 0 10px ${shadowColor}`,
              opacity: 0.9 - (i * 0.08),
            }}
            animate={{
              rotateZ: i % 2 === 0 ? [0, 360] : [360, 0],
              scale: isSpeaking ? [1, 1.05 + (i * 0.01), 0.98, 1] : [1, 1.01 + (i * 0.005), 1],
            }}
            transition={{
              rotateZ: { duration: isSpeaking ? 3 + (i * 0.5) : 10 + (i * 1.5), repeat: Infinity, ease: "linear" },
              scale: { duration: isSpeaking ? 0.6 : 3, repeat: Infinity, ease: "easeInOut", repeatType: "mirror" }
            }}
          />
        ))}
      </div>
      
      {/* Dense Core Highlight */}
      <div className="absolute inset-[35%] rounded-full bg-white opacity-20 blur-xl mix-blend-overlay shadow-[0_0_40px_#fff]" />
    </motion.div>
  );
}

// ─── Typewriter Text Box ────────────────────────────────────────────────────────
function TypewriterBox({ text }: { text: string }) {
  const scrollRef = useRef<HTMLParagraphElement>(null);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [text]);

  if (!text) return <div className="mt-8 max-w-xl w-full p-8 min-h-[8rem] opacity-0" />;

  return (
    <motion.div 
      initial={{ opacity: 0, x: 20 }} 
      animate={{ opacity: 1, x: 0 }}
      className="mt-8 w-full max-w-xl p-8 rounded-[32px] border border-white/20 bg-black/60 backdrop-blur-3xl shadow-[0_8px_32px_rgba(0,0,0,0.8)] relative group"
    >
      <div className="absolute top-0 left-0 w-full h-[1px] bg-gradient-to-r from-transparent via-white/50 to-transparent opacity-80 rounded-t-[32px]" />
      <div className="absolute -top-3 left-8 z-10 bg-[rgba(20,20,30,1)] px-4 py-1.5 rounded-full text-[10px] text-white font-medium tracking-[0.2em] uppercase flex items-center gap-2 border border-white/20 shadow-sm">
        <Volume2 size={12} className="text-white" /> Live Transcript
      </div>
      <p 
        ref={scrollRef}
        className="text-white font-sans text-xl font-medium tracking-wide leading-relaxed min-h-[4rem] max-h-[40vh] overflow-y-auto mt-2 [&::-webkit-scrollbar]:hidden"
        style={{ scrollbarWidth: 'none' }}
      >
        {text}
        <span className="inline-block w-[2px] h-[1.2em] bg-white animate-pulse ml-1 align-text-bottom shadow-[0_0_8px_rgba(255,255,255,0.5)]" />
      </p>
    </motion.div>
  );
}

// ─── Main Export ────────────────────────────────────────────────────────────────
export default function RyumaDashboard() {
  const [connectionDetails, setConnectionDetails] = useState<{token: string, url: string} | null>(null);

  useEffect(() => {
    let isMounted = true;
    fetch("http://127.0.0.1:8000/token")
      .then(res => res.json())
      .then(data => {
        if (isMounted) setConnectionDetails(data);
      })
      .catch(err => console.error("Failed to fetch token", err));

    return () => {
      isMounted = false;
    };
  }, []);

  if (!connectionDetails) {
    return <div className="min-h-screen w-full flex items-center justify-center bg-black text-gray-500 text-sm tracking-[0.3em] uppercase animate-pulse">Establishing Secure Uplink...</div>;
  }

  return (
    <LiveKitRoom
      token={connectionDetails.token}
      serverUrl={connectionDetails.url}
      connect={true}
      audio={true}
      video={false}
      onError={(err) => {
        console.warn("LiveKit connection warning:", err);
      }}
    >
      <RoomAudioRenderer />
      <RyumaUI />
    </LiveKitRoom>
  );
}

function NoirBackground() {
  return (
    <div className="absolute inset-0 overflow-hidden pointer-events-none z-0">
      
      {/* Intense Noir Gradient Background */}
      <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_top_right,_var(--tw-gradient-stops))] from-white via-zinc-500 to-black opacity-90" />
      
      {/* Centered Professional Text */}
      <div className="absolute z-10 flex items-center justify-center w-full h-full">
        <h1 className="text-6xl md:text-8xl text-white font-serif tracking-tight select-none drop-shadow-2xl">
          Ryuma
        </h1>
      </div>

      {/* SVG Noise Overlay for Heavy Grainy Texture */}
      <svg className="absolute inset-0 w-full h-full opacity-60 mix-blend-overlay pointer-events-none z-20">
        <filter id="noiseFilter">
          <feTurbulence type="fractalNoise" baseFrequency="0.8" numOctaves="4" stitchTiles="stitch" />
        </filter>
        <rect width="100%" height="100%" filter="url(#noiseFilter)" />
      </svg>
    </div>
  );
}

function RyumaUI() {
  const [visualPanel, setVisualPanel] = useState<VisualPanel>(null);
  const [apiMetrics, setApiMetrics] = useState<any>(null);
  const [chatInput, setChatInput] = useState("");
  const wsRef = useRef<WebSocket | null>(null);
  
  const { state, agentTranscriptions } = useVoiceAssistant();
  const connectionState = useConnectionState();
  const { send } = useChat();

  const lastAgentMessage = agentTranscriptions.length > 0 
    ? agentTranscriptions[agentTranscriptions.length - 1].text 
    : "";

  // Visual panel WebSocket
  useEffect(() => {
    let destroyed = false;
    let ws: WebSocket | null = null;
    let pingInterval: ReturnType<typeof setInterval> | null = null;
    let reconnectTimeout: ReturnType<typeof setTimeout> | null = null;

    const connect = () => {
      if (destroyed) return;

      ws = new WebSocket("ws://127.0.0.1:8000/ws/visual");
      wsRef.current = ws;

      ws.onmessage = (e) => {
        try {
          const msg = JSON.parse(e.data);
          if (msg.type === "visual_panel") {
            if (msg.panel === "api_metrics") {
              setApiMetrics(msg.data);
            } else {
              setVisualPanel({ type: msg.panel, data: msg.data } as VisualPanel);
            }
          }
        } catch {}
      };

      ws.onopen = () => {
        pingInterval = setInterval(() => {
          if (ws?.readyState === WebSocket.OPEN) ws.send("ping");
        }, 15000);
      };

      ws.onclose = () => {
        if (pingInterval) clearInterval(pingInterval);
        if (!destroyed) {
          reconnectTimeout = setTimeout(connect, 3000);
        }
      };
      
      ws.onerror = () => ws?.close();
    };

    connect();

    return () => {
      destroyed = true;
      if (reconnectTimeout) clearTimeout(reconnectTimeout);
      if (pingInterval) clearInterval(pingInterval);
      if (ws) {
        ws.onclose = null;
        ws.close();
      }
    };
  }, []);

  return (
    <div className="min-h-screen w-full flex flex-col relative overflow-hidden text-white bg-transparent">
      
      <NoirBackground />
      
      <div className="absolute inset-0 pointer-events-none z-0 opacity-80" />

      {/* API Metrics HUD */}
      {apiMetrics && <APIMetricsTracker data={apiMetrics} />}

      {/* Main Content Area */}
      <main className="flex-1 flex flex-col md:flex-row items-center justify-center gap-12 lg:gap-24 relative z-10 p-6 md:p-12 w-full max-w-7xl mx-auto">
        
        {/* Left - Orb */}
        <div className="flex flex-col items-center justify-center w-full md:w-1/2">
          
          <GlowingOrb state={state} />

          <div className="mt-16 text-center h-6">
            <motion.h3 
              key={state}
              initial={{ opacity: 0, y: 5 }}
              animate={{ opacity: 1, y: 0 }}
              className="text-xs md:text-sm font-semibold tracking-[0.4em] uppercase"
              style={{ color: state === "speaking" ? "#ffffff" : state === "thinking" ? "#d4d4d8" : "#71717a" }}
            >
              {connectionState !== "connected" ? "CONNECTING..." :
               state === "speaking" ? "Ryuma Responding" :
               state === "listening" ? "Listening" :
               state === "thinking" ? "Processing" :
               "System Idle"}
            </motion.h3>
          </div>
        </div>

        {/* Right - Text Box & Controls */}
        <div className="flex flex-col items-center md:items-start justify-center w-full md:w-1/2 min-h-[300px]">
          <TypewriterBox text={lastAgentMessage} />
          
          <div className="mt-8 flex flex-col items-center w-full max-w-xl">
            <div className="mb-4">
              <VoiceAssistantControlBar />
            </div>

            <form 
              onSubmit={(e) => { 
                e.preventDefault(); 
                if (chatInput.trim()) { 
                  send(chatInput); 
                  setChatInput(""); 
                } 
              }} 
              className="w-full relative flex items-center group"
            >
              <input
                type="text"
                value={chatInput}
                onChange={(e) => setChatInput(e.target.value)}
                placeholder="Type a message to Ryuma..."
                className="w-full bg-white/5 border border-white/10 rounded-full py-3 px-6 pr-12 text-sm text-white placeholder-gray-500 focus:outline-none focus:border-white focus:bg-white/10 backdrop-blur-md transition-all shadow-sm"
              />
              <button 
                type="submit"
                disabled={!chatInput.trim()}
                className="absolute right-2 p-2 rounded-full bg-[var(--color-ryuma-blue)] text-black hover:scale-105 disabled:opacity-30 disabled:hover:scale-100 transition-all shadow-[0_0_10px_var(--color-ryuma-blue)]"
              >
                <Send size={14} className="ml-0.5" />
              </button>
            </form>
          </div>
        </div>

        {/* Floating Visual Panels (Modal) */}
        <AnimatePresence>
          {visualPanel && (
            <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
              {/* Backdrop */}
              <motion.div 
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                className="absolute inset-0 bg-black/60 backdrop-blur-md pointer-events-auto"
                onClick={() => setVisualPanel(null)}
              />
              
              {/* Panel Container */}
              <div className="pointer-events-auto relative z-10 shadow-2xl rounded-[1.5rem]">
                {visualPanel.type === "news_cards" && (
                  <NewsPanel data={visualPanel.data} onClose={() => setVisualPanel(null)} />
                )}
                {visualPanel.type === "search_results" && (
                  <SearchPanel data={visualPanel.data} onClose={() => setVisualPanel(null)} />
                )}
                {visualPanel.type === "system_stats" && (
                  <SystemStatsPanel data={visualPanel.data} onClose={() => setVisualPanel(null)} />
                )}
              </div>
            </div>
          )}
        </AnimatePresence>

      </main>
    </div>
  );
}
