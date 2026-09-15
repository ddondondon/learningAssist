"use client";

/**
 * キャプチャセッションの状態管理フック。
 *
 * 画面状態遷移は ui-design.md §5 に従う:
 * idle → connecting → capturing → idle / error
 * WebSocket切断・エラー時はメディアトラックを確実に停止する(リソースリーク防止)。
 * 自動再接続は行わない(スコープ外)。
 */
import { useCallback, useEffect, useRef, useState } from "react";

import { downsampleTo16k, float32ToPcm16 } from "@/lib/audio";
import { totalElapsedSeconds } from "@/lib/elapsed";
import {
  INITIAL_ENTITY_STATE,
  applyEntityEvent,
  startNewEntitySession,
  type EntityPanelState,
} from "@/lib/entities";
import { parseServerEvent } from "@/lib/events";
import {
  INITIAL_SUBTITLE_STATE,
  applyServerEvent,
  startNewSession,
  type SubtitleState,
} from "@/lib/subtitles";
import type { StartMessage, StopMessage } from "@/lib/types";

export type CaptureStatus = "idle" | "connecting" | "capturing" | "error";

const WS_URL =
  process.env.NEXT_PUBLIC_WS_URL ?? "ws://127.0.0.1:8000/ws/audio";
const SEND_INTERVAL_MS = 250;
const WORKLET_URL = "/worklet/pcm-processor.js";

const START_MESSAGE: StartMessage = {
  type: "start",
  sample_rate: 16000,
  channels: 1,
  format: "pcm16",
};
const STOP_MESSAGE: StopMessage = { type: "stop" };

interface SessionResources {
  ws: WebSocket | null;
  stream: MediaStream | null;
  audioContext: AudioContext | null;
  sendTimer: ReturnType<typeof setInterval> | null;
  elapsedTimer: ReturnType<typeof setInterval> | null;
  pcmQueue: Int16Array[];
  userStopping: boolean;
}

function emptyResources(): SessionResources {
  return {
    ws: null,
    stream: null,
    audioContext: null,
    sendTimer: null,
    elapsedTimer: null,
    pcmQueue: [],
    userStopping: false,
  };
}

