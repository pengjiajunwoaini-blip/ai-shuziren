import { useEffect, useCallback, useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import {
  ArrowLeft,
  Settings,
  X,
  Volume2,
  VolumeX,
  RefreshCw,
  Loader2,
} from 'lucide-react'
import { Button } from '@/components/ui/Button'
import { VoiceButton } from '@/components/VoiceButton'
import { ChatPanel } from '@/components/ChatPanel'
import { StatusIndicator } from '@/components/StatusIndicator'
import { DigitalHuman } from '@/components/DigitalHuman'
import { useSessionStore } from '@/store/sessionStore'
import { getSession, startSession } from '@/services/api'
import {
  getWebSocketService,
  resetWebSocketService,
} from '@/services/websocket'
import {
  getAudioPlaybackService,
  resetAudioPlaybackService,
} from '@/services/audioPlayback'
import { resetAudioCaptureService } from '@/services/audioCapture'
import { toast } from '@/components/ui/Toaster'
import { cn } from '@/lib/utils'
import { WSMessage, PipelineState } from '@/types'
import { generateId } from '@/lib/utils'

export default function InteractionPage() {
  const { sessionId } = useParams<{ sessionId: string }>()
  const navigate = useNavigate()
  
  const [isLoading, setIsLoading] = useState(true)
  const [isMuted, setIsMuted] = useState(false)
  const [showSettings, setShowSettings] = useState(false)
  
  const {
    session,
    setSession,
    setConnected,
    setPipelineState,
    setCurrentASRText,
    setCurrentLLMText,
    appendLLMText,
    addMessage,
    setCurrentLipSync,
    setError,
    audioState,
    setAudioState,
    reset,
  } = useSessionStore()

  // Initialize session and WebSocket
  useEffect(() => {
    if (!sessionId) {
      navigate('/')
      return
    }

    const initSession = async () => {
      setIsLoading(true)
      
      try {
        // Fetch session info
        const sessionData = await getSession(sessionId)
        setSession(sessionData)
        
        // Start session
        await startSession(sessionId)
        
        // Initialize WebSocket
        const ws = getWebSocketService({
          onMessage: handleWSMessage,
          onBinary: handleBinaryMessage,
          onConnect: () => {
            setConnected(true)
            toast({ type: 'success', title: '已连接' })
          },
          onDisconnect: () => {
            setConnected(false)
            toast({ type: 'warning', title: '连接断开' })
          },
          onError: () => {
            setError('WebSocket连接错误')
          },
        })
        
        await ws.connect(sessionId)
        
        // Initialize audio playback
        const audioPlayback = getAudioPlaybackService({
          onPlayStart: () => setAudioState({ isPlaying: true }),
          onPlayEnd: () => setAudioState({ isPlaying: false }),
        })
        await audioPlayback.initialize()
        
      } catch (error) {
        console.error('Failed to initialize session:', error)
        toast({
          type: 'error',
          title: '会话初始化失败',
          message: '请返回首页重新开始',
        })
        setError('会话初始化失败')
      } finally {
        setIsLoading(false)
      }
    }

    initSession()

    // Cleanup on unmount
    return () => {
      resetWebSocketService()
      resetAudioPlaybackService()
      resetAudioCaptureService()
    }
  }, [sessionId])

  // Handle WebSocket messages
  const handleWSMessage = useCallback((message: WSMessage) => {
    switch (message.type) {
      case 'connected':
        console.log('Session connected:', message.session_id)
        break

      case 'status':
        setPipelineState(message.state as PipelineState)
        break

      case 'asr_partial':
        setCurrentASRText(message.text)
        break

      case 'asr_final':
        setCurrentASRText('')
        addMessage({
          id: generateId(),
          role: 'user',
          content: message.text,
          timestamp: Date.now(),
          status: 'complete',
        })
        break

      case 'llm_token':
        appendLLMText(message.token)
        break

      case 'lipsync':
        setCurrentLipSync(message.frame)
        break

      case 'error':
        setError(message.error)
        toast({
          type: 'error',
          title: '发生错误',
          message: message.error,
        })
        break

      default:
        console.log('Unknown message type:', message.type)
    }
  }, [])

  // Handle binary audio data
  const handleBinaryMessage = useCallback((data: ArrayBuffer) => {
    if (!isMuted) {
      const audioPlayback = getAudioPlaybackService()
      audioPlayback.addAudioChunk(data)
    }
  }, [isMuted])

  // Handle back navigation
  const handleBack = () => {
    reset()
    navigate('/')
  }

  // Handle interrupt
  const handleInterrupt = () => {
    const audioPlayback = getAudioPlaybackService()
    audioPlayback.stop()
    setCurrentLipSync(null)
  }

  // Handle mute toggle
  const handleMuteToggle = () => {
    setIsMuted(!isMuted)
    if (!isMuted) {
      const audioPlayback = getAudioPlaybackService()
      audioPlayback.stop()
    }
  }

  // Handle refresh
  const handleRefresh = async () => {
    if (!sessionId) return
    
    setIsLoading(true)
    try {
      resetWebSocketService()
      const ws = getWebSocketService({
        onMessage: handleWSMessage,
        onBinary: handleBinaryMessage,
        onConnect: () => setConnected(true),
        onDisconnect: () => setConnected(false),
      })
      await ws.connect(sessionId)
      toast({ type: 'success', title: '重新连接成功' })
    } catch (error) {
      toast({ type: 'error', title: '重新连接失败' })
    } finally {
      setIsLoading(false)
    }
  }

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <div className="text-center">
          <Loader2 className="w-12 h-12 text-primary-500 animate-spin mx-auto mb-4" />
          <p className="text-gray-400">正在连接...</p>
        </div>
      </div>
    )
  }

  return (
    <div className="min-h-screen flex flex-col">
      {/* Header */}
      <header className="fixed top-0 left-0 right-0 z-50 glass">
        <div className="max-w-7xl mx-auto px-4 py-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-4">
              <Button
                variant="ghost"
                size="sm"
                onClick={handleBack}
                leftIcon={<ArrowLeft className="w-4 h-4" />}
              >
                返回
              </Button>
              <StatusIndicator />
            </div>
            
            <div className="flex items-center gap-2">
              <Button
                variant="ghost"
                size="sm"
                onClick={handleMuteToggle}
                className={cn(isMuted && 'text-red-400')}
              >
                {isMuted ? (
                  <VolumeX className="w-5 h-5" />
                ) : (
                  <Volume2 className="w-5 h-5" />
                )}
              </Button>
              <Button
                variant="ghost"
                size="sm"
                onClick={handleRefresh}
              >
                <RefreshCw className="w-5 h-5" />
              </Button>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setShowSettings(true)}
              >
                <Settings className="w-5 h-5" />
              </Button>
            </div>
          </div>
        </div>
      </header>

      {/* Main content */}
      <main className="flex-1 pt-16 pb-4">
        <div className="h-full max-w-7xl mx-auto px-4 flex gap-4">
          {/* Digital Human View */}
          <div className="flex-1 flex flex-col gap-4">
            <motion.div
              initial={{ opacity: 0, scale: 0.95 }}
              animate={{ opacity: 1, scale: 1 }}
              className="flex-1 min-h-[400px]"
            >
              <DigitalHuman />
            </motion.div>

            {/* Voice control */}
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.2 }}
              className="flex justify-center py-6"
            >
              <VoiceButton
                sessionId={sessionId!}
                onInterrupt={handleInterrupt}
              />
            </motion.div>
          </div>

          {/* Chat Panel */}
          <motion.div
            initial={{ opacity: 0, x: 20 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ delay: 0.3 }}
            className="w-[400px] h-[calc(100vh-5rem)]"
          >
            <ChatPanel sessionId={sessionId!} />
          </motion.div>
        </div>
      </main>

      {/* Settings Modal */}
      {showSettings && (
        <SettingsModal onClose={() => setShowSettings(false)} />
      )}
    </div>
  )
}

