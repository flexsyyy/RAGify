"use client";

import { useCallback, useEffect, useRef, useState } from "react";

const maxDuration = 30;
const sampleRate = 16000;
type VoiceState = "idle" | "permission" | "recording" | "transcribing" | "synthesizing";

async function encodeWav(recording: Blob): Promise<Blob> {
  const context = new AudioContext({ sampleRate });
  try {
    const decoded = await context.decodeAudioData(await recording.arrayBuffer());
    const samples = Math.min(decoded.length, sampleRate * maxDuration);
    const wav = new DataView(new ArrayBuffer(44 + samples * 2));
    const put = (offset: number, text: string) => {
      for (const [index, char] of [...text].entries()) wav.setUint8(offset + index, char.charCodeAt(0));
    };
    put(0, "RIFF");
    wav.setUint32(4, 36 + samples * 2, true);
    put(8, "WAVE");
    put(12, "fmt ");
    wav.setUint32(16, 16, true);
    wav.setUint16(20, 1, true);
    wav.setUint16(22, 1, true);
    wav.setUint32(24, sampleRate, true);
    wav.setUint32(28, sampleRate * 2, true);
    wav.setUint16(32, 2, true);
    wav.setUint16(34, 16, true);
    put(36, "data");
    wav.setUint32(40, samples * 2, true);
    const channels = Array.from({ length: decoded.numberOfChannels }, (_, i) => decoded.getChannelData(i));
    for (let index = 0; index < samples; index++) {
      const mean = channels.reduce((total, channel) => total + channel[index], 0) / channels.length;
      const value = Math.max(-1, Math.min(1, mean));
      wav.setInt16(44 + index * 2, value * (value < 0 ? 32768 : 32767), true);
    }
    return new Blob([wav.buffer], { type: "audio/wav" });
  } finally {
    await context.close();
  }
}

async function send(path: string, headers: HeadersInit, body: BodyInit, signal: AbortSignal) {
  const response = await fetch("/api/ragify/voice/" + path, { method: "POST", headers, body, signal });
  if (!response.ok) {
    const error = await response.json().catch(() => null);
    throw new Error(typeof error?.detail === "string" ? error.detail : "Voice service unavailable.");
  }
  return response;
}

export function useVoice() {
  const [state, setState] = useState<VoiceState>("idle");
  const [error, setError] = useState("");
  const [audioUrl, setAudioUrl] = useState<string>();
  const audio = useRef<HTMLAudioElement>(null);
  const capture = useRef<MediaRecorder | null>(null);
  const timeout = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const active = useRef<AbortController | null>(null);
  const objectUrl = useRef<string | undefined>(undefined);

  const release = useCallback(() => {
    active.current?.abort();
    active.current = null;
    clearTimeout(timeout.current);
    const recorder = capture.current;
    capture.current = null;
    if (recorder) {
      recorder.onstop = null;
      recorder.ondataavailable = null;
      recorder.onerror = null;
      if (recorder.state !== "inactive") recorder.stop();
      recorder.stream.getTracks().forEach(track => track.stop());
    }
    audio.current?.pause();
    if (objectUrl.current) URL.revokeObjectURL(objectUrl.current);
    objectUrl.current = undefined;
  }, []);

  useEffect(() => release, [release]);

  function reset() {
    release();
    setAudioUrl(undefined);
    setError("");
    setState("idle");
  }

  function begin() {
    reset();
    const operation = new AbortController();
    active.current = operation;
    return operation;
  }

  async function record(onTranscript: (text: string) => void) {
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      setError("Microphone capture requires a supported browser on localhost or HTTPS.");
      return;
    }
    const operation = begin();
    setState("permission");
    let stream: MediaStream | undefined;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1 } });
      if (operation.signal.aborted) {
        stream.getTracks().forEach(track => track.stop());
        return;
      }
      const recorder = new MediaRecorder(stream);
      const chunks: Blob[] = [];
      capture.current = recorder;
      recorder.ondataavailable = event => { if (event.data.size) chunks.push(event.data); };
      recorder.onerror = () => {
        reset();
        setError("The browser could not record microphone audio.");
      };
      recorder.onstop = async () => {
        clearTimeout(timeout.current);
        recorder.stream.getTracks().forEach(track => track.stop());
        capture.current = null;
        if (operation.signal.aborted) return;
        setState("transcribing");
        try {
          const wav = await encodeWav(new Blob(chunks, { type: recorder.mimeType }));
          if (operation.signal.aborted) return;
          const response = await send("transcribe", { "Content-Type": "audio/wav" }, wav, operation.signal);
          const result: { text: string } = await response.json();
          if (operation.signal.aborted) return;
          if (result.text) onTranscript(result.text);
          else setError("No speech detected. Try recording again.");
        } catch (failure) {
          if (!operation.signal.aborted) setError((failure as Error).message);
        } finally {
          if (!operation.signal.aborted) setState("idle");
        }
      };
      recorder.start();
      setState("recording");
      timeout.current = setTimeout(() => {
        if (recorder.state === "recording") recorder.stop();
      }, maxDuration * 1000);
    } catch {
      stream?.getTracks().forEach(track => track.stop());
      if (!operation.signal.aborted) {
        reset();
        setError("Microphone access failed. Check your browser permissions or type your question.");
      }
    }
  }

  async function speak(text: string) {
    const operation = begin();
    setState("synthesizing");
    try {
      const response = await send("speak", { "Content-Type": "application/json" },
        JSON.stringify({ text: text.slice(0, 4000) }), operation.signal);
      const blob = await response.blob();
      if (operation.signal.aborted) return;
      objectUrl.current = URL.createObjectURL(blob);
      setAudioUrl(objectUrl.current);
    } catch (failure) {
      if (!operation.signal.aborted) setError((failure as Error).message);
    } finally {
      if (!operation.signal.aborted) setState("idle");
    }
  }

  function finish() {
    if (capture.current?.state === "recording") capture.current.stop();
  }

  return { state, error, audio, audioUrl, record, finish, speak, reset };
}