export function useCaptureSession() {
  const [status, setStatus] = useState<CaptureStatus>("idle");
  const [subtitles, setSubtitles] = useState<SubtitleState>(INITIAL_SUBTITLE_STATE);
  const [entities, setEntities] = useState<EntityPanelState>(INITIAL_ENTITY_STATE);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [notice, setNotice] = useState<string | null>(null);

  const res = useRef<SessionResources>(emptyResources());
  const statusRef = useRef<CaptureStatus>("idle");
  // 累計経過時間(停止をまたいで累積。ui-design.md §4 A-3)
  const accumulatedSecondsRef = useRef(0);
  const sessionStartedAtRef = useRef<number | null>(null);

  const updateStatus = useCallback((next: CaptureStatus) => {
    statusRef.current = next;
    setStatus(next);
  }, []);

  /** 現在セッションの経過分を累計へ繰り入れる(停止・切断時に呼ぶ)。 */
  const settleElapsed = useCallback(() => {
    accumulatedSecondsRef.current = totalElapsedSeconds(
      accumulatedSecondsRef.current,
      sessionStartedAtRef.current,
      Date.now(),
    );
    sessionStartedAtRef.current = null;
  }, []);

  /** メディア・WS・タイマーを全て解放する(状態は変更しない)。 */
  const releaseResources = useCallback(() => {
    const r = res.current;
    if (r.sendTimer !== null) clearInterval(r.sendTimer);
    if (r.elapsedTimer !== null) clearInterval(r.elapsedTimer);
    r.stream?.getTracks().forEach((track) => track.stop());
    if (r.ws && r.ws.readyState <= WebSocket.OPEN) {
      r.ws.onclose = null; // 意図した切断でoncloseハンドラを走らせない
      r.ws.close();
    }
    void r.audioContext?.close().catch(() => undefined);
    res.current = emptyResources();
  }, []);

  /** 停止ボタン・トラックended・アンマウント時の正常停止。字幕は残す。 */
  const stop = useCallback(() => {
    const r = res.current;
    if (r.userStopping) return;
    r.userStopping = true;
    if (r.ws?.readyState === WebSocket.OPEN) {
      r.ws.send(JSON.stringify(STOP_MESSAGE));
    }
    settleElapsed();
    releaseResources();
    updateStatus("idle");
  }, [releaseResources, settleElapsed, updateStatus]);

  /** recoverable=false エラーなどの致命的停止。 */
  const fatalStop = useCallback(() => {
    settleElapsed();
    releaseResources();
    updateStatus("error");
  }, [releaseResources, settleElapsed, updateStatus]);

  const flushAudio = useCallback(() => {
    const r = res.current;
    if (!r.ws || r.ws.readyState !== WebSocket.OPEN || r.pcmQueue.length === 0) {
      return;
    }
    const total = r.pcmQueue.reduce((n, c) => n + c.length, 0);
    const merged = new Int16Array(total);
    let offset = 0;
    for (const chunk of r.pcmQueue) {
      merged.set(chunk, offset);
      offset += chunk.length;
    }
    r.pcmQueue = [];
    r.ws.send(merged.buffer);
  }, []);

  const start = useCallback(async () => {
    if (statusRef.current === "connecting" || statusRef.current === "capturing") {
      return;
    }
    setNotice(null);
    // セッション開始: 区切り行挿入・fatal解除・セッション番号更新・
    // タイムスタンプ累計換算用オフセット設定(ui-design.md §6)
    setSubtitles((s) => startNewSession(s, accumulatedSecondsRef.current));
    setEntities(startNewEntitySession); // カードはセッション内スコープ(ui-design.md §4-C)
    updateStatus("connecting");

    // 1. タブ共有(video必須。取得後に即破棄)
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getDisplayMedia({
        video: true,
        audio: {
          // タブ音声に不要な音声処理をOFFにする(スパイクでデフォルトONを確認)
          echoCancellation: false,
          noiseSuppression: false,
          autoGainControl: false,
        },
      });
    } catch {
      setNotice("画面共有がキャンセルされました。");
      updateStatus("idle");
      return;
    }
    stream.getVideoTracks().forEach((track) => {
      track.stop();
      stream.removeTrack(track);
    });
    const audioTrack = stream.getAudioTracks()[0];
    if (!audioTrack) {
      stream.getTracks().forEach((track) => track.stop());
      setNotice(
        "音声トラックが取得できませんでした。「タブの音声も共有する」にチェックしてください。",
      );
      updateStatus("idle");
      return;
    }

    const r = res.current;
    r.stream = stream;
    audioTrack.addEventListener("ended", () => {
      // ブラウザ側の共有停止ボタン
      if (!res.current.userStopping) stop();
    });

    // 2. WebSocket接続
    const ws = new WebSocket(WS_URL);
    ws.binaryType = "arraybuffer";
    r.ws = ws;

    ws.onmessage = (event: MessageEvent<string>) => {
      const serverEvent = parseServerEvent(event.data);
      if (serverEvent === null) return; // 不正イベントは無視
      setSubtitles((s) => applyServerEvent(s, serverEvent));
      setEntities((s) => applyEntityEvent(s, serverEvent));
      if (serverEvent.type === "error" && !serverEvent.recoverable) {
        fatalStop();
      }
    };

    ws.onclose = () => {
      // 予期しない切断(正常停止はreleaseResourcesでoncloseを外している)
      if (statusRef.current === "error") return;
      settleElapsed();
      releaseResources();
      setNotice("サーバーとの接続が切断されました。");
      updateStatus("idle");
    };

    ws.onopen = async () => {
      ws.send(JSON.stringify(START_MESSAGE));

      // 3. AudioWorkletで音声取得 → 純粋関数で16kHz PCM16へ変換
      try {
        const audioContext = new AudioContext();
        r.audioContext = audioContext;
        await audioContext.audioWorklet.addModule(WORKLET_URL);
        const source = audioContext.createMediaStreamSource(
          new MediaStream([audioTrack]),
        );
        const worklet = new AudioWorkletNode(audioContext, "pcm-processor");
        worklet.port.onmessage = (e: MessageEvent<Float32Array>) => {
          const downsampled = downsampleTo16k(e.data, audioContext.sampleRate);
          res.current.pcmQueue.push(float32ToPcm16(downsampled));
        };
        source.connect(worklet);
        worklet.connect(audioContext.destination); // 出力は無音(processorが出力を書かない)
      } catch {
        setNotice("音声処理の初期化に失敗しました。");
        releaseResources();
        updateStatus("idle");
        return;
      }

      r.sendTimer = setInterval(flushAudio, SEND_INTERVAL_MS);
      sessionStartedAtRef.current = Date.now();
      setElapsedSeconds(accumulatedSecondsRef.current);
      r.elapsedTimer = setInterval(() => {
        setElapsedSeconds(
          totalElapsedSeconds(
            accumulatedSecondsRef.current,
            sessionStartedAtRef.current,
            Date.now(),
          ),
        );
      }, 1000);
      updateStatus("capturing");
    };
  }, [flushAudio, fatalStop, releaseResources, settleElapsed, stop, updateStatus]);

  // アンマウント時のリソース解放
  useEffect(() => {
    return () => releaseResources();
  }, [releaseResources]);

  return { status, subtitles, entities, elapsedSeconds, notice, start, stop };
}
