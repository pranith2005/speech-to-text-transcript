import { useCallback, useRef, useState } from "react";

export interface UseAudioRecorderOptions {
  onAudioChunk: (pcmBuffer: ArrayBuffer) => void;
  onError: (message: string) => void;
}

export function useAudioRecorder({ onAudioChunk, onError }: UseAudioRecorderOptions) {
  const [isRecording, setIsRecording] = useState(false);
  const [audioLevel, setAudioLevel] = useState(0);

  const streamRef = useRef<MediaStream | null>(null);
  const contextRef = useRef<AudioContext | null>(null);
  const workletRef = useRef<AudioWorkletNode | null>(null);
  const sourceRef = useRef<MediaStreamAudioSourceNode | null>(null);

  const stopCapture = useCallback(async () => {
    setIsRecording(false);
    setAudioLevel(0);

    if (workletRef.current) {
      workletRef.current.port.onmessage = null;
      workletRef.current.disconnect();
      workletRef.current = null;
    }
    if (sourceRef.current) {
      sourceRef.current.disconnect();
      sourceRef.current = null;
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    if (contextRef.current) {
      try {
        await contextRef.current.close();
      } catch {
        // ignore close error
      }
      contextRef.current = null;
    }
  }, []);

  const startCapture = useCallback(async (): Promise<boolean> => {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      onError(
        "Microphone capture requires a secure HTTPS (or localhost) context."
      );
      return false;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          channelCount: 1,
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      });
      streamRef.current = stream;

      const audioCtx = new AudioContext({ sampleRate: 16000 });
      contextRef.current = audioCtx;
      await audioCtx.audioWorklet.addModule("/pcm-processor.js");

      const source = audioCtx.createMediaStreamSource(stream);
      sourceRef.current = source;

      const workletNode = new AudioWorkletNode(audioCtx, "pcm-processor");
      workletRef.current = workletNode;

      workletNode.port.onmessage = (event: MessageEvent<{ pcm: ArrayBuffer; level: number }>) => {
        setAudioLevel(Math.min(1, event.data.level * 5));
        onAudioChunk(event.data.pcm);
      };

      const silentGain = audioCtx.createGain();
      silentGain.gain.value = 0;

      source.connect(workletNode);
      workletNode.connect(silentGain);
      silentGain.connect(audioCtx.destination);

      setIsRecording(true);
      return true;
    } catch (err) {
      await stopCapture();
      const domErr = err as DOMException;
      if (domErr?.name === "NotAllowedError" || domErr?.name === "PermissionDeniedError") {
        onError("Microphone permission was denied. Please allow mic access in your browser.");
      } else if (domErr?.name === "NotFoundError") {
        onError("No microphone device was found. Please connect a microphone.");
      } else {
        onError(`Could not start microphone: ${domErr?.message || "Unknown error"}`);
      }
      return false;
    }
  }, [onAudioChunk, onError, stopCapture]);

  return {
    isRecording,
    audioLevel,
    startCapture,
    stopCapture,
  };
}
