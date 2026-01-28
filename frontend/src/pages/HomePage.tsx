import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import {
  Mic,
  MessageSquare,
  Zap,
  Shield,
  ArrowRight,
  Loader2,
  Github,
  Volume2,
  Brain,
  User,
} from 'lucide-react'
import { Button } from '@/components/ui/Button'
import { createSession } from '@/services/api'
import { useSessionStore } from '@/store/sessionStore'
import { toast } from '@/components/ui/Toaster'

export default function HomePage() {
  const [isLoading, setIsLoading] = useState(false)
  const navigate = useNavigate()
  const { setSession } = useSessionStore()

  const handleStartSession = async () => {
    setIsLoading(true)
    try {
      const session = await createSession({
        device_info: {
          userAgent: navigator.userAgent,
          platform: navigator.platform,
          language: navigator.language,
        },
      })
      
      setSession(session)
      toast({
        type: 'success',
        title: '会话已创建',
        message: '正在连接到AI数字人...',
      })
      
      navigate(`/interaction/${session.id}`)
    } catch (error) {
      console.error('Failed to create session:', error)
      toast({
        type: 'error',
        title: '创建会话失败',
        message: '请检查网络连接后重试',
      })
    } finally {
      setIsLoading(false)
    }
  }

  const features = [
    {
      icon: <Mic className="w-6 h-6" />,
      title: '实时语音交互',
      description: '支持WebRTC低延迟语音传输，智能VAD检测，回声消除与降噪',
    },
    {
      icon: <Brain className="w-6 h-6" />,
      title: 'AI智能对话',
      description: '接入先进大语言模型，支持上下文理解，流式响应生成',
    },
    {
      icon: <Volume2 className="w-6 h-6" />,
      title: '自然语音合成',
      description: '高质量TTS语音合成，支持多种音色，情感丰富自然',
    },
    {
      icon: <User className="w-6 h-6" />,
      title: '数字人唇形同步',
      description: '实时唇形驱动，音频与数字人口型精准同步',
    },
    {
      icon: <Zap className="w-6 h-6" />,
      title: '即时打断响应',
      description: '支持用户随时语音打断，快速响应交互需求',
    },
    {
      icon: <Shield className="w-6 h-6" />,
      title: '安全可靠',
      description: '企业级安全防护，会话加密传输，数据隐私保护',
    },
  ]

  return (
    <div className="min-h-screen flex flex-col">
      {/* Header */}
      <header className="fixed top-0 left-0 right-0 z-50 glass">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-primary-500 flex items-center justify-center">
                <MessageSquare className="w-6 h-6 text-white" />
              </div>
              <span className="text-xl font-bold text-white">AI数字人</span>
            </div>
            <div className="flex items-center gap-4">
              <a
                href="https://github.com"
                target="_blank"
                rel="noopener noreferrer"
                className="text-gray-400 hover:text-white transition-colors"
              >
                <Github className="w-6 h-6" />
              </a>
            </div>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <main className="flex-1 pt-24">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-20">
          <div className="text-center">
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.5 }}
            >
              <h1 className="text-5xl md:text-6xl font-bold mb-6">
                <span className="gradient-text">AI数字人</span>
                <br />
                <span className="text-white">实时交互系统</span>
              </h1>
              <p className="text-xl text-gray-400 max-w-2xl mx-auto mb-10">
                商用级别的AI数字人实时语音交互平台，支持低延迟语音对话、
                智能响应生成、自然语音合成与数字人唇形同步
              </p>
            </motion.div>

            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.5, delay: 0.2 }}
              className="flex flex-col sm:flex-row items-center justify-center gap-4"
            >
              <Button
                size="xl"
                onClick={handleStartSession}
                isLoading={isLoading}
                rightIcon={!isLoading && <ArrowRight className="w-5 h-5" />}
                className="min-w-[200px]"
              >
                {isLoading ? '正在创建...' : '开始对话'}
              </Button>
              <Button
                variant="outline"
                size="xl"
                onClick={() => window.open('/docs', '_blank')}
                className="min-w-[200px]"
              >
                查看文档
              </Button>
            </motion.div>
          </div>

          {/* Demo Preview */}
          <motion.div
            initial={{ opacity: 0, y: 40 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.4 }}
            className="mt-20 relative"
          >
            <div className="relative rounded-2xl overflow-hidden glass p-2">
              <div className="rounded-xl bg-secondary-900 aspect-video flex items-center justify-center">
                <div className="text-center p-8">
                  <div className="w-32 h-32 mx-auto rounded-full bg-gradient-to-br from-primary-500/30 to-purple-500/30 flex items-center justify-center mb-6">
                    <div className="w-28 h-28 rounded-full bg-secondary-800 flex items-center justify-center">
                      <User className="w-16 h-16 text-primary-400" />
                    </div>
                  </div>
                  <p className="text-gray-400">点击上方按钮开始与AI数字人对话</p>
                </div>
              </div>
            </div>
            
            {/* Decorative elements */}
            <div className="absolute -top-4 -right-4 w-24 h-24 bg-primary-500/20 rounded-full blur-2xl" />
            <div className="absolute -bottom-4 -left-4 w-32 h-32 bg-purple-500/20 rounded-full blur-2xl" />
          </motion.div>
        </div>

        {/* Features Section */}
        <div className="py-20 bg-secondary-900/50">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="text-center mb-16">
              <h2 className="text-3xl font-bold text-white mb-4">核心功能</h2>
              <p className="text-gray-400 max-w-2xl mx-auto">
                全链路端到端解决方案，涵盖语音采集、识别、对话生成、语音合成与数字人驱动
              </p>
            </div>

            <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
              {features.map((feature, index) => (
                <motion.div
                  key={feature.title}
                  initial={{ opacity: 0, y: 20 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ duration: 0.5, delay: index * 0.1 }}
                  className="p-6 rounded-xl glass hover:border-primary-500/30 transition-colors"
                >
                  <div className="w-12 h-12 rounded-lg bg-primary-500/20 flex items-center justify-center text-primary-400 mb-4">
                    {feature.icon}
                  </div>
                  <h3 className="text-lg font-semibold text-white mb-2">
                    {feature.title}
                  </h3>
                  <p className="text-gray-400 text-sm">{feature.description}</p>
                </motion.div>
              ))}
            </div>
          </div>
        </div>

        {/* Architecture Section */}
        <div className="py-20">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="text-center mb-16">
              <h2 className="text-3xl font-bold text-white mb-4">系统架构</h2>
              <p className="text-gray-400 max-w-2xl mx-auto">
                采用微服务架构设计，各组件独立部署、弹性伸缩，支持高并发场景
              </p>
            </div>

            <div className="flex flex-wrap justify-center gap-4">
              {[
                'WebRTC音视频',
                'SRS流媒体',
                'Whisper ASR',
                'GPT-4 LLM',
                'Edge TTS',
                '唇形驱动',
                'Redis缓存',
                'MongoDB存储',
              ].map((tech, index) => (
                <motion.div
                  key={tech}
                  initial={{ opacity: 0, scale: 0.9 }}
                  animate={{ opacity: 1, scale: 1 }}
                  transition={{ duration: 0.3, delay: index * 0.05 }}
                  className="px-4 py-2 rounded-full glass text-sm text-gray-300"
                >
                  {tech}
                </motion.div>
              ))}
            </div>
          </div>
        </div>
      </main>

      {/* Footer */}
      <footer className="py-8 border-t border-secondary-800">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col md:flex-row items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <div className="w-8 h-8 rounded-lg bg-primary-500 flex items-center justify-center">
                <MessageSquare className="w-4 h-4 text-white" />
              </div>
              <span className="text-sm text-gray-400">
                AI数字人实时交互系统 v1.0.0
              </span>
            </div>
            <p className="text-sm text-gray-500">
              © 2024 All rights reserved.
            </p>
          </div>
        </div>
      </footer>
    </div>
  )
}
