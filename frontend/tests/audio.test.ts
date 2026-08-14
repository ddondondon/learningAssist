/** 音声変換純粋関数: ダウンサンプリング(実サンプルレート→16k)・PCM16変換の境界値。 */
import { describe, expect, it } from "vitest";

import { downsampleTo16k, float32ToPcm16 } from "../lib/audio";

describe("float32ToPcm16", () => {
  it("0.0 は 0 になる", () => {
    expect(Array.from(float32ToPcm16(new Float32Array([0])))).toEqual([0]);
  });

  it("1.0 は 32767、-1.0 は -32768 になる(境界値)", () => {
    const out = float32ToPcm16(new Float32Array([1.0, -1.0]));
    expect(Array.from(out)).toEqual([32767, -32768]);
  });

  it("範囲外はクリッピングされる", () => {
    const out = float32ToPcm16(new Float32Array([1.5, 2.0, -1.5, -100]));
    expect(Array.from(out)).toEqual([32767, 32767, -32768, -32768]);
  });

  it("中間値はスケールされる(0.5 → 約16384)", () => {
    const out = float32ToPcm16(new Float32Array([0.5, -0.5]));
    expect(out[0]).toBeGreaterThanOrEqual(16383);
    expect(out[0]).toBeLessThanOrEqual(16384);
    expect(out[1]).toBeGreaterThanOrEqual(-16384);
    expect(out[1]).toBeLessThanOrEqual(-16383);
  });

  it("入力と同じ長さの配列を返す", () => {
    expect(float32ToPcm16(new Float32Array(480)).length).toBe(480);
  });
});

describe("downsampleTo16k", () => {
  it("48kHz入力: 出力長は1/3になる", () => {
    const input = new Float32Array(48000); // 1秒分
    expect(downsampleTo16k(input, 48000).length).toBe(16000);
  });

  it("44.1kHz入力(非整数比): 出力長は floor(n * 16000 / 44100)", () => {
    const input = new Float32Array(44100); // 1秒分
    expect(downsampleTo16k(input, 44100).length).toBe(16000);
    expect(downsampleTo16k(new Float32Array(1000), 44100).length).toBe(
      Math.floor((1000 * 16000) / 44100),
    );
  });

  it("16kHz入力はそのまま返す", () => {
    const input = new Float32Array([0.1, 0.2, 0.3]);
    const out = downsampleTo16k(input, 16000);
    expect(Array.from(out)).toEqual([
      expect.closeTo(0.1, 5),
      expect.closeTo(0.2, 5),
      expect.closeTo(0.3, 5),
    ]);
  });

  it("一定値の信号は一定値のまま", () => {
    const input = new Float32Array(4800).fill(0.25);
    const out = downsampleTo16k(input, 48000);
    expect(out.length).toBe(1600);
    for (const v of out) expect(v).toBeCloseTo(0.25, 5);
  });

  it("単調増加の信号は単調増加のまま(線形補間の妥当性)", () => {
    const input = new Float32Array(4800);
    for (let i = 0; i < input.length; i++) input[i] = i / input.length;
    const out = downsampleTo16k(input, 48000);
    for (let i = 1; i < out.length; i++) {
      expect(out[i]).toBeGreaterThan(out[i - 1]);
    }
  });

  it("空入力は空出力", () => {
    expect(downsampleTo16k(new Float32Array(0), 48000).length).toBe(0);
  });
});
