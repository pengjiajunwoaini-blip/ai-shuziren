import { WSMessage } from '../types'

type MessageHandler = (message: WSMessage) => void
type BinaryHandler = (data: ArrayBuffer) => void

interface WebSocketServiceOptions {
  onMessage?: MessageHandler;
  onBinary?: BinaryHandler;
  onConnect?: () => void;
  onDisconnect?: () => void;
  onError?: (error: Event) => void;
  reconnect?: boolean;
  reconnectInterval?: number;
  maxReconnectAttempts?: number;
}

export class WebSocketService {
  private ws: WebSocket | null = null
  private sessionId: string | null = null
  private options: WebSocketServiceOptions
  private reconnectAttempts = 0
  private reconnectTimer: NodeJS.Timeout | null = null
  private pingTimer: NodeJS.Timeout | null = null
  private isClosing = false

  constructor(options: WebSocketServiceOptions = {}) {
    this.options = {
      reconnect: true,
      reconnectInterval: 3000,
      maxReconnectAttempts: 5,
      ...options,
    }
  }

  connect(sessionId: string): Promise<void> {
    return new Promise((resolve, reject) => {
      this.sessionId = sessionId
      this.isClosing = false
      
      const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
      const host = window.location.host
      const url = `${protocol}//${host}/api/v1/ws/${sessionId}`

      try {
        this.ws = new WebSocket(url)
        this.ws.binaryType = 'arraybuffer'

        this.ws.onopen = () => {
          console.log('WebSocket connected')
          this.reconnectAttempts = 0
          this.startPing()
          this.options.onConnect?.()
          resolve()
        }

        this.ws.onmessage = (event) => {
          if (event.data instanceof ArrayBuffer) {
            this.options.onBinary?.(event.data)
          } else {
            try {
              const message = JSON.parse(event.data) as WSMessage
              this.handleMessage(message)
            } catch (e) {
              console.error('Failed to parse WebSocket message:', e)
            }
          }
        }

        this.ws.onclose = (event) => {
          console.log('WebSocket closed:', event.code, event.reason)
          this.stopPing()
          this.options.onDisconnect?.()
          
          if (!this.isClosing && this.options.reconnect) {
            this.attemptReconnect()
          }
        }

        this.ws.onerror = (error) => {
          console.error('WebSocket error:', error)
          this.options.onError?.(error)
          reject(error)
        }
      } catch (error) {
        reject(error)
      }
    })
  }

  private handleMessage(message: WSMessage) {
    if (message.type === 'pong') {
      return // Ignore pong messages
    }
    this.options.onMessage?.(message)
  }

  private startPing() {
    this.pingTimer = setInterval(() => {
      this.send({ type: 'ping' })
    }, 30000)
  }

  private stopPing() {
    if (this.pingTimer) {
      clearInterval(this.pingTimer)
      this.pingTimer = null
    }
  }

  private attemptReconnect() {
    if (
      this.reconnectAttempts >= (this.options.maxReconnectAttempts || 5) ||
      !this.sessionId
    ) {
      console.log('Max reconnect attempts reached')
      return
    }

    this.reconnectAttempts++
    console.log(`Attempting reconnect ${this.reconnectAttempts}...`)

    this.reconnectTimer = setTimeout(() => {
      this.connect(this.sessionId!)
    }, this.options.reconnectInterval)
  }

  disconnect() {
    this.isClosing = true
    this.stopPing()
    
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer)
      this.reconnectTimer = null
    }
    
    if (this.ws) {
      this.ws.close(1000, 'Client disconnect')
      this.ws = null
    }
    
    this.sessionId = null
    this.reconnectAttempts = 0
  }

  send(data: object) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(data))
    }
  }

  sendBinary(data: ArrayBuffer | Blob) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(data)
    }
  }

  // Audio control methods
  startAudio() {
    this.send({ type: 'audio_start' })
  }

  endAudio() {
    this.send({ type: 'audio_end' })
  }

  sendAudioChunk(chunk: ArrayBuffer, sampleRate: number = 16000) {
    // Send as base64 encoded JSON
    const base64 = btoa(
      String.fromCharCode(...new Uint8Array(chunk))
    )
    this.send({
      type: 'audio',
      data: base64,
      sample_rate: sampleRate,
    })
  }

  sendText(text: string) {
    this.send({
      type: 'text',
      data: text,
    })
  }

  interrupt() {
    this.send({ type: 'interrupt' })
  }

  control(action: 'start' | 'stop' | 'clear_context') {
    this.send({
      type: 'control',
      action,
    })
  }

  get isConnected(): boolean {
    return this.ws?.readyState === WebSocket.OPEN
  }
}

// Singleton instance
let wsInstance: WebSocketService | null = null

export function getWebSocketService(options?: WebSocketServiceOptions): WebSocketService {
  if (!wsInstance) {
    wsInstance = new WebSocketService(options)
  }
  return wsInstance
}

export function resetWebSocketService() {
  if (wsInstance) {
    wsInstance.disconnect()
    wsInstance = null
  }
}
