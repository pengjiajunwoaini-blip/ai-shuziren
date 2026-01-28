import { motion } from 'framer-motion'
import {
  Wifi,
  WifiOff,
  Mic,
  Brain,
  Volume2,
  CheckCircle,
  AlertCircle,
  Loader2,
} from 'lucide-react'
import { cn } from '@/lib/utils'
import { useSessionStore } from '@/store/sessionStore'
import { PipelineState } from '@/types'

interface StatusIndicatorProps {
  className?: string
}

export function StatusIndicator({ className }: StatusIndicatorProps) {
  const { isConnected, pipelineState, error } = useSessionStore()

  const getStatusConfig = (
    state: PipelineState
  ): {
    icon: React.ReactNode
    label: string
    color: string
    animate: boolean
  } => {
    switch (state) {
      case 'listening':
        return {
          icon: <Mic className="w-4 h-4" />,
          label: '正在聆听',
          color: 'text-green-400',
          animate: true,
        }
      case 'processing_asr':
        return {
          icon: <Loader2 className="w-4 h-4 animate-spin" />,
          label: '语音识别中',
          color: 'text-yellow-400',
          animate: true,
        }
      case 'processing_llm':
        return {
          icon: <Brain className="w-4 h-4" />,
          label: 'AI思考中',
          color: 'text-purple-400',
          animate: true,
        }
      case 'generating_audio':
        return {
          icon: <Loader2 className="w-4 h-4 animate-spin" />,
          label: '生成语音中',
          color: 'text-blue-400',
          animate: true,
        }
      case 'playing':
        return {
          icon: <Volume2 className="w-4 h-4" />,
          label: '正在播放',
          color: 'text-primary-400',
          animate: true,
        }
      case 'interrupted':
        return {
          icon: <AlertCircle className="w-4 h-4" />,
          label: '已打断',
          color: 'text-orange-400',
          animate: false,
        }
      case 'error':
        return {
          icon: <AlertCircle className="w-4 h-4" />,
          label: '发生错误',
          color: 'text-red-400',
          animate: false,
        }
      default:
        return {
          icon: <CheckCircle className="w-4 h-4" />,
          label: '就绪',
          color: 'text-gray-400',
          animate: false,
        }
    }
  }

  const statusConfig = getStatusConfig(pipelineState)

  return (
    <div
      className={cn(
        'flex items-center gap-4 px-4 py-2 rounded-full glass',
        className
      )}
    >
      {/* Connection status */}
      <div className="flex items-center gap-2">
        {isConnected ? (
          <motion.div
            animate={{ scale: [1, 1.2, 1] }}
            transition={{ duration: 2, repeat: Infinity }}
          >
            <Wifi className="w-4 h-4 text-green-400" />
          </motion.div>
        ) : (
          <WifiOff className="w-4 h-4 text-red-400" />
        )}
        <span className="text-xs text-gray-400">
          {isConnected ? '已连接' : '未连接'}
        </span>
      </div>

      {/* Divider */}
      <div className="w-px h-4 bg-secondary-700" />

      {/* Pipeline status */}
      <div className="flex items-center gap-2">
        <motion.div
          className={statusConfig.color}
          animate={
            statusConfig.animate
              ? { opacity: [1, 0.5, 1] }
              : { opacity: 1 }
          }
          transition={{ duration: 1.5, repeat: Infinity }}
        >
          {statusConfig.icon}
        </motion.div>
        <span className={cn('text-xs', statusConfig.color)}>
          {statusConfig.label}
        </span>
      </div>

      {/* Error indicator */}
      {error && (
        <>
          <div className="w-px h-4 bg-secondary-700" />
          <div className="flex items-center gap-2 text-red-400">
            <AlertCircle className="w-4 h-4" />
            <span className="text-xs truncate max-w-[150px]">{error}</span>
          </div>
        </>
      )}
    </div>
  )
}

// Audio visualizer component
export function AudioVisualizer({
  isActive,
  className,
}: {
  isActive: boolean
  className?: string
}) {
  return (
    <div className={cn('flex items-center justify-center gap-1 h-8', className)}>
      {Array.from({ length: 5 }).map((_, i) => (
        <motion.div
          key={i}
          className={cn(
            'w-1 rounded-full',
            isActive ? 'bg-primary-500' : 'bg-secondary-600'
          )}
          animate={
            isActive
              ? {
                  height: ['8px', `${16 + Math.random() * 16}px`, '8px'],
                }
              : { height: '8px' }
          }
          transition={{
            duration: 0.5,
            repeat: isActive ? Infinity : 0,
            delay: i * 0.1,
          }}
        />
      ))}
    </div>
  )
}

// Processing indicator
export function ProcessingIndicator({
  stage,
  className,
}: {
  stage: 'asr' | 'llm' | 'tts' | 'lipsync'
  className?: string
}) {
  const stages = [
    { key: 'asr', label: '语音识别' },
    { key: 'llm', label: 'AI生成' },
    { key: 'tts', label: '语音合成' },
    { key: 'lipsync', label: '唇形同步' },
  ]

  const currentIndex = stages.findIndex((s) => s.key === stage)

  return (
    <div className={cn('flex items-center gap-2', className)}>
      {stages.map((s, i) => (
        <div key={s.key} className="flex items-center gap-2">
          <motion.div
            className={cn(
              'w-2 h-2 rounded-full',
              i < currentIndex
                ? 'bg-green-400'
                : i === currentIndex
                ? 'bg-primary-400'
                : 'bg-secondary-600'
            )}
            animate={
              i === currentIndex
                ? { scale: [1, 1.5, 1] }
                : { scale: 1 }
            }
            transition={{ duration: 0.5, repeat: Infinity }}
          />
          <span
            className={cn(
              'text-xs',
              i <= currentIndex ? 'text-white' : 'text-gray-500'
            )}
          >
            {s.label}
          </span>
          {i < stages.length - 1 && (
            <div
              className={cn(
                'w-8 h-0.5',
                i < currentIndex ? 'bg-green-400' : 'bg-secondary-600'
              )}
            />
          )}
        </div>
      ))}
    </div>
  )
}
