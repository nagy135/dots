import { execFileSync } from 'node:child_process'
import { hash, randomUUID } from 'node:crypto'
import {
  existsSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  renameSync,
  rmSync,
  writeFileSync,
} from 'node:fs'
import { homedir } from 'node:os'
import { join, resolve } from 'node:path'
import { draft, macClient } from './publisher.ts'
import { createArchive } from './archive.ts'
import type { Channel } from './channels.ts'

const read = (file: string) => readFileSync(file, 'utf8')

export function createReels(channel: Channel) {
  const root = join(homedir(), 'Documents', channel.archive)
  const { source } = createArchive(channel)
  function reelTags(topics: string[] = []) {
    const fixed = channel.reelTags.split(' ')
    if (
      !Array.isArray(topics) ||
      topics.length !== channel.reelTopicCount ||
      topics.some((tag) => typeof tag !== 'string' || !/^(?=.*\p{L})[\p{L}\p{M}\p{N}_]+$/u.test(tag))
    )
      throw Error(`Expected ${channel.reelTopicCount} topic tags as separate words without #`)
    const tags = [...fixed, ...topics.map((tag) => '#' + tag)]
    if (new Set(tags.map((tag) => tag.normalize().toLowerCase())).size !== tags.length)
      throw Error('Use distinct topic tags without repeating the fixed hashtags')
    return tags.join(' ')
  }

  function episodeLink(path: string) {
    const { youtube } = JSON.parse(read(join(path, 'run.json')))
    if (
      typeof youtube?.id !== 'string' ||
      !/^[\w-]{11}$/.test(youtube.id) ||
      youtube.channel_id !== channel.youtube ||
      youtube.visibility !== 'public' ||
      youtube.upload_status !== 'processed'
    )
      throw Error('Missing verified public YouTube episode in ' + path + '/run.json')
    const link = 'https://youtu.be/' + youtube.id
    const watch = 'https://www.youtube.com/watch?v=' + youtube.id
    if (youtube.url && youtube.url !== link && youtube.url !== watch)
      throw Error('YouTube URL does not match the episode ID in ' + path + '/run.json')
    return link
  }

  const footer = (link: string, hashtags: string) => `\n\n${link}\n\n${hashtags}`

  const canonical = (s: string) =>
    s
      .toLowerCase()
      .replace(/[^\p{L}\p{N}]+/gu, ' ')
      .trim()

  function section(action: 'parts' | 'plan' | 'render', path: string, part?: string, cwd?: string) {
    const script = join(import.meta.dirname, 'render.py')
    const args = ['-IB', script, action, path]
    if (part !== undefined) args.push(part)
    return JSON.parse(
      execFileSync('python3', [...args, channel.language], {
        cwd,
        encoding: 'utf8',
      }),
    )
  }

  function next(base = root, request?: string) {
    const src = source(undefined, base)
    const folder = join(base, 'reels', src.id)
    const order: string[] = section('parts', src.path)
    const history = []
    const joined = order.filter((p) => p !== 'chorus').map((p) => p + '+chorus')
    for (const part of [...order, ...joined]) {
      const dir = join(folder, part)
      if (!existsSync(dir)) continue
      const saved = JSON.parse(read(join(dir, 'reel.json')))
      if (saved.episode !== src.id || saved.part !== part || !saved.status)
        throw Error('Check incomplete Reel history at ' + dir)
      history.push({
        part,
        dir,
        caption: saved.caption,
        status: saved.status,
        permalink: saved.permalink,
      })
    }
    // A joined Reel uses up the slots of both its sections.
    const used = history.flatMap((h) => h.part.split('+'))
    let part = order.find((p) => !used.includes(p))
    if (request === 'chorus') {
      // Asked for on its own, the chorus may repeat a joined Reel but never a chorus Reel.
      const joinedChorus = history.some((h) => h.part.endsWith('+chorus'))
      if (history.some((h) => h.part === 'chorus') || (part !== 'chorus' && !joinedChorus))
        throw Error('Selection changed or exhausted. The chorus is not available on its own.')
      part = 'chorus'
    }
    if (!part) return { episode: src.id, history, exhausted: true as const }
    if (request === 'with-chorus') {
      if (part === 'chorus' || used.includes('chorus') || !order.includes('chorus'))
        throw Error('No unused verse and chorus to join')
      part += '+chorus'
    }
    return {
      episode: src.id,
      history,
      exhausted: false as const,
      path: src.path,
      description: src.description,
      posts: src.history.map((p) => p.caption),
      part,
      plan: section('plan', src.path, part),
    }
  }

  function save(file: string, data: object) {
    const tmp = file + '.' + randomUUID()
    writeFileSync(tmp, JSON.stringify(data, null, 2) + '\n', { flag: 'wx', mode: 0o600 })
    renameSync(tmp, file)
  }

  function prepare(episode: string, part: string, caption: string, base = root, topics: string[] = []) {
    const src = next(base, part.endsWith('+chorus') ? 'with-chorus' : part === 'chorus' ? part : undefined)
    if (src.exhausted || src.episode !== episode || src.part !== part)
      throw Error('Selection changed or exhausted. Run next again.')
    const previous = [src.description, ...src.posts, ...src.history.map((h) => h.caption)]
    const link = episodeLink(src.path)
    const hashtags = reelTags(topics)
    let body = caption.trim()
    if (body.endsWith(hashtags)) body = body.slice(0, -hashtags.length).trimEnd()
    if (body.endsWith(link)) body = body.slice(0, -link.length).trimEnd()
    if (/\byoutu(?:\.be|be\.com)\//i.test(body))
      throw Error('Write the caption without YouTube links')
    if (/#[_\p{L}\p{N}]/u.test(body)) throw Error('Write the caption without hashtags')
    const plain = canonical(body)
    caption = body + footer(link, hashtags)
    if (!plain || caption.length > 2200 || previous.some((c) => canonical(c).includes(plain)))
      throw Error('Write a fresh caption for this section')
    const folder = join(base, 'reels', src.episode)
    mkdirSync(folder, { recursive: true, mode: 0o700 })
    const dir = join(folder, part)
    // Only a complete local draft consumes a slot. Concurrent renders cannot replace it.
    const staging = mkdtempSync(join(folder, '.render-'))
    try {
      const plan = section('render', src.path, part, staging)
      if (JSON.stringify(plan) !== JSON.stringify(src.plan)) throw Error('Section changed')
      const file = join(staging, 'reel.json')
      const data = {
        episode,
        ...plan,
        username: channel.username,
        video: 'reel.mp4',
        caption,
        ...(topics.length ? { topicTags: topics } : {}),
        sha256: hash('sha256', readFileSync(join(staging, 'reel.mp4'))),
        created_at: new Date().toISOString(),
        status: 'draft',
      }
      writeFileSync(join(staging, 'caption.txt'), caption, { mode: 0o600 })
      save(file, data)
      const fingerprint = hash('sha256', JSON.stringify(draft(file, channel)))
      save(file, { ...data, fingerprint })
      renameSync(staging, dir)
      return { dir, episode, part, caption, fingerprint }
    } finally {
      rmSync(staging, { recursive: true, force: true })
    }
  }

  async function publish(
    dir: string,
    fingerprint: string,
    base = root,
    connect: () => Pick<ReturnType<typeof macClient>, 'publish'> = () => macClient(channel),
  ) {
    const file = join(dir, 'reel.json')
    const saved = read(file)
    const data = JSON.parse(saved)
    const post = draft(file, channel)
    if (
      !/^[\w-]+$/.test(data.episode) ||
      !data.part
        .split('+')
        .every((p: string) => section('parts', join(base, 'videos', data.episode)).includes(p)) ||
      resolve(dir) !== join(base, 'reels', data.episode, data.part) ||
      data.status !== 'draft' ||
      data.video !== 'reel.mp4' ||
      post.media_type !== 'REELS' ||
      data.fingerprint !== fingerprint ||
      hash('sha256', JSON.stringify(post)) !== fingerprint ||
      post.caption !== read(join(dir, 'caption.txt'))
    )
      throw Error('Expected the unchanged, approved Reel draft')
    const link = episodeLink(join(base, 'videos', data.episode))
    if (!post.caption.endsWith(footer(link, reelTags(data.topicTags))))
      throw Error('Review the Reel again with the current YouTube link and hashtags before publishing')
    const api = connect()
    const lock = join(dir, '.publishing')
    writeFileSync(lock, fingerprint, { flag: 'wx', mode: 0o600 })
    try {
      if (read(file) !== saved) throw Error('Draft changed')
      save(file, { ...data, status: 'submitting' })
      const result = await api.publish(file, 'relay', fingerprint)
      const published_at = new Date().toISOString()
      save(file, { ...data, ...result, published_at, status: 'published' })
      return result
    } finally {
      rmSync(lock)
    }
  }

  async function run() {
    const [action, arg, extra, ...topics] = process.argv.slice(2)
    if (action === 'next' && (!arg || ['with-chorus', 'chorus'].includes(arg)))
      console.log(JSON.stringify(next(root, arg), null, 2))
    else if (action === 'draft') console.log(prepare(arg, extra, readFileSync(0, 'utf8'), root, topics))
    else if (action === 'publish') console.log(await publish(arg, extra))
    else throw Error('Use next [with-chorus | chorus], draft <episode> <part> [topic tags...] or publish <dir> <fingerprint>')
  }
  return { next, prepare, publish, run }
}
