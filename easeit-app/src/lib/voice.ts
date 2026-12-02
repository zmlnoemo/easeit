/**
 * 语音能力封装。
 *
 * 四块能力：
 *   1. speak()      —— Web Speech Synthesis 朗读对方的话
 *   2. useSpeechRecognition() —— 语音转文字（填入输入框）
 *   3. useRecorder() —— MediaRecorder 录音，供复盘页回放
 *   4. useMicLevel() —— getUserMedia + AnalyserNode 实时音量
 *
 * 兼容性说明：
 *   - SpeechRecognition 仅 Chromium/Safari 支持，Firefox 需开关；
 *     不支持时前端据此降级为文字提示。
 *   - 所有 API 都要用户手势/权限触发，无权限环境下一律安全降级。
 */
import { useCallback, useEffect, useRef, useState } from 'react'

/* ================================================================ TTS 朗读 */

type SpeakOptions = {
  /** 语速，0.5–2，默认 1 */
  rate?: number
  /** 音调 0–2，默认 1 */
  pitch?: number
  /** 语言，默认 zh-CN */
  lang?: string
  onEnd?: () => void
  onStart?: () => void
  onError?: (e: unknown) => void
}

export function isSpeechSynthesisSupported(): boolean {
  return typeof window !== 'undefined' && 'speechSynthesis' in window
}

/** 找一个中文语音；没有就退回默认 */
function pickChineseVoice(): SpeechSynthesisVoice | null {
  if (!isSpeechSynthesisSupported()) return null
  const voices = window.speechSynthesis.getVoices()
  if (!voices.length) return null
  return (
    voices.find((v) => /^zh[-_]CN/i.test(v.lang)) ??
    voices.find((v) => /^zh/i.test(v.lang)) ??
    null
  )
}

/**
 * 朗读一段文本。返回 stop() 用于打断。
 * 组件卸载时务必调用 stop()，否则 Chrome 会挂住页面。
 */
export function speak(text: string, opts: SpeakOptions = {}): () => void {
  if (!isSpeechSynthesisSupported() || !text.trim()) {
    opts.onError?.(new Error('speech synthesis unsupported'))
    return () => {}
  }
  const synth = window.speechSynthesis
  synth.cancel()

  const u = new SpeechSynthesisUtterance(text)
  u.lang = opts.lang ?? 'zh-CN'
  u.rate = opts.rate ?? 1
  u.pitch = opts.pitch ?? 1
  const v = pickChineseVoice()
  if (v) u.voice = v

  u.onstart = () => opts.onStart?.()
  u.onend = () => opts.onEnd?.()
  u.onerror = (e) => opts.onError?.(e)

  synth.speak(u)
  return () => synth.cancel()
}

/** 朗读管理器：自动打断上一句，卸载时清理 */
export function useSpeaker() {
  const [speaking, setSpeaking] = useState(false)
  const stopRef = useRef<(() => void) | null>(null)

  const stop = useCallback(() => {
    stopRef.current?.()
    stopRef.current = null
    setSpeaking(false)
  }, [])

  const say = useCallback(
    (text: string, opts: SpeakOptions = {}) => {
      stop()
      stopRef.current = speak(text, {
        ...opts,
        onStart: () => {
          setSpeaking(true)
          opts.onStart?.()
        },
        onEnd: () => {
          setSpeaking(false)
          stopRef.current = null
          opts.onEnd?.()
        },
        onError: (e) => {
          setSpeaking(false)
          stopRef.current = null
          opts.onError?.(e)
        },
      })
    },
    [stop],
  )

  useEffect(() => () => stopRef.current?.(), [])

  return { say, stop, speaking, supported: isSpeechSynthesisSupported() }
}

/* ================================================================ 语音识别 */

type SpeechRecognitionLike = {
  lang: string
  continuous: boolean
  interimResults: boolean
  start: () => void
  stop: () => void
  abort: () => void
  onresult: ((e: any) => void) | null
  onerror: ((e: any) => void) | null
  onend: (() => void) | null
  onstart: (() => void) | null
}

function getRecognitionCtor(): (new () => SpeechRecognitionLike) | null {
  if (typeof window === 'undefined') return null
  const w = window as any
  return w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null
}

