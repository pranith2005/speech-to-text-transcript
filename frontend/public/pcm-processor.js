/**
 * AudioWorkletProcessor that downsamples incoming microphone Float32 audio
 * to 16 kHz mono 16-bit little-endian PCM and emits chunks + RMS level.
 */
class PcmProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    this._targetRate = 16000;
    this._chunkSamples = 1600; // 100ms at 16 kHz
    this._buffer = new Int16Array(this._chunkSamples);
    this._writeIndex = 0;
  }

  process(inputs) {
    const input = inputs[0];
    if (!input || !input[0] || input[0].length === 0) {
      return true;
    }

    const channel = input[0];
    const ratio = sampleRate / this._targetRate;

    // Calculate RMS for UI mic level meter
    let sumSq = 0;
    for (let i = 0; i < channel.length; i++) {
      sumSq += channel[i] * channel[i];
    }
    const rms = Math.sqrt(sumSq / channel.length);

    if (Math.abs(ratio - 1) < 0.01) {
      for (let i = 0; i < channel.length; i++) {
        this._pushSample(channel[i], rms);
      }
    } else {
      const outLength = Math.floor(channel.length / ratio);
      for (let i = 0; i < outLength; i++) {
        const srcIdx = Math.min(channel.length - 1, Math.floor(i * ratio));
        this._pushSample(channel[srcIdx], rms);
      }
    }

    return true;
  }

  _pushSample(floatSample, rms) {
    const clamped = Math.max(-1, Math.min(1, floatSample));
    this._buffer[this._writeIndex++] =
      clamped < 0 ? clamped * 0x8000 : clamped * 0x7fff;

    if (this._writeIndex >= this._chunkSamples) {
      const copy = new Int16Array(this._buffer);
      this.port.postMessage(
        { pcm: copy.buffer, level: rms },
        [copy.buffer]
      );
      this._writeIndex = 0;
    }
  }
}

registerProcessor("pcm-processor", PcmProcessor);
