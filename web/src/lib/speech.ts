/** Browser speech. The server never touches audio — see jana/modules.py for why. */

import { api } from "./api";

let cachedVoice: SpeechSynthesisVoice | null = null;
let current: HTMLAudioElement | null = null;

const germanVoice = (): SpeechSynthesisVoice | null => {
  if (cachedVoice) return cachedVoice;
  const voices = window.speechSynthesis?.getVoices() ?? [];
  cachedVoice =
    voices.find((v) => v.lang === "de-DE" && v.localService) ||
    voices.find((v) => v.lang?.startsWith("de")) ||
    null;
  return cachedVoice;
};

if (typeof window !== "undefined" && window.speechSynthesis) {
  window.speechSynthesis.onvoiceschanged = () => { cachedVoice = null; germanVoice(); };
  germanVoice();
}

export const hasGermanVoice = (): boolean => Boolean(germanVoice());

export const speak = (text: string, { rate = 0.9, pitch = 1 } = {}): Promise<void> =>
  new Promise((resolve) => {
    if (!window.speechSynthesis || !text) { resolve(); return; }
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = "de-DE";
    utterance.rate = rate;
    utterance.pitch = pitch;
    const voice = germanVoice();
    if (voice) utterance.voice = voice;
    utterance.onend = () => resolve();
    utterance.onerror = () => resolve();
    window.speechSynthesis.speak(utterance);
  });

export const stopSpeaking = (): void => {
  window.speechSynthesis?.cancel();
  if (current) { current.pause(); current = null; }
};

export type VoiceSource = "none" | "recording" | "synthesis";

/**
 * Say a German sentence — with a real human recording when one exists.
 *
 * Falls back on every failure path. Being briefly robotic is survivable;
 * being silent is not.
 */
export const say = async (
  text: string,
  { rate = 0.9, pitch = 1, preferReal = true } = {},
): Promise<{ source: VoiceSource }> => {
  if (!text) return { source: "none" };
  if (preferReal) {
    try {
      const clip = await api.audioFor(text);
      const url = clip?.url
        ?? (clip?.path ? `/clips/${clip.path.split("/").pop() ?? ""}` : null);
      if (url) {
        stopSpeaking();
        const player = new Audio(url);
        player.playbackRate = Math.min(1, Math.max(0.5, rate + 0.1));
        current = player;
        await player.play();
        return new Promise((resolve) => {
          player.onended = () => resolve({ source: "recording" });
          player.onerror = () => {
            void speak(text, { rate, pitch }).then(() => resolve({ source: "synthesis" }));
          };
        });
      }
    } catch {
      /* fall through to synthesis */
    }
  }
  await speak(text, { rate, pitch });
  return { source: "synthesis" };
};

interface BrowserRecog {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  start: () => void;
  stop: () => void;
  onresult: ((event: {
    results: ArrayLike<{ 0?: { transcript: string }; isFinal: boolean }>;
  }) => void) | null;
  onend: (() => void) | null;
  onerror: ((event: { error: string }) => void) | null;
}

type RecogCtor = new () => BrowserRecog;

function recogCtor(): RecogCtor | undefined {
  const w = window as unknown as {
    SpeechRecognition?: RecogCtor;
    webkitSpeechRecognition?: RecogCtor;
  };
  return w.SpeechRecognition ?? w.webkitSpeechRecognition;
}

export const canListen = (): boolean => Boolean(typeof window !== "undefined" && recogCtor());

export const listen = ({
  onPartial, onFinal, onEnd, onError,
}: {
  onPartial?: (text: string) => void;
  onFinal?: (text: string) => void;
  onEnd?: () => void;
  onError?: (error: string) => void;
}): BrowserRecog | null => {
  const Ctor = recogCtor();
  if (!Ctor) return null;
  const recognition = new Ctor();
  recognition.lang = "de-DE";
  recognition.interimResults = true;
  recognition.continuous = false;
  recognition.onresult = (event) => {
    const results = Array.from(event.results);
    const text = results.map((r) => r[0]?.transcript ?? "").join(" ");
    const last = results[results.length - 1];
    (last?.isFinal ? onFinal : onPartial)?.(text);
  };
  recognition.onend = () => onEnd?.();
  recognition.onerror = (event) => onError?.(event.error);
  recognition.start();
  return recognition;
};