export function isSpeechRecognitionSupported(): boolean {
  return getRecognitionCtor() !== null
}

/**
 * 语音输入：把说的话转成文字。
 * interim 为 true 时会持续回调（用于实时展示识别中的文字）。
 */
export function useSpeechRecognition(onFinal?: (text: string) => void) {
  const [listening, setListening] = useState(false)
  const [interim, setInterim] = useState('')
  const [error, setError] = useState<string | null>(null)
  const recRef = useRef<SpeechRecognitionLike | null>(null)
  const finalRef = useRef(onFinal)
  finalRef.current = onFinal

  const stop = useCallback(() => {
    recRef.current?.stop()
    recRef.current = null
    setListening(false)
    setInterim('')
  }, [])

  const start = useCallback(() => {
    const Ctor = getRecognitionCtor()
    if (!Ctor) {
      setError('当前浏览器不支持语音输入')
      return
    }
    setError(null)
    const rec = new Ctor()
    rec.lang = 'zh-CN'
    rec.continuous = false
    rec.interimResults = true

    rec.onstart = () => setListening(true)
    rec.onresult = (e: any) => {
      let text = ''
      let isFinal = false
      for (let i = e.resultIndex; i < e.results.length; i++) {
        text += e.results[i][0].transcript
        if (e.results[i].isFinal) isFinal = true
      }
      if (isFinal) {
        const t = text.trim()
        setInterim('')
        if (t) finalRef.current?.(t)
        stop()
      } else {
        setInterim(text)
      }
    }
    rec.onerror = (e: any) => {
      const code = e?.error
      setError(
        code === 'not-allowed'
          ? '麦克风权限被拒绝'
          : code === 'no-speech'
            ? '没有听到声音'
            : `语音识别出错：${code ?? 'unknown'}`,
      )
      setListening(false)
    }
    rec.onend = () => {
      setListening(false)
      setInterim('')
    }

    recRef.current = rec
    try {
      rec.start()
    } catch {
      // 已在运行
    }
  }, [stop])

  useEffect(() => () => recRef.current?.abort(), [])

  return { listening, interim, error, start, stop, supported: isSpeechRecognitionSupported() }
}

/* ================================================================ 录音 / 回放 */

export type Clip = {
  id: string
  url: string
  /** 起始时间（秒），用于在时间轴上定位 */
  t: number
  speaker: 'me' | 'peer'
}

function pickMime(): string {
  if (typeof MediaRecorder === 'undefined') return ''
  const candidates = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/ogg']
  return candidates.find((m) => MediaRecorder.isTypeSupported?.(m)) ?? ''
}

/**
 * 录音器：录下每一条用户发言并存成 Blob URL，复盘页可回放。
 * 不上传服务器（PRD §10 本地优先）。
 *
 * @param onClip 每次录音结束时回调新片段（此时 Blob 已就绪）
 */
export function useRecorder(onClip?: (clip: Clip) => void) {
  const [recording, setRecording] = useState(false)
  const [clips, setClips] = useState<Clip[]>([])
  const [error, setError] = useState<string | null>(null)
  const mrRef = useRef<MediaRecorder | null>(null)
  const chunksRef = useRef<BlobPart[]>([])
  const streamRef = useRef<MediaStream | null>(null)
  const startAtRef = useRef(0)
  const onClipRef = useRef(onClip)
  onClipRef.current = onClip

  const cleanupStream = useCallback(() => {
    streamRef.current?.getTracks().forEach((t) => t.stop())
    streamRef.current = null
  }, [])

  const start = useCallback(async () => {
    if (typeof MediaRecorder === 'undefined') {
      setError('当前浏览器不支持录音')
      return false
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      streamRef.current = stream
      const mime = pickMime()
      const mr = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined)
      chunksRef.current = []
      mr.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data)
      }
      mr.onstop = () => {
        const blob = new Blob(chunksRef.current, { type: mr.mimeType || 'audio/webm' })
        if (blob.size > 0) {
          const url = URL.createObjectURL(blob)
          const clip: Clip = {
            id: `clip-${Date.now()}`,
            url,
            t: startAtRef.current,
            speaker: 'me',
          }
          setClips((prev) => [...prev, clip])
          onClipRef.current?.(clip)
        }
        cleanupStream()
      }
      mr.start()
      mrRef.current = mr
      startAtRef.current = Date.now() / 1000
      setRecording(true)
      setError(null)
      return true
    } catch (e: any) {
      setError(
        e?.name === 'NotAllowedError'
          ? '麦克风权限被拒绝'
          : `无法开始录音：${e?.message ?? e}`,
      )
      return false
    }
  }, [cleanupStream])

  const stop = useCallback(() => {
    mrRef.current?.stop()
    mrRef.current = null
    setRecording(false)
  }, [])

  /** 播放某个片段；返回结束回调以便同步 UI */
  const play = useCallback((clip: Clip, onEnded?: () => void) => {
    const audio = new Audio(clip.url)
    audio.onended = () => onEnded?.()
    audio.onerror = () => onEnded?.()
    audio.play().catch(() => onEnded?.())
    return () => {
      audio.pause()
      audio.currentTime = 0
    }
  }, [])

  useEffect(
    () => () => {
      mrRef.current?.stop()
      cleanupStream()
      setClips((prev) => {
        prev.forEach((c) => URL.revokeObjectURL(c.url))
        return []
      })
    },
    [cleanupStream],
  )

  return { recording, clips, error, start, stop, play }
}

