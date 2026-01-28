import { useState, useCallback, useEffect, useRef } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Mic, MicOff, Square, Loader2 } from 'lucide-react'
import { cn } from '@/lib/utils'
import { useSessionStore } from '@/store/sessionStore'
import {
  AudioCaptureService,
  float32ToInt16,
} from '@/services/audioCapture'
import { getWebSocketService } from '@/services/websocket'

interface VoiceButtonProps {
  sessionId: string
  onInterrupt?: () => void
  className?: string
}

export function VoiceButton({
  sessionId,
  onInterrupt,
  className,
}: VoiceButtonProps) {
  const [isRecording, setIsRecording] = useState(false)
  const [volume, setVolume] = useState(0)
  const [isSpeaking, setIsSpeaking] = useState(false)
  
  const { pipelineState, audioState, setAudioState } = useSessionStore()
  
  const audioCaptureRef = useRef<AudioCaptureService | null>(null)
  const wsRef = useRef(getWebSocketService())

  // Initialize audio capture
  useEffect(() => {
    audioCaptureRef.current = new AudioCaptureService({
      sampleRate: 16000,
      echoCancellation: true,
      noiseSuppression: true,
      autoGainControl: true,
      onAudioData: (data) => {
        // Convert to Int16 and send
        const int16Data = float32ToInt16(data)
        wsRef.current.sendAudioChunk(int16Data.buffer)
      },
      onVADChange: (speaking) => {
        setIsSpeaking(speaking)
      },
      onVolumeChange: (vol) => {
        setVolume(vol)
      },
    })

    return () => {
      if (audioCaptureRef.current) {
        audioCaptureRef.current.stop()
      }
    }
  }, [])

  const startRecording = useCallback(async () => {
    try {
      if (audioCaptureRef.current) {
        await audioCaptureRef.current.start()
        wsRef.current.startAudio()
        setIsRecording(true)
        setAudioState({ isRecording: true })
      }
    } catch (error) {
      console.error('Failed to start recording:', error)
    }
  }, [setAudioState])

  const stopRecording = useCallback(() => {
    if (audioCaptureRef.current) {
      audioCaptureRef.current.stop()
      wsRef.current.endAudio()
      setIsRecording(false)
      setIsSpeaking(false)
      setVolume(0)
      setAudioState({ isRecording: false })
    }
  }, [setAudioState])

  const handleInterrupt = useCallback(() => {
    stopRecording()
    wsRef.current.interrupt()
    onInterrupt?.()
  }, [stopRecording, onInterrupt])

  const handleClick = useCallback(() => {
    if (pipelineState === 'playing' || pipelineState === 'generating_audio') {
      handleInterrupt()
    } else if (isRecording) {
      stopRecording()
    } else {
      startRecording()
    }
  }, [pipelineState, isRecording, startRecording, stopRecording, handleInterrupt])

  // Determine button state
  const isProcessing = ['processing_asr', 'processing_llm', 'generating_audio'].includes(
    pipelineState
  )
  const isAIPlaying = pipelineState === 'playing'
  const canInterrupt = isAIPlaying || pipelineState === 'generating_audio'

  // Visual states
  const getButtonColor = () => {
    if (canInterrupt) return 'bg-red-500 hover:bg-red-600'
    if (isRecording) return 'bg-primary-500 hover:bg-primary-600'
    if (isProcessing) return 'bg-yellow-500'
    return 'bg-secondary-700 hover:bg-secondary-600'
  }

  const getIcon = () => {
    if (canInterrupt) return <Square className="w-6 h-6" />
    if (isProcessing) return <Loader2 className="w-6 h-6 animate-spin" />
    if (isRecording) return <Mic className="w-6 h-6" />
    return <MicOff className="w-6 h-6" />
  }

  const getLabel = () => {
    if (canInterrupt) return '点击打断'
    if (isProcessing) return '处理中...'
    if (isRecording) return '正在录音'
    return '点击说话'
  }

  return (
    <div className={cn('flex flex-col items-center gap-4', className)}>
      {/* Main button */}
      <motion.button
        onClick={handleClick}
        className={cn(
          'relative w-20 h-20 rounded-full flex items-center justify-center',
          'transition-colors duration-200 text-white',
          'focus:outline-none focus:ring-4 focus:ring-primary-500/30',
          getButtonColor(),
          canInterrupt && 'animate-pulse'
        )}
        whileTap={{ scale: 0.95 }}
        disabled={isProcessing && !canInterrupt}
      >
        {/* Volume indicator rings */}
        <AnimatePresence>
          {isRecording && isSpeaking && (
            <>
              <motion.div
                initial={{ scale: 1, opacity: 0.5 }}
                animate={{ scale: 1.5, opacity: 0 }}
                exit={{ opacity: 0 }}
                transition={{ duration: 1, repeat: Infinity }}
                className="absolute inset-0 rounded-full bg-primary-500"
              />
              <motion.div
                initial={{ scale: 1, opacity: 0.3 }}
                animate={{ scale: 1.8, opacity: 0 }}
                exit={{ opacity: 0 }}
                transition={{ duration: 1, repeat: Infinity, delay: 0.3 }}
                className="absolute inset-0 rounded-full bg-primary-500"
              />
            </>
          )}
        </AnimatePresence>

        {/* Icon */}
        {getIcon()}
      </motion.button>

      {/* Status label */}
      <motion.span
        className="text-sm text-gray-400"
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
      >
        {getLabel()}
      </motion.span>

      {/* Volume meter */}
      {isRecording && (
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: 10 }}
          className="flex items-center gap-1 h-8"
        >
          {Array.from({ length: 5 }).map((_, i) => (
            <motion.div
              key={i}
              className="w-1 bg-primary-500 rounded-full"
              animate={{
                height: volume > i * 0.2 ? `${20 + volume * 40}px` : '8px',
              }}
              transition={{ duration: 0.1 }}
            />
          ))}
        </motion.div>
      )}
    </div>
  )
}