// Settings Modal Component
function SettingsModal({ onClose }: { onClose: () => void }) {
  const [volume, setVolume] = useState(100)
  const [selectedVoice, setSelectedVoice] = useState('zh-CN-XiaoxiaoNeural')

  const voices = [
    { value: 'zh-CN-XiaoxiaoNeural', label: '晓晓 (女声)' },
    { value: 'zh-CN-YunxiNeural', label: '云希 (男声)' },
    { value: 'zh-CN-YunjianNeural', label: '云健 (男声)' },
    { value: 'zh-CN-XiaoyiNeural', label: '晓伊 (女声)' },
  ]

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm">
      <motion.div
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        className="w-full max-w-md rounded-2xl glass p-6"
      >
        <div className="flex items-center justify-between mb-6">
          <h2 className="text-xl font-semibold text-white">设置</h2>
          <button
            onClick={onClose}
            className="text-gray-400 hover:text-white transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="space-y-6">
          {/* Volume */}
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-2">
              音量: {volume}%
            </label>
            <input
              type="range"
              min="0"
              max="100"
              value={volume}
              onChange={(e) => setVolume(Number(e.target.value))}
              className="w-full h-2 bg-secondary-700 rounded-lg appearance-none cursor-pointer"
            />
          </div>

          {/* Voice selection */}
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-2">
              AI语音
            </label>
            <select
              value={selectedVoice}
              onChange={(e) => setSelectedVoice(e.target.value)}
              className="w-full px-4 py-2 bg-secondary-800 border border-secondary-700 rounded-lg text-white focus:outline-none focus:border-primary-500"
            >
              {voices.map((voice) => (
                <option key={voice.value} value={voice.value}>
                  {voice.label}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="flex gap-3 mt-8">
          <Button variant="secondary" onClick={onClose} className="flex-1">
            取消
          </Button>
          <Button variant="primary" onClick={onClose} className="flex-1">
            保存
          </Button>
        </div>
      </motion.div>
    </div>
  )
}
