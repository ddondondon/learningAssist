"use client";

/**
 * 字幕ストリーム(ui-design.md §4-B)。
 * - interim: 薄色イタリック / final: 通常色 + [JA]行
 * - 新着時に最下部へ自動スクロール。上スクロール中は追従停止し「最新へ」を表示
 * - errorイベントは赤帯でインライン表示
 */
import { useCallback, useEffect, useRef, useState } from "react";

import { formatTime, type SubtitleLine } from "@/lib/subtitles";
import styles from "./SubtitleStream.module.css";

const NEAR_BOTTOM_PX = 40;

interface Props {
  lines: SubtitleLine[];
}

export default function SubtitleStream({ lines }: Props) {
  const scrollRef = useRef<HTMLDivElement>(null);
  const [pinnedToBottom, setPinnedToBottom] = useState(true);

  useEffect(() => {
    const el = scrollRef.current;
    if (el && pinnedToBottom) {
      el.scrollTop = el.scrollHeight;
    }
  }, [lines, pinnedToBottom]);

  const handleScroll = useCallback(() => {
    const el = scrollRef.current;
    if (!el) return;
    const nearBottom =
      el.scrollHeight - el.scrollTop - el.clientHeight < NEAR_BOTTOM_PX;
    setPinnedToBottom(nearBottom);
  }, []);

  const jumpToLatest = useCallback(() => {
    const el = scrollRef.current;
    if (el) el.scrollTop = el.scrollHeight;
    setPinnedToBottom(true);
  }, []);

  return (
    <div className={styles.wrapper}>
      <div className={styles.stream} ref={scrollRef} onScroll={handleScroll}>
        {lines.map((line, i) =>
          line.kind === "transcript" ? (
            <div key={`${line.session}:${line.id}`} className={styles.line}>
              <span className={styles.timestamp}>{formatTime(line.start)}</span>
              <div className={styles.texts}>
                <p
                  className={
                    line.state === "interim" ? styles.interim : styles.finalEn
                  }
                >
                  {line.en}
                </p>
                {line.state === "final" && line.ja !== null && (
                  <p className={styles.finalJa}>{line.ja}</p>
                )}
              </div>
            </div>
          ) : line.kind === "divider" ? (
            <div key={`div-${i}`} className={styles.divider}>
              <span>一時停止</span>
            </div>
          ) : (
            <div key={`err-${i}`} className={styles.errorBand}>
              エラー({line.code}): {line.message}
            </div>
          ),
        )}
      </div>
      {!pinnedToBottom && (
        <button className={styles.jumpButton} onClick={jumpToLatest}>
          ↓ 最新へ
        </button>
      )}
    </div>
  );
}
