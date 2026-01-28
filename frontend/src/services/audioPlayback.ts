/**
 * Audio Playback Service
 * Handles streaming audio playback with buffering
 */

export interface AudioPlaybackOptions {
  sampleRate?: number;
  onPlayStart?: () => void;
  onPlayEnd?: () => void;
  onTimeUpdate?: (currentTime: number) => void;
}

export class AudioPlaybackService {
  private audioContext: AudioContext | null = null
  private gainNode: GainNode | null = null
  private options: AudioPlaybackOptions
  private audioQueue: AudioBuffer[] = []
  private isPlaying = false
  private currentSource: AudioBufferSourceNode | null = null
  private volume = 1

  constructor(options: AudioPlaybackOptions = {}) {
    this.options = {
      sampleRate: 16000,
      ...options,
    }
  }

  async initialize(): Promise<void> {
    if (this.audioContext) return

    this.audioContext = new AudioContext({
      sampleRate: this.options.sampleRate,
    })

    this.gainNode = this.audioContext.createGain()
    this.gainNode.connect(this.audioContext.destination)
    this.gainNode.gain.value = this.volume
  }

  async addAudioChunk(data: ArrayBuffer): Promise<void> {
    if (!this.audioContext) {
      await this.initialize()
    }

    try {
      // Decode audio data
      const audioBuffer = await this.audioContext!.decodeAudioData(data.slice(0))
      this.audioQueue.push(audioBuffer)

      // Start playback if not already playing
      if (!this.isPlaying) {
        this.playNext()
      }
    } catch (error) {
      console.error('Failed to decode audio:', error)
      
      // Try to play raw PCM data
      try {
        const audioBuffer = this.createBufferFromPCM(data)
        if (audioBuffer) {
          this.audioQueue.push(audioBuffer)
          if (!this.isPlaying) {
            this.playNext()
          }
        }
      } catch (e) {
        console.error('Failed to play PCM:', e)
      }
    }
  }

  private createBufferFromPCM(data: ArrayBuffer): AudioBuffer | null {
    if (!this.audioContext) return null

    const int16Array = new Int16Array(data)
    const float32Array = new Float32Array(int16Array.length)

    for (let i = 0; i < int16Array.length; i++) {
      float32Array[i] = int16Array[i] / 32768
    }

    const audioBuffer = this.audioContext.createBuffer(
      1,
      float32Array.length,
      this.options.sampleRate!
    )
    audioBuffer.copyToChannel(float32Array, 0)

    return audioBuffer
  }

  private playNext() {
    if (this.audioQueue.length === 0 || !this.audioContext || !this.gainNode) {
      this.isPlaying = false
      this.options.onPlayEnd?.()
      return
    }

    const audioBuffer = this.audioQueue.shift()!
    
    if (!this.isPlaying) {
      this.isPlaying = true
      this.options.onPlayStart?.()
    }

    this.currentSource = this.audioContext.createBufferSource()
    this.currentSource.buffer = audioBuffer
    this.currentSource.connect(this.gainNode)

    this.currentSource.onended = () => {
      this.playNext()
    }

    this.currentSource.start()
  }

  stop() {
    if (this.currentSource) {
      this.currentSource.stop()
      this.currentSource.disconnect()
      this.currentSource = null
    }

    this.audioQueue = []
    this.isPlaying = false
    this.options.onPlayEnd?.()
  }

  pause() {
    if (this.audioContext && this.audioContext.state === 'running') {
      this.audioContext.suspend()
    }
  }

  resume() {
    if (this.audioContext && this.audioContext.state === 'suspended') {
      this.audioContext.resume()
    }
  }

  setVolume(volume: number) {
    this.volume = Math.max(0, Math.min(1, volume))
    if (this.gainNode) {
      this.gainNode.gain.value = this.volume
    }
  }

  getVolume(): number {
    return this.volume
  }

  clear() {
    this.stop()
    this.audioQueue = []
  }

  async playAudioUrl(url: string): Promise<void> {
    if (!this.audioContext) {
      await this.initialize()
    }

    try {
      const response = await fetch(url)
      const arrayBuffer = await response.arrayBuffer()
      const audioBuffer = await this.audioContext!.decodeAudioData(arrayBuffer)

      this.audioQueue.push(audioBuffer)
      if (!this.isPlaying) {
        this.playNext()
      }
    } catch (error) {
      console.error('Failed to play audio URL:', error)
    }
  }

  async playBlob(blob: Blob): Promise<void> {
    const arrayBuffer = await blob.arrayBuffer()
    await this.addAudioChunk(arrayBuffer)
  }

  dispose() {
    this.stop()
    if (this.gainNode) {
      this.gainNode.disconnect()
      this.gainNode = null
    }
    if (this.audioContext) {
      this.audioContext.close()
      this.audioContext = null
    }
  }

  get playing(): boolean {
    return this.isPlaying
  }

  get queueLength(): number {
    return this.audioQueue.length
  }
}

// Singleton instance
let audioPlaybackInstance: AudioPlaybackService | null = null

export function getAudioPlaybackService(
  options?: AudioPlaybackOptions
): AudioPlaybackService {
  if (!audioPlaybackInstance) {
    audioPlaybackInstance = new AudioPlaybackService(options)
  }
  return audioPlaybackInstance
}

export function resetAudioPlaybackService() {
  if (audioPlaybackInstance) {
    audioPlaybackInstance.dispose()
    audioPlaybackInstance = null
  }
}
