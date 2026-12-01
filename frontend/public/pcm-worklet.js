/* Actual mono microphone samples → little-endian PCM16, 16 kHz, 100 ms packets. */
class WorkstationPCM extends AudioWorkletProcessor {
  constructor() {
    super()
    if (sampleRate < 16000) throw new Error('A microphone context of at least 16 kHz is required.')
    this.phase = 0
    this.sum = 0
    this.count = 0
    this.offset = 0
    this.squared = 0
    this.buffer = new ArrayBuffer(3200)
    this.view = new DataView(this.buffer)
    this.muted = false
    this.port.onmessage = event => {
      if (event.data?.type === 'mute') {
        this.muted = Boolean(event.data.value)
        this.phase = this.sum = this.count = this.offset = this.squared = 0
      }
    }
  }
  process(inputs, outputs) {
    for (const channel of outputs[0] || []) channel.fill(0)
    const channels = inputs[0]
    if (!channels?.length || this.muted) return true
    for (let index = 0; index < channels[0].length; index++) {
      let sample = 0
      for (const channel of channels) sample += channel[index] || 0
      sample /= channels.length
      this.sum += sample
      this.count++
      this.phase += 16000
      if (this.phase >= sampleRate) {
        const value = Math.max(-1, Math.min(1, this.sum / this.count))
        this.view.setInt16(this.offset * 2, Math.round(value * (value < 0 ? 32768 : 32767)), true)
        this.squared += value * value
        this.offset++
        this.phase -= sampleRate
        this.sum = this.count = 0
        if (this.offset === 1600) {
          this.port.postMessage({ pcm: this.buffer, level: Math.sqrt(this.squared / 1600), sample_rate: 16000 }, [this.buffer])
          this.buffer = new ArrayBuffer(3200)
          this.view = new DataView(this.buffer)
          this.offset = this.squared = 0
        }
      }
    }
    return true
  }
}
registerProcessor('workstation-pcm', WorkstationPCM)
