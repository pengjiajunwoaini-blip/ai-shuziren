import { useRef, useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import { User, Volume2 } from 'lucide-react'
import { cn } from '@/lib/utils'
import { useSessionStore } from '@/store/sessionStore'

interface DigitalHumanProps {
  className?: string
}

export function DigitalHuman({ className }: DigitalHumanProps) {
  const { currentLipSync, pipelineState } = useSessionStore()
  const [mouthOpen, setMouthOpen] = useState(0)
  
  // Update mouth animation based on lip sync data
  useEffect(() => {
    if (currentLipSync) {
      setMouthOpen(currentLipSync.mouth_open)
    } else if (pipelineState !== 'playing') {
      setMouthOpen(0)
    }
  }, [currentLipSync, pipelineState])

  const isSpeaking = pipelineState === 'playing' || pipelineState === 'generating_audio'

  return (
    <div
      className={cn(
        'relative w-full h-full digital-human-container rounded-2xl overflow-hidden',
        className
      )}
    >
      {/* Background gradient */}
      <div className="absolute inset-0 bg-gradient-radial from-primary-900/30 via-secondary-900 to-secondary-950" />

      {/* Grid pattern overlay */}
      <div
        className="absolute inset-0 opacity-10"
        style={{
          backgroundImage: `
            linear-gradient(rgba(14, 165, 233, 0.1) 1px, transparent 1px),
            linear-gradient(90deg, rgba(14, 165, 233, 0.1) 1px, transparent 1px)
          `,
          backgroundSize: '50px 50px',
        }}
      />

      {/* Digital Human Avatar */}
      <div className="absolute inset-0 flex items-center justify-center">
        <motion.div
          className="relative"
          animate={{
            scale: isSpeaking ? [1, 1.02, 1] : 1,
          }}
          transition={{
            duration: 2,
            repeat: isSpeaking ? Infinity : 0,
          }}
        >
          {/* Avatar circle */}
          <div className="relative w-64 h-64 rounded-full bg-gradient-to-br from-primary-500/30 to-purple-500/30 flex items-center justify-center">
            {/* Glow effect when speaking */}
            {isSpeaking && (
              <motion.div
                className="absolute inset-0 rounded-full"
                animate={{
                  boxShadow: [
                    '0 0 20px rgba(14, 165, 233, 0.3)',
                    '0 0 40px rgba(14, 165, 233, 0.5)',
                    '0 0 20px rgba(14, 165, 233, 0.3)',
                  ],
                }}
                transition={{ duration: 1.5, repeat: Infinity }}
              />
            )}

            {/* Inner circle */}
            <div className="w-56 h-56 rounded-full bg-secondary-800/80 flex items-center justify-center overflow-hidden">
              {/* Placeholder avatar - replace with actual 3D model */}
              <div className="relative">
                {/* Face */}
                <div className="w-40 h-48 rounded-full bg-gradient-to-b from-secondary-600 to-secondary-700 flex flex-col items-center justify-center">
                  {/* Eyes */}
                  <div className="flex gap-8 mb-4">
                    <motion.div
                      className="w-4 h-4 rounded-full bg-white"
                      animate={{
                        scaleY: isSpeaking ? [1, 0.8, 1] : 1,
                      }}
                      transition={{ duration: 3, repeat: Infinity }}
                    >
                      <div className="w-2 h-2 rounded-full bg-secondary-900 mt-1 ml-1" />
                    </motion.div>
                    <motion.div
                      className="w-4 h-4 rounded-full bg-white"
                      animate={{
                        scaleY: isSpeaking ? [1, 0.8, 1] : 1,
                      }}
                      transition={{ duration: 3, repeat: Infinity, delay: 0.1 }}
                    >
                      <div className="w-2 h-2 rounded-full bg-secondary-900 mt-1 ml-1" />
                    </motion.div>
                  </div>

                  {/* Mouth */}
                  <motion.div
                    className="w-8 bg-secondary-900 rounded-full overflow-hidden"
                    animate={{
                      height: `${8 + mouthOpen * 16}px`,
                    }}
                    transition={{ duration: 0.05 }}
                  >
                    {mouthOpen > 0.3 && (
                      <div className="w-full h-1 bg-pink-400 mt-1" />
                    )}
                  </motion.div>
                </div>
              </div>
            </div>
          </div>

          {/* Speaking indicator */}
          {isSpeaking && (
            <motion.div
              className="absolute -bottom-2 left-1/2 transform -translate-x-1/2"
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
            >
              <div className="flex items-center gap-2 px-4 py-2 rounded-full bg-primary-500/20 backdrop-blur-sm">
                <Volume2 className="w-4 h-4 text-primary-400" />
                <span className="text-sm text-primary-300">正在说话</span>
              </div>
            </motion.div>
          )}
        </motion.div>
      </div>

      {/* Audio visualization rings */}
      {isSpeaking && (
        <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
          {[1, 2, 3].map((i) => (
            <motion.div
              key={i}
              className="absolute w-64 h-64 rounded-full border border-primary-500/20"
              animate={{
                scale: [1, 1.5 + i * 0.2],
                opacity: [0.5, 0],
              }}
              transition={{
                duration: 2,
                repeat: Infinity,
                delay: i * 0.4,
              }}
            />
          ))}
        </div>
      )}

      {/* Status overlay */}
      <div className="absolute bottom-4 left-4 right-4 flex justify-center">
        <div className="px-4 py-2 rounded-lg glass">
          <div className="flex items-center gap-2 text-sm text-gray-300">
            <User className="w-4 h-4" />
            <span>AI 数字人助手</span>
          </div>
        </div>
      </div>
    </div>
  )
}

// Simple 2D avatar component (placeholder for 3D)
export function Avatar2D({
  isSpeaking,
  mouthOpen,
  className,
}: {
  isSpeaking: boolean
  mouthOpen: number
  className?: string
}) {
  return (
    <svg
      viewBox="0 0 200 200"
      className={cn('w-full h-full', className)}
    >
      {/* Head */}
      <ellipse
        cx="100"
        cy="100"
        rx="70"
        ry="80"
        fill="url(#skinGradient)"
      />

      {/* Eyes */}
      <g>
        <ellipse cx="70" cy="85" rx="12" ry="14" fill="white" />
        <ellipse cx="130" cy="85" rx="12" ry="14" fill="white" />
        <motion.ellipse
          cx="70"
          cy="87"
          rx="6"
          ry="7"
          fill="#1e293b"
          animate={{
            cy: isSpeaking ? [87, 85, 87] : 87,
          }}
          transition={{ duration: 2, repeat: Infinity }}
        />
        <motion.ellipse
          cx="130"
          cy="87"
          rx="6"
          ry="7"
          fill="#1e293b"
          animate={{
            cy: isSpeaking ? [87, 85, 87] : 87,
          }}
          transition={{ duration: 2, repeat: Infinity, delay: 0.1 }}
        />
      </g>

      {/* Nose */}
      <path
        d="M 100 95 Q 95 110 100 115 Q 105 110 100 95"
        fill="#d4a574"
        opacity="0.5"
      />

      {/* Mouth */}
      <motion.ellipse
        cx="100"
        cy="140"
        rx="20"
        fill="#8b4513"
        animate={{
          ry: 5 + mouthOpen * 10,
        }}
        transition={{ duration: 0.05 }}
      />

      {/* Gradients */}
      <defs>
        <linearGradient id="skinGradient" x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stopColor="#f0d0b0" />
          <stop offset="100%" stopColor="#d4a574" />
        </linearGradient>
      </defs>
    </svg>
  )
}
