/**
 * Audio Capture Service
 * Handles microphone input with noise suppression and VAD
 */

export interface AudioCaptureOptions {
  sampleRate?: number;
  channelCount?: number;
  echoCancellation?: boolean;
  noiseSuppression?: boolean;
  autoGainControl?: boolean;
  onAudioData?: (data: Float32Array) => void;
  onVADChange?: (isSpeaking: boolean) => void;
  onVolumeChange?: (volume: number) => void;
}

export class AudioCaptureService {
  private stream: MediaStream | null = null
  private audioContext: AudioContext | null = null
  private sourceNode: MediaStreamAudioSourceNode | null = null
  private processorNode: ScriptProcessorNode | null = null
  private analyserNode: AnalyserNode | null = null
  private options: AudioCaptureOptions
  private isCapturing = false
  
  // VAD state
  private vadThreshold = 0.02
  private vadSilenceFrames = 0
  private vadMaxSilenceFrames = 30 // ~0.5 seconds at 60fps
  private isSpeaking = false

  constructor(options: AudioCaptureOptions = {}) {
    this.options = {
      sampleRate: 16000,
      channelCount: 1,
      echoCancellation: true,
      noiseSuppression: true,
      autoGainControl: true,
      ...options,
    }
  }

  async start(): Promise<void> {
    if (this.isCapturing) return

    try {
      // Request microphone access
      this.stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          sampleRate: this.options.sampleRate,
          channelCount: this.options.channelCount,
          echoCancellation: this.options.echoCancellation,
          noiseSuppression: this.options.noiseSuppression,
          autoGainControl: this.options.autoGainControl,
        },
      })

      // Create audio context
      this.audioContext = new AudioContext({
        sampleRate: this.options.sampleRate,
      })

      // Create source node
      this.sourceNode = this.audioContext.createMediaStreamSource(this.stream)

      // Create analyser for volume detection
      this.analyserNode = this.audioContext.createAnalyser()
      this.analyserNode.fftSize = 256
      this.sourceNode.connect(this.analyserNode)

      // Create processor node for raw audio data
      const bufferSize = 4096
      this.processorNode = this.audioContext.createScriptProcessor(
        bufferSize,
        1,
        1
      )

      this.processorNode.onaudioprocess = (event) => {
        const inputData = event.inputBuffer.getChannelData(0)
        
        // Calculate volume
        const volume = this.calculateVolume(inputData)
        this.options.onVolumeChange?.(volume)

        // VAD detection
        this.detectVAD(volume)

        // Send audio data
        if (this.isSpeaking) {
          const audioData = new Float32Array(inputData)
          this.options.onAudioData?.(audioData)
        }
      }

      this.sourceNode.connect(this.processorNode)
      this.processorNode.connect(this.audioContext.destination)

      this.isCapturing = true
      console.log('Audio capture started')
    } catch (error) {
      console.error('Failed to start audio capture:', error)
      throw error
    }
  }

  stop() {
    if (!this.isCapturing) return

    // Disconnect nodes
    if (this.processorNode) {
      this.processorNode.disconnect()
      this.processorNode = null
    }

    if (this.analyserNode) {
      this.analyserNode.disconnect()
      this.analyserNode = null
    }

    if (this.sourceNode) {
      this.sourceNode.disconnect()
      this.sourceNode = null
    }

    // Close audio context
    if (this.audioContext) {
      this.audioContext.close()
      this.audioContext = null
    }

    // Stop media stream
    if (this.stream) {
      this.stream.getTracks().forEach((track) => track.stop())
      this.stream = null
    }

    this.isCapturing = false
    this.isSpeaking = false
    console.log('Audio capture stopped')
  }

  private calculateVolume(data: Float32Array): number {
    let sum = 0
    for (let i = 0; i < data.length; i++) {
      sum += data[i] * data[i]
    }
    return Math.sqrt(sum / data.length)
  }

  private detectVAD(volume: number) {
    const wasSpeaking = this.isSpeaking

    if (volume > this.vadThreshold) {
      this.vadSilenceFrames = 0
      this.isSpeaking = true
    } else {
      this.vadSilenceFrames++
      if (this.vadSilenceFrames >= this.vadMaxSilenceFrames) {
        this.isSpeaking = false
      }
    }

    if (wasSpeaking !== this.isSpeaking) {
      this.options.onVADChange?.(this.isSpeaking)
    }
  }

  setVADThreshold(threshold: number) {
    this.vadThreshold = threshold
  }

  getVolume(): number {
    if (!this.analyserNode) return 0

    const dataArray = new Uint8Array(this.analyserNode.frequencyBinCount)
    this.analyserNode.getByteFrequencyData(dataArray)

    let sum = 0
    for (let i = 0; i < dataArray.length; i++) {
      sum += dataArray[i]
    }
    return sum / dataArray.length / 255
  }

  get isActive(): boolean {
    return this.isCapturing
  }

  get speaking(): boolean {
    return this.isSpeaking
  }
}

// Convert Float32Array to Int16Array for transmission
export function float32ToInt16(float32Array: Float32Array): Int16Array {
  const int16Array = new Int16Array(float32Array.length)
  for (let i = 0; i < float32Array.length; i++) {
    const s = Math.max(-1, Math.min(1, float32Array[i]))
    int16Array[i] = s < 0 ? s * 0x8000 : s * 0x7fff
  }
  return int16Array
}

// Resample audio to target sample rate
export function resampleAudio(
  inputData: Float32Array,
  inputSampleRate: number,
  outputSampleRate: number
): Float32Array {
  if (inputSampleRate === outputSampleRate) {
    return inputData
  }

  const ratio = inputSampleRate / outputSampleRate
  const outputLength = Math.round(inputData.length / ratio)
  const outputData = new Float32Array(outputLength)

  for (let i = 0; i < outputLength; i++) {
    const srcIndex = i * ratio
    const srcIndexFloor = Math.floor(srcIndex)
    const srcIndexCeil = Math.min(srcIndexFloor + 1, inputData.length - 1)
    const t = srcIndex - srcIndexFloor

    outputData[i] =
      inputData[srcIndexFloor] * (1 - t) + inputData[srcIndexCeil] * t
  }

  return outputData
}

// Singleton instance
let audioCaptureInstance: AudioCaptureService | null = null

export function getAudioCaptureService(
  options?: AudioCaptureOptions
): AudioCaptureService {
  if (!audioCaptureInstance) {
    audioCaptureInstance = new AudioCaptureService(options)
  }
  return audioCaptureInstance
}

export function resetAudioCaptureService() {
  if (audioCaptureInstance) {
    audioCaptureInstance.stop()
    audioCaptureInstance = null
  }
}
