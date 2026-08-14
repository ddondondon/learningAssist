/**
 * 音声変換の純粋関数(スタブ — 手順5で実装)。
 *
 * AudioWorkletから受け取ったFloat32 PCMを、実サンプルレート起点で
 * 16kHzモノラルPCM16へ変換する(spec.md §8。48kHz固定と決め打ちしない)。
 */

export const TARGET_SAMPLE_RATE = 16000;

/**
 * 任意の入力サンプルレートから16kHzへ線形補間でダウンサンプリングする。
 * 出力長は floor(input.length * 16000 / inputRate)。
 * inputRate === 16000 の場合は入力をそのまま返す。
 */
export function downsampleTo16k(
  input: Float32Array,
  inputRate: number,
): Float32Array {
  void input;
  void inputRate;
  throw new Error("not implemented");
}

/**
 * Float32(-1.0〜1.0)をPCM16に変換する。範囲外はクリッピングする。
 * 1.0 → 32767、-1.0 → -32768。
 */
export function float32ToPcm16(samples: Float32Array): Int16Array {
  void samples;
  throw new Error("not implemented");
}
