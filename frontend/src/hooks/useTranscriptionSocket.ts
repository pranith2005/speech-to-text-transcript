import { useCallback, useEffect, useRef, useState } from "react";
import { getWebSocketUrl, Transcription } from "../api/client";

export type ConnectionStatus =
  | "disconnected"
  | "connecting"
  | "connected"
  | "reconnecting"
  | "error";

export interface SocketError {
  code: string;
  message: string;
}

interface UseTranscriptionSocketOptions {
  onInterim: (text: string, languages: string[]) => void;
  onFinal: (text: string, languages: string[], saved: Transcription | null) => void;
  onProviderChange?: (provider: string) => void;
}

const MAX_RECONNECT_ATTEMPTS = 4;

export function useTranscriptionSocket({
  onInterim,
  onFinal,
  onProviderChange,
}: UseTranscriptionSocketOptions) {
  const [status, setStatus] = useState<ConnectionStatus>("disconnected");
  const [error, setError] = useState<SocketError | null>(null);

  const wsRef = useRef<WebSocket | null>(null);
  const manualCloseRef = useRef(false);
  const reconnectAttemptsRef = useRef(0);
  const reconnectTimerRef = useRef<number | null>(null);
  const pingTimerRef = useRef<number | null>(null);

  const clearTimers = useCallback(() => {
    if (reconnectTimerRef.current !== null) {
      window.clearTimeout(reconnectTimerRef.current);
      reconnectTimerRef.current = null;
    }
    if (pingTimerRef.current !== null) {
      window.clearInterval(pingTimerRef.current);
      pingTimerRef.current = null;
    }
  }, []);

  const disconnect = useCallback(() => {
    manualCloseRef.current = true;
    clearTimers();
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }
    setStatus("disconnected");
  }, [clearTimers]);

  const connect = useCallback((): Promise<boolean> => {
    return new Promise((resolve) => {
      clearTimers();
      manualCloseRef.current = false;
      setError(null);
      setStatus(reconnectAttemptsRef.current > 0 ? "reconnecting" : "connecting");

      const ws = new WebSocket(getWebSocketUrl());
      ws.binaryType = "arraybuffer";
      wsRef.current = ws;

      let settled = false;

      ws.onopen = () => {
        pingTimerRef.current = window.setInterval(() => {
          if (ws.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify({ type: "ping" }));
          }
        }, 20000);
      };

      ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data as string);
          if (data.type === "status" && data.status === "ready") {
            reconnectAttemptsRef.current = 0;
            setStatus("connected");
            if (data.provider && onProviderChange) {
              onProviderChange(data.provider);
            }
            if (!settled) {
              settled = true;
              resolve(true);
            }
          } else if (data.type === "interim") {
            onInterim(data.text || "", data.languages || []);
          } else if (data.type === "final") {
            onFinal(data.text || "", data.languages || [], data.saved || null);
          } else if (data.type === "error") {
            const errObj: SocketError = {
              code: data.code || "upstream_error",
              message: data.message || "Transcription error occurred.",
            };
            setError(errObj);
            setStatus("error");
            if (!settled) {
              settled = true;
              resolve(false);
            }
          }
        } catch {
          // ignore malformed messages
        }
      };

      ws.onerror = () => {
        if (!settled) {
          settled = true;
          resolve(false);
        }
      };

      ws.onclose = () => {
        clearTimers();
        wsRef.current = null;

        if (!settled) {
          settled = true;
          resolve(false);
        }

        if (manualCloseRef.current) {
          setStatus("disconnected");
          return;
        }

        if (reconnectAttemptsRef.current < MAX_RECONNECT_ATTEMPTS) {
          reconnectAttemptsRef.current += 1;
          const delayMs = Math.min(8000, 1000 * 2 ** (reconnectAttemptsRef.current - 1));
          setStatus("reconnecting");
          setError({
            code: "ws_dropped",
            message: `Connection dropped. Reconnecting (attempt ${reconnectAttemptsRef.current}/${MAX_RECONNECT_ATTEMPTS})...`,
          });
          reconnectTimerRef.current = window.setTimeout(() => {
            void connect();
          }, delayMs);
        } else {
          setStatus("error");
          setError({
            code: "ws_dropped",
            message: "WebSocket connection lost. Click Start or Reconnect to try again.",
          });
        }
      };
    });
  }, [clearTimers, onFinal, onInterim, onProviderChange]);

  const sendAudio = useCallback((pcmBuffer: ArrayBuffer) => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(pcmBuffer);
    }
  }, []);

  const sendStop = useCallback((title: string, durationSeconds: number, save = true) => {
    manualCloseRef.current = true;
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(
        JSON.stringify({
          type: "stop",
          title,
          duration_seconds: durationSeconds,
          save,
        })
      );
    }
  }, []);

  useEffect(() => {
    return () => {
      manualCloseRef.current = true;
      clearTimers();
      if (wsRef.current) {
        wsRef.current.close();
      }
    };
  }, [clearTimers]);

  return {
    status,
    error,
    setError,
    connect,
    disconnect,
    sendAudio,
    sendStop,
  };
}
