/**
 * 累計経過時間の計算。
 *
 * ヘッダーの経過時間は停止をまたいだ累計(ui-design.md §4 A-3)。
 * 「過去セッションの累計秒 + 現在セッションの経過秒」を返す純粋関数。
 */

/**
 * @param accumulatedSeconds 過去セッション分の累計秒
 * @param sessionStartedAtMs 現在セッションの開始時刻(epoch ms)。セッション外は null
 * @param nowMs 現在時刻(epoch ms)
 */
export function totalElapsedSeconds(
  accumulatedSeconds: number,
  sessionStartedAtMs: number | null,
  nowMs: number,
): number {
  if (sessionStartedAtMs === null) {
    return accumulatedSeconds;
  }
  return accumulatedSeconds + Math.floor((nowMs - sessionStartedAtMs) / 1000);
}
