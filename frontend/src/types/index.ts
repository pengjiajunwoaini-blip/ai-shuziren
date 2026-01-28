// Session types
export interface Session {
  id: string;
  user_id?: string;
  status: SessionStatus;
  created_at: string;
  stream_config?: StreamConfig;
  webrtc_config?: WebRTCConfig;
}

export type SessionStatus = 
  | 'initializing'
  | 'connecting'
  | 'active'
  | 'paused'
  | 'interrupted'
  | 'closing'
  | 'closed'
  | 'error';

export interface StreamConfig {
  upstream: {
    id: string;
    rtmp_url: string;
    webrtc_url: string;
  };
  downstream: {
    id: string;
    rtmp_url: string;
    webrtc_url: string;
    hls_url: string;
  };
}

export interface WebRTCConfig {
  ice_servers: ICEServer[];
}

export interface ICEServer {
  urls: string | string[];
  username?: string;
  credential?: string;
}

// Message types
export interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: number;
  status?: 'pending' | 'streaming' | 'complete' | 'error';
  audio_url?: string;
}

// WebSocket message types
export interface WSMessage {
  type: string;
  [key: string]: any;
}

export interface ASRMessage extends WSMessage {
  type: 'asr_partial' | 'asr_final';
  text: string;
  timestamp: number;
}

export interface LLMTokenMessage extends WSMessage {
  type: 'llm_token';
  token: string;
  timestamp: number;
}

export interface StatusMessage extends WSMessage {
  type: 'status';
  state: string;
  metrics?: Record<string, number>;
}

export interface LipSyncFrame {
  timestamp: number;
  viseme: string;
  weight: number;
  mouth_open: number;
  mouth_wide: number;
}

export interface LipSyncMessage extends WSMessage {
  type: 'lipsync';
  frame: LipSyncFrame;
}

// Pipeline state
export type PipelineState = 
  | 'idle'
  | 'listening'
  | 'processing_asr'
  | 'processing_llm'
  | 'generating_audio'
  | 'playing'
  | 'interrupted'
  | 'error';

// Voice settings
export interface VoiceSettings {
  voice: string;
  rate: string;
  pitch: string;
  volume: string;
}

// Voice option
export interface VoiceOption {
  name: string;
  locale: string;
  gender: string;
}

// Audio state
export interface AudioState {
  isRecording: boolean;
  isPlaying: boolean;
  volume: number;
  isMuted: boolean;
}

// Digital Human state
export interface DigitalHumanState {
  isLoaded: boolean;
  isSpeaking: boolean;
  currentViseme: string;
  mouthOpen: number;
  mouthWide: number;
}
