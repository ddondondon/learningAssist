/**
 * 音声変換の純粋関数。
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
  if (inputRate === TARGET_SAMPLE_RATE) {
    return input;
  }
  const ratio = inputRate / TARGET_SAMPLE_RATE;
  const outLength = Math.floor((input.length * TARGET_SAMPLE_RATE) / inputRate);
  const out = new Float32Array(outLength);
  for (let i = 0; i < outLength; i++) {
    const pos = i * ratio;
    const i0 = Math.floor(pos);
    const i1 = Math.min(i0 + 1, input.length - 1);
    const frac = pos - i0;
    out[i] = input[i0] * (1 - frac) + input[i1] * frac;
  }
  return out;
}

/**
 * Float32(-1.0〜1.0)をPCM16に変換する。範囲外はクリッピングする。
 * 1.0 → 32767、-1.0 → -32768。
 */
export function float32ToPcm16(samples: Float32Array): Int16Array {
  const out = new Int16Array(samples.length);
  for (let i = 0; i < samples.length; i++) {
    const clamped = Math.max(-1, Math.min(1, samples[i]));
    out[i] = Math.round(clamped < 0 ? clamped * 32768 : clamped * 32767);
  }
  return out;
}