/* ================================================================ 实时音量 */

/**
 * 麦克风实时音量（0–1），用于辅助页的音量条。
 * 未授权时 level 恒为 0，页面照常可用。
 */
export function useMicLevel(active = true) {
  const [level, setLevel] = useState(0)
  const [error, setError] = useState<string | null>(null)
  const [ready, setReady] = useState(false)
  const rafRef = useRef<number | null>(null)
  const ctxRef = useRef<AudioContext | null>(null)
  const streamRef = useRef<MediaStream | null>(null)

  useEffect(() => {
    if (!active) {
      setLevel(0)
      return
    }
    let cancelled = false

    const run = async () => {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
        if (cancelled) {
          stream.getTracks().forEach((t) => t.stop())
          return
        }
        streamRef.current = stream
        const Ctx: typeof AudioContext =
          window.AudioContext ?? (window as any).webkitAudioContext
        const ctx = new Ctx()
        ctxRef.current = ctx
        const src = ctx.createMediaStreamSource(stream)
        const analyser = ctx.createAnalyser()
        analyser.fftSize = 1024
        // 某些浏览器里 AudioContext 会以 suspended 状态创建（没有用户手势上下文），
        // 此时 analyser 拿不到数据，音量条会一直是死的。必须显式 resume。
        if (ctx.state === 'suspended') {
          await ctx.resume().catch(() => {})
        }
        src.connect(analyser)
        // 时域数据：0..255，中心值 128，取峰值幅度
        const buf = new Uint8Array(analyser.fftSize)
        setReady(true)

        let smoothed = 0
        const tick = () => {
          analyser.getByteTimeDomainData(buf)
          let peak = 0
          for (let i = 0; i < buf.length; i++) {
            const v = Math.abs(buf[i] - 128) / 128
            if (v > peak) peak = v
          }
          // 语音的峰值幅度通常在 0.02–0.6 之间（很轻），做一次增益 + 幂次压缩，
          // 让「有人在说话」和「完全静音」在视觉上拉开明显差距。
          const norm = Math.min(1, Math.pow(peak * 2.4, 0.55))
          // 平滑，避免柱子抖动
          smoothed = smoothed * 0.55 + norm * 0.45
          setLevel(smoothed)
          rafRef.current = requestAnimationFrame(tick)
        }
        tick()
      } catch (e: any) {
        if (!cancelled) {
          setError(
            e?.name === 'NotAllowedError' ? '麦克风权限被拒绝' : '无法读取麦克风',
          )
        }
      }
    }
    run()

    return () => {
      cancelled = true
      if (rafRef.current) cancelAnimationFrame(rafRef.current)
      streamRef.current?.getTracks().forEach((t) => t.stop())
      streamRef.current = null
      ctxRef.current?.close().catch(() => {})
      ctxRef.current = null
      setLevel(0)
      setReady(false)
    }
  }, [active])

  return { level, error, ready }
}
