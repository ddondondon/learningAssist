"use client";

/** メイン画面 SC-01(ui-design.md)。1画面構成。 */
import EntityPanel from "./components/EntityPanel";
import Header from "./components/Header";
import SubtitleStream from "./components/SubtitleStream";
import styles from "./page.module.css";
import { useCaptureSession } from "./useCaptureSession";

export default function Home() {
  const { status, subtitles, entities, elapsedSeconds, notice, start, stop } =
    useCaptureSession();
  const showStartPanel = status === "idle" && subtitles.lines.length === 0;

  return (
    <div className={styles.container}>
      <Header
        status={status}
        elapsedSeconds={elapsedSeconds}
        onStart={start}
        onStop={stop}
      />
      <main className={styles.main}>
        {notice && <p className={styles.notice}>{notice}</p>}
        {showStartPanel ? (
          <div className={styles.startPanel}>
            <button className={styles.startButton} onClick={start}>
              キャプチャを開始
            </button>
            <p className={styles.startHint}>
              YouTubeのタブを「タブの音声も共有する」に
              <br />
              チェックして選択してください
            </p>
          </div>
        ) : (
          <SubtitleStream lines={subtitles.lines} />
        )}
      </main>
      <EntityPanel state={entities} />
    </div>
  );
}
