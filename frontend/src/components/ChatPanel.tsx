import { useState, useRef, useEffect } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Send, Loader2, Trash2, Volume2 } from 'lucide-react'
import { cn } from '@/lib/utils'
import { Button } from '@/components/ui/Button'
import { useSessionStore } from '@/store/sessionStore'
import { getWebSocketService } from '@/services/websocket'
import { Message } from '@/types'

interface ChatPanelProps {
  sessionId: string
  className?: string
}

export function ChatPanel({ sessionId, className }: ChatPanelProps) {
  const [inputText, setInputText] = useState('')
  const [isSending, setIsSending] = useState(false)
  
  const messagesEndRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLTextAreaElement>(null)
  
  const {
    messages,
    currentASRText,
    currentLLMText,
    pipelineState,
    clearMessages,
  } = useSessionStore()
  
  const wsRef = useRef(getWebSocketService())

  // Auto-scroll to bottom
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, currentASRText, currentLLMText])

  // Handle send message
  const handleSend = () => {
    if (!inputText.trim() || isSending) return
    
    setIsSending(true)
    wsRef.current.sendText(inputText.trim())
    setInputText('')
    setIsSending(false)
  }

  // Handle key press
  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  // Handle clear
  const handleClear = () => {
    clearMessages()
    wsRef.current.control('clear_context')
  }

  const isProcessing = ['processing_asr', 'processing_llm', 'generating_audio'].includes(
    pipelineState
  )

  return (
    <div
      className={cn(
        'flex flex-col h-full bg-secondary-900/50 rounded-2xl overflow-hidden',
        className
      )}
    >
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-secondary-800">
        <h3 className="font-semibold text-white">对话记录</h3>
        <Button
          variant="ghost"
          size="sm"
          onClick={handleClear}
          className="text-gray-400 hover:text-white"
        >
          <Trash2 className="w-4 h-4" />
        </Button>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        <AnimatePresence initial={false}>
          {messages.map((message) => (
            <MessageBubble key={message.id} message={message} />
          ))}
        </AnimatePresence>

        {/* Current ASR text (partial) */}
        {currentASRText && (
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            className="flex justify-end"
          >
            <div className="max-w-[80%] px-4 py-2 rounded-2xl bg-primary-500/30 text-gray-300">
              <span className="italic">{currentASRText}</span>
              <span className="ml-1 animate-pulse">▋</span>
            </div>
          </motion.div>
        )}

        {/* Current LLM text (streaming) */}
        {currentLLMText && pipelineState !== 'idle' && (
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            className="flex justify-start"
          >
            <div className="max-w-[80%] px-4 py-3 rounded-2xl bg-secondary-800 text-gray-200">
              {currentLLMText}
              {isProcessing && <span className="ml-1 animate-pulse">▋</span>}
            </div>
          </motion.div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Input area */}
      <div className="p-4 border-t border-secondary-800">
        <div className="flex items-end gap-2">
          <div className="flex-1 relative">
            <textarea
              ref={inputRef}
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="输入消息..."
              className={cn(
                'w-full px-4 py-3 pr-12 rounded-xl resize-none',
                'bg-secondary-800 border border-secondary-700',
                'text-white placeholder-gray-500',
                'focus:outline-none focus:border-primary-500',
                'max-h-32'
              )}
              rows={1}
              disabled={isProcessing}
            />
          </div>
          <Button
            variant="primary"
            size="lg"
            onClick={handleSend}
            disabled={!inputText.trim() || isProcessing}
            className="h-12 w-12 p-0"
          >
            {isSending ? (
              <Loader2 className="w-5 h-5 animate-spin" />
            ) : (
              <Send className="w-5 h-5" />
            )}
          </Button>
        </div>
      </div>
    </div>
  )
}

// Message bubble component
function MessageBubble({ message }: { message: Message }) {
  const isUser = message.role === 'user'

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -10 }}
      className={cn('flex', isUser ? 'justify-end' : 'justify-start')}
    >
      <div
        className={cn(
          'max-w-[80%] px-4 py-3 rounded-2xl',
          isUser
            ? 'bg-primary-500 text-white'
            : 'bg-secondary-800 text-gray-200'
        )}
      >
        <p className="whitespace-pre-wrap break-words">{message.content}</p>
        
        {/* Audio indicator */}
        {message.audio_url && (
          <div className="flex items-center gap-1 mt-2 text-xs opacity-70">
            <Volume2 className="w-3 h-3" />
            <span>语音消息</span>
          </div>
        )}
        
        {/* Timestamp */}
        <div
          className={cn(
            'text-xs mt-1',
            isUser ? 'text-primary-200' : 'text-gray-500'
          )}
        >
          {new Date(message.timestamp).toLocaleTimeString('zh-CN', {
            hour: '2-digit',
            minute: '2-digit',
          })}
        </div>
      </div>
    </motion.div>
  )
}
