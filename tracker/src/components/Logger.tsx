import { useEffect, useRef, useState } from 'react';

type LogLevel = "debug" | "info" | "warning" | "error" | "critical" | "exception"

const levelStyles = {
  debug: 'text-slate-400',
  info: 'text-cyan-300',
  warning: 'text-amber-300',
  error: 'text-rose-400',
  critical: 'font-semibold text-red-500',
  exception: 'font-semibold text-red-400',
};

interface LoggerEntries {
    timestamp: number;
    logger: string;
    level: LogLevel;
    message: string;
}

export default function Logger() {
  const [entries, setEntries] = useState<LoggerEntries[]>([]);
  const [connected, setConnected] = useState(false);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    let socket: WebSocket;
    let reconnectTimer: number;
    let stopped = false;

    const connect = () => {
      const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
      socket = new WebSocket(`${protocol}//${window.location.host}/ws/log`);

      socket.onopen = () => setConnected(true);
      socket.onmessage = (event) => {
        try {
          const entry = JSON.parse(event.data);
          setEntries((current) => [...current.slice(-199), entry]);
        } catch {
          // Ignore malformed messages instead of breaking the log view.
        }
      };
      socket.onerror = () => socket.close();
      socket.onclose = () => {
        setConnected(false);
        if (!stopped) reconnectTimer = window.setTimeout(connect, 2000);
      };
    };

    connect();
    return () => {
      stopped = true;
      window.clearTimeout(reconnectTimer);
      socket?.close();
    };
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [entries]);

  return (
    <section className="mt-6 overflow-hidden rounded-xl border border-slate-800 bg-slate-900">
      <header className="flex items-center justify-between border-b border-slate-800 px-4 py-3">
        <h2 className="font-semibold">Anwendungslog</h2>
        <span className={connected ? 'text-xs text-emerald-400' : 'text-xs text-amber-400'}>
          {connected ? 'verbunden' : 'getrennt'}
        </span>
      </header>
      <div className="h-64 overflow-y-auto p-4 font-mono text-xs" aria-live="polite">
        {entries.length === 0 && <p className="text-slate-500">Noch keine Log-Nachrichten</p>}
        {entries.map((entry, index) => (
          <div key={`${entry.timestamp}-${index}`} className="mb-1 whitespace-pre-wrap break-words">
            <span className="text-slate-500">
              {new Date(entry.timestamp).toLocaleTimeString()} [{entry.logger}]{' '}
            </span>
            <span className={levelStyles[entry.level] ?? 'text-slate-200'}>
              {entry.level.toUpperCase()}: {entry.message}
            </span>
          </div>
        ))}
        <div ref={bottomRef} />
      </div>
    </section>
  );
}
