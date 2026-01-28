import axios from 'axios'
import { Session, VoiceOption } from '../types'

const API_BASE = '/api/v1'

const api = axios.create({
  baseURL: API_BASE,
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
})

// Session APIs
export async function createSession(params?: {
  user_id?: string;
  device_info?: Record<string, any>;
  metadata?: Record<string, any>;
}): Promise<Session> {
  const response = await api.post('/sessions', params || {})
  return response.data
}

export async function getSession(sessionId: string): Promise<Session> {
  const response = await api.get(`/sessions/${sessionId}`)
  return response.data
}

export async function startSession(sessionId: string): Promise<void> {
  await api.post(`/sessions/${sessionId}/start`)
}

export async function stopSession(sessionId: string): Promise<void> {
  await api.post(`/sessions/${sessionId}/stop`)
}

export async function interruptSession(sessionId: string): Promise<void> {
  await api.post(`/sessions/${sessionId}/interrupt`)
}

export async function deleteSession(sessionId: string): Promise<void> {
  await api.delete(`/sessions/${sessionId}`)
}

export async function clearSessionContext(sessionId: string): Promise<void> {
  await api.post(`/sessions/${sessionId}/clear-context`)
}

// WebRTC APIs
export async function sendWebRTCOffer(
  sessionId: string,
  offer: RTCSessionDescriptionInit
): Promise<RTCSessionDescriptionInit> {
  const response = await api.post(`/sessions/${sessionId}/webrtc/offer`, {
    sdp: offer.sdp,
    type: offer.type,
  })
  return response.data
}

export async function sendICECandidate(
  sessionId: string,
  candidate: RTCIceCandidate
): Promise<void> {
  await api.post(`/sessions/${sessionId}/webrtc/ice-candidate`, {
    candidate: candidate.candidate,
    sdpMid: candidate.sdpMid,
    sdpMLineIndex: candidate.sdpMLineIndex,
  })
}

// TTS APIs
export async function synthesizeSpeech(params: {
  text: string;
  voice?: string;
  rate?: string;
  pitch?: string;
}): Promise<Blob> {
  const response = await api.post('/tts/synthesize', params, {
    responseType: 'blob',
  })
  return response.data
}

export async function listVoices(): Promise<VoiceOption[]> {
  const response = await api.get('/tts/voices')
  return response.data.voices
}

// Chat API (SSE)
export function textChat(
  sessionId: string,
  text: string,
  onMessage: (data: any) => void,
  onError?: (error: Error) => void
): () => void {
  const controller = new AbortController()
  
  fetch(`${API_BASE}/sessions/${sessionId}/chat`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ text }),
    signal: controller.signal,
  })
    .then(async (response) => {
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`)
      }
      
      const reader = response.body?.getReader()
      if (!reader) return
      
      const decoder = new TextDecoder()
      
      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        
        const text = decoder.decode(value)
        const lines = text.split('\n')
        
        for (const line of lines) {
          if (line.startsWith('data: ')) {
            const data = line.slice(6)
            if (data === '[DONE]') {
              return
            }
            try {
              const parsed = JSON.parse(data)
              onMessage(parsed)
            } catch (e) {
              // Ignore parse errors
            }
          }
        }
      }
    })
    .catch((error) => {
      if (error.name !== 'AbortError') {
        onError?.(error)
      }
    })
  
  return () => controller.abort()
}

// Health check
export async function healthCheck(): Promise<{ status: string }> {
  const response = await api.get('/health')
  return response.data
}

export default api
