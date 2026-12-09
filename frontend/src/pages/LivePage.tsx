import { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Copy,
  Mic,
  RefreshCw,
  Square,
  Wifi,
  WifiOff,
  X,
} from "lucide-react";
import { Transcription } from "../api/client";
import { useAudioRecorder } from "../hooks/useAudioRecorder";
import { ConnectionStatus, useTranscriptionSocket } from "../hooks/useTranscriptionSocket";

interface LivePageProps {
  onSaved?: (record: Transcription) => void;
  onViewHistory: () => void;
  onProviderDetected?: (provider: string) => void;
}

function formatTimer(seconds: number): string {
  const mins = Math.floor(seconds / 60);
  const secs = Math.floor(seconds % 60);
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

const STATUS_BADGE: Record<ConnectionStatus, { label: string; cls: string }> = {
  disconnected: {
    label: "Disconnected",
    cls: "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300",
  },
  connecting: {
    label: "Connecting...",
    cls: "bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300",
  },
  connected: {
    label: "Live Connected",
    cls: "bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-300",
  },
  reconnecting: {
    label: "Reconnecting...",
    cls: "bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300",
  },
  error: {
    label: "Error",
    cls: "bg-rose-100 text-rose-800 dark:bg-rose-900/40 dark:text-rose-300",
  },
};

const ERROR_TITLES: Record<string, string> = {
  quota_exceeded: "API Quota Reached",
  rate_limited: "Too Many Connections",
  auth_error: "API Key Error",
  config_error: "Server Configuration Error",
  ws_dropped: "Connection Interrupted",
  session_timeout: "Session Limit Reached",
};

export function LivePage({
  onSaved,
  onViewHistory,
  onProviderDetected,
}: LivePageProps) {
  const [title, setTitle] = useState(
    () => `Hinglish Session — ${new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}`
  );
  const [interimText, setInterimText] = useState("");
  const [finalText, setFinalText] = useState("");
  const [languages, setLanguages] = useState<string[]>([]);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [micError, setMicError] = useState<string | null>(null);
  const [savedNotice, setSavedNotice] = useState<Transcription | null>(null);
  const [emptyNotice, setEmptyNotice] = useState(false);
  const [copied, setCopied] = useState(false);

  const timerRef = useRef<number | null>(null);
  const transcriptBoxRef = useRef<HTMLDivElement | null>(null);

  const displayText = finalText || interimText;

  useEffect(() => {
    if (transcriptBoxRef.current) {
      transcriptBoxRef.current.scrollTop = transcriptBoxRef.current.scrollHeight;
    }
  }, [displayText]);

  const handleInterim = useCallback((text: string, langs: string[]) => {
    setInterimText(text);
    setLanguages(langs);
  }, []);

  const handleFinal = useCallback(
    (text: string, langs: string[], saved: Transcription | null) => {
      if (text) {
        setFinalText(text);
        setInterimText("");
        setEmptyNotice(false);
      } else {
        setEmptyNotice(true);
      }
      if (langs.length > 0) {
        setLanguages(langs);
      }
      if (saved) {
        setSavedNotice(saved);
        onSaved?.(saved);
      }
    },
    [onSaved]
  );

  const {
    status,
    error: socketError,
    setError: setSocketError,
    connect,
    disconnect,
    sendAudio,
    sendStop,
  } = useTranscriptionSocket({
    onInterim: handleInterim,
    onFinal: handleFinal,
    onProviderChange: onProviderDetected,
  });

  const { isRecording, audioLevel, startCapture, stopCapture } = useAudioRecorder({
    onAudioChunk: sendAudio,
    onError: (msg) => setMicError(msg),
  });

  useEffect(() => {
    if (isRecording) {
      timerRef.current = window.setInterval(() => {
        setElapsedSeconds((prev) => prev + 1);
      }, 1000);
    } else if (timerRef.current !== null) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
    return () => {
      if (timerRef.current !== null) {
        window.clearInterval(timerRef.current);
      }
    };
  }, [isRecording]);

  const handleStart = async () => {
    setMicError(null);
    setSocketError(null);
    setSavedNotice(null);
    setEmptyNotice(false);
    setFinalText("");
    setInterimText("");
    setLanguages([]);
    setElapsedSeconds(0);

    const wsOk = await connect();
    if (!wsOk) return;

    const micOk = await startCapture();
    if (!micOk) {
      disconnect();
    }
  };

  const handleStop = async () => {
    await stopCapture();
    sendStop(title.trim() || "Live Recording", elapsedSeconds, true);
    window.setTimeout(() => {
      disconnect();
    }, 1800);
  };

  const handleCopy = async () => {
    const content = finalText || interimText;
    if (!content) return;
    await navigator.clipboard.writeText(content);
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1500);
  };

  const activeError = micError || socketError?.message || null;
  const badge = STATUS_BADGE[status];

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      {/* Control Card */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900/70 sm:p-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex-1">
            <label
              htmlFor="session-title"
              className="mb-1 block text-xs font-medium uppercase tracking-wider text-slate-500 dark:text-slate-400"
            >
              Session Title
            </label>
            <input
              id="session-title"
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              disabled={isRecording}
              placeholder="Enter recording title..."
              className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2 text-sm font-medium outline-none transition focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 disabled:opacity-60 dark:border-slate-700 dark:bg-slate-950"
            />
          </div>

          <div className="flex items-center gap-3 self-end sm:self-auto">
            <span
              className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium ${badge.cls}`}
            >
              {status === "connected" ? (
                <Wifi className="h-3.5 w-3.5" />
              ) : (
                <WifiOff className="h-3.5 w-3.5" />
              )}
              {badge.label}
            </span>

            <div className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 font-mono text-sm font-semibold tabular-nums dark:border-slate-700 dark:bg-slate-950">
              {formatTimer(elapsedSeconds)}
            </div>
          </div>
        </div>

        {/* Mic Action + Level Meter */}
        <div className="mt-6 flex flex-col items-center gap-4">
          <div className="flex items-center gap-4">
            {!isRecording ? (
              <button
                type="button"
                onClick={handleStart}
                disabled={status === "connecting"}
                className="inline-flex items-center gap-2.5 rounded-full bg-indigo-600 px-7 py-3.5 text-sm font-semibold text-white shadow-lg shadow-indigo-600/25 transition hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-60"
              >
                <Mic className="h-5 w-5" />
                <span>{status === "connecting" ? "Connecting..." : "Start Recording"}</span>
              </button>
            ) : (
              <button
                type="button"
                onClick={handleStop}
                className="inline-flex items-center gap-2.5 rounded-full bg-rose-600 px-7 py-3.5 text-sm font-semibold text-white shadow-lg shadow-rose-600/25 transition hover:bg-rose-500"
              >
                <Square className="h-4 w-4 fill-current" />
                <span>Stop & Save</span>
              </button>
            )}

            {status === "error" && !isRecording && (
              <button
                type="button"
                onClick={handleStart}
                className="inline-flex items-center gap-1.5 rounded-full border border-slate-300 px-4 py-2.5 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
              >
                <RefreshCw className="h-3.5 w-3.5" />
                Retry
              </button>
            )}
          </div>

          {/* Audio level bar */}
          <div className="w-full max-w-md">
            <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
              <div
                className={`h-full transition-all duration-75 ${
                  isRecording ? "bg-indigo-500" : "bg-slate-400"
                }`}
                style={{ width: `${Math.round(audioLevel * 100)}%` }}
              />
            </div>
            <p className="mt-2 text-center text-xs text-slate-500 dark:text-slate-400">
              Speak naturally in Hindi, English, or Hinglish — Devanagari + Latin preserved without translation.
            </p>
          </div>
        </div>
      </div>

      {/* Error Banner */}
      {activeError && (
        <div className="flex items-start gap-3 rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800 dark:border-rose-900/60 dark:bg-rose-950/40 dark:text-rose-200">
          <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0" />
          <div className="flex-1">
            <p className="font-medium">
              {micError
                ? "Microphone Access Issue"
                : ERROR_TITLES[socketError?.code || ""] || "Connection Error"}
            </p>
            <p className="mt-0.5 text-xs opacity-90">{activeError}</p>
          </div>
          <button
            type="button"
            aria-label="Dismiss error"
            onClick={() => {
              setMicError(null);
              setSocketError(null);
            }}
            className="rounded-lg p-1 opacity-70 transition hover:bg-rose-200/50 hover:opacity-100 dark:hover:bg-rose-900/50"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      {/* Empty Transcript Notice */}
      {emptyNotice && !activeError && !savedNotice && (
        <div className="flex items-center justify-between gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800 dark:border-amber-900/60 dark:bg-amber-950/40 dark:text-amber-200">
          <span>No speech was detected in that recording, so nothing was saved to history.</span>
          <button
            type="button"
            aria-label="Dismiss notice"
            onClick={() => setEmptyNotice(false)}
            className="rounded-lg p-1 opacity-70 transition hover:bg-amber-200/50 hover:opacity-100 dark:hover:bg-amber-900/50"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      {/* Saved Confirmation */}
      {savedNotice && (
        <div className="flex items-center justify-between gap-3 rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800 dark:border-emerald-900/60 dark:bg-emerald-950/40 dark:text-emerald-200">
          <div className="flex items-center gap-2.5">
            <CheckCircle2 className="h-5 w-5 shrink-0" />
            <span>
              Transcript <strong>{savedNotice.title}</strong> saved to history.
            </span>
          </div>
          <button
            type="button"
            onClick={onViewHistory}
            className="rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500"
          >
            View in History
          </button>
        </div>
      )}

      {/* Live Transcript Output */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900/70 sm:p-6">
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <h2 className="text-sm font-semibold">Live Transcript</h2>
            {isRecording && (
              <span className="inline-flex items-center gap-1 rounded-full bg-rose-100 px-2 py-0.5 text-[11px] font-medium text-rose-700 dark:bg-rose-950/60 dark:text-rose-300">
                <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-rose-500" />
                Interim
              </span>
            )}
            {!isRecording && finalText && (
              <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-[11px] font-medium text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
                Finalized
              </span>
            )}
          </div>

          <div className="flex items-center gap-2">
            {languages.map((lang) => (
              <span
                key={lang}
                className="rounded-md bg-indigo-50 px-2 py-0.5 text-xs font-medium uppercase text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300"
              >
                {lang}
              </span>
            ))}
            <button
              type="button"
              onClick={handleCopy}
              disabled={!displayText}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-600 transition hover:bg-slate-100 disabled:opacity-40 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              <Copy className="h-3.5 w-3.5" />
              {copied ? "Copied" : "Copy"}
            </button>
          </div>
        </div>

        <div
          ref={transcriptBoxRef}
          className="max-h-[380px] min-h-[220px] overflow-y-auto whitespace-pre-wrap rounded-xl border border-slate-100 bg-slate-50 p-4 text-base leading-relaxed text-slate-800 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-100"
        >
          {displayText ? (
            <span>
              {displayText}
              {isRecording && (
                <span className="ml-1 inline-block h-4 w-0.5 animate-pulse bg-indigo-500 align-middle" />
              )}
            </span>
          ) : (
            <span className="text-sm text-slate-400 dark:text-slate-500">
              Your live Hinglish transcription will appear here as you speak...
            </span>
          )}
        </div>
      </div>
    </div>
  );
}
