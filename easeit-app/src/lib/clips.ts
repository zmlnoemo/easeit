/**
 * 录音片段仓库 —— 跨页面共享的模块级存储。
 *
 * 训练页录下用户的原声，复盘页要能回放。两个页面不是同一棵组件树，
 * 所以片段存在这里（单例模块），路由切换时不会丢。
 *
 * 只在内存里保存 Blob URL，不上传服务器（PRD §10 本地优先）。
 */
import type { Clip } from './voice'

let store: Clip[] = []
const listeners = new Set<(c: Clip[]) => void>()

export function getClips(): Clip[] {
  return store
}

export function addClip(clip: Clip): void {
  store = [...store, clip]
  listeners.forEach((fn) => fn(store))
}

export function clearClips(): void {
  store.forEach((c) => URL.revokeObjectURL(c.url))
  store = []
  listeners.forEach((fn) => fn(store))
}

export function subscribe(fn: (c: Clip[]) => void): () => void {
  listeners.add(fn)
  return () => {
    listeners.delete(fn)
  }
}
