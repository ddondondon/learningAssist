/**
 * AudioWorkletプロセッサ: 入力音声をモノラルFloat32に集約し、
 * bufferSizeサンプル貯まるごとにメインスレッドへpostMessageする。
 *
 * ダウンサンプリング・PCM16変換はメインスレッド側の純粋関数
 * (lib/audio.ts。ユニットテスト対象)で行う。
 * このファイルはpublic/配下から静的配信される素のJS(ビルド対象外)。
 */
class PcmProcessor extends AudioWorkletProcessor {
  constructor(options) {
    super();
    const bufferSize =
      (options && options.processorOptions && options.processorOptions.bufferSize) ||
      4096;
    this._buffer = new Float32Array(bufferSize);
    this._length = 0;
  }

  process(inputs) {
    const input = inputs[0];
    if (!input || input.length === 0) {
      return true;
    }
    const channels = input.length;
    const frames = input[0].length;
    for (let i = 0; i < frames; i++) {
      // ステレオ入力でも動くようチャンネル平均でモノラル化
      // (タブ音声は実測channelCount:1)
      let sum = 0;
      for (let c = 0; c < channels; c++) {
        sum += input[c][i];
      }
      this._buffer[this._length++] = sum / channels;
      if (this._length === this._buffer.length) {
        const chunk = this._buffer.slice();
        this.port.postMessage(chunk, [chunk.buffer]);
        this._length = 0;
      }
    }
    return true;
  }
}

registerProcessor("pcm-processor", PcmProcessor);
