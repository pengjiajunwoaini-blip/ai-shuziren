import { create } from 'zustand'
import { Session, Message, PipelineState, LipSyncFrame, AudioState } from '../types'

interface SessionState {
  // Session
  session: Session | null;
  isConnected: boolean;
  
  // Messages
  messages: Message[];
  currentASRText: string;
  currentLLMText: string;
  
  // Pipeline state
  pipelineState: PipelineState;
  
  // Audio state
  audioState: AudioState;
  
  // Lip sync
  currentLipSync: LipSyncFrame | null;
  
  // Error
  error: string | null;
  
  // Actions
  setSession: (session: Session | null) => void;
  setConnected: (connected: boolean) => void;
  addMessage: (message: Message) => void;
  updateMessage: (id: string, updates: Partial<Message>) => void;
  setCurrentASRText: (text: string) => void;
  setCurrentLLMText: (text: string) => void;
  appendLLMText: (token: string) => void;
  setPipelineState: (state: PipelineState) => void;
  setAudioState: (state: Partial<AudioState>) => void;
  setCurrentLipSync: (frame: LipSyncFrame | null) => void;
  setError: (error: string | null) => void;
  clearMessages: () => void;
  reset: () => void;
}

const initialAudioState: AudioState = {
  isRecording: false,
  isPlaying: false,
  volume: 1,
  isMuted: false,
}

export const useSessionStore = create<SessionState>((set) => ({
  // Initial state
  session: null,
  isConnected: false,
  messages: [],
  currentASRText: '',
  currentLLMText: '',
  pipelineState: 'idle',
  audioState: initialAudioState,
  currentLipSync: null,
  error: null,
  
  // Actions
  setSession: (session) => set({ session }),
  
  setConnected: (connected) => set({ isConnected: connected }),
  
  addMessage: (message) => set((state) => ({
    messages: [...state.messages, message]
  })),
  
  updateMessage: (id, updates) => set((state) => ({
    messages: state.messages.map((msg) =>
      msg.id === id ? { ...msg, ...updates } : msg
    )
  })),
  
  setCurrentASRText: (text) => set({ currentASRText: text }),
  
  setCurrentLLMText: (text) => set({ currentLLMText: text }),
  
  appendLLMText: (token) => set((state) => ({
    currentLLMText: state.currentLLMText + token
  })),
  
  setPipelineState: (state) => set({ pipelineState: state }),
  
  setAudioState: (state) => set((prev) => ({
    audioState: { ...prev.audioState, ...state }
  })),
  
  setCurrentLipSync: (frame) => set({ currentLipSync: frame }),
  
  setError: (error) => set({ error }),
  
  clearMessages: () => set({ messages: [], currentASRText: '', currentLLMText: '' }),
  
  reset: () => set({
    session: null,
    isConnected: false,
    messages: [],
    currentASRText: '',
    currentLLMText: '',
    pipelineState: 'idle',
    audioState: initialAudioState,
    currentLipSync: null,
    error: null,
  }),
}))
