"use client";

/** ヘッダー(ui-design.md §4-A)。接続状態・経過時間・開始/停止ボタン。 */
import { formatTime } from "@/lib/subtitles";
import type { CaptureStatus } from "../useCaptureSession";
import styles from "./Header.module.css";

const STATUS_LABEL: Record<CaptureStatus, string> = {
  idle: "未接続",
  connecting: "接続中…",
  capturing: "キャプチャ中",
  error: "エラー",
};

interface Props {
  status: CaptureStatus;
  elapsedSeconds: number;
  onStart: () => void;
  onStop: () => void;
}

export default function Header({ status, elapsedSeconds, onStart, onStop }: Props) {
  const isCapturing = status === "capturing";
  return (
    <header className={styles.header}>
      <h1 className={styles.title}>learningAssist</h1>
      <div className={styles.right}>
        <span className={`${styles.status} ${styles[status]}`}>
          <span className={styles.dot} aria-hidden />
          {STATUS_LABEL[status]}
        </span>
        {isCapturing && (
          <span className={styles.elapsed}>{formatTime(elapsedSeconds)}</span>
        )}
        <button
          className={styles.button}
          onClick={isCapturing ? onStop : onStart}
          disabled={status === "connecting"}
        >
          {isCapturing ? "停止" : "キャプチャを開始"}
        </button>
      </div>
    </header>
  );
}
