import { hash, randomUUID } from 'node:crypto'
import {
  existsSync,
  mkdirSync,
  readFileSync,
  readdirSync,
  renameSync,
  statSync,
  unlinkSync,
  writeFileSync,
} from 'node:fs'
import { homedir } from 'node:os'
import { basename, join, resolve } from 'node:path'
import { execFileSync } from 'node:child_process'
import { draft, macClient } from './publisher.ts'
import type { Channel } from './channels.ts'

const read = (file: string) => readFileSync(file, 'utf8').trim()
const record = (file: string) => JSON.parse(read(file))
const folders = (path: string) =>
  existsSync(path)
    ? readdirSync(path, { withFileTypes: true })
        .filter((e) => e.isDirectory())
        .map((e) => join(path, e.name))
        .sort()
        .reverse()
    : []
function save(path: string, object: unknown) {
  const tmp = path + '.' + randomUUID()
  writeFileSync(tmp, JSON.stringify(object, null, 2) + '\n', { mode: 0o600, flag: 'wx' })
  renameSync(tmp, path)
}

export function createArchive(channel: Channel) {
  const root = join(homedir(), 'Documents', channel.archive)
  const hashtags = channel.postTags

  function source(video?: string, base = root) {
    const verified = folders(join(base, 'videos')).filter((dir) => {
      if (video && basename(dir) !== video) return false
      return (
        ['video.mp4', 'description.txt', 'sections.tsv', 'run.json'].every((f) => {
          const name = join(dir, f)
          return existsSync(name) && statSync(name).isFile() && statSync(name).size > 0
        }) && !!record(join(dir, 'run.json')).video_verified_at
      )
    })
    const timestamp = (dir: string) => Date.parse(record(join(dir, 'run.json')).video_verified_at)
    const path = verified
      .filter((d) => Number.isFinite(timestamp(d)))
      .sort((a, b) => timestamp(b) - timestamp(a))[0]
    if (!path) throw Error('No matching verified video with a description and shot list')
    const id = basename(path)
    const shots = new Map<string, string>()
    for (const row of read(join(path, 'sections.tsv')).split(/\r?\n/)) {
      const [start, , topic, image] = row.split('\t')
      if (!start || !Number.isFinite(Number(start))) continue
      if (!/^shots\/[\w-]+\.png$/.test(image) || !existsSync(join(path, image)))
        throw Error('Invalid shot: ' + image)
      shots.set(image, topic)
    }
    if (!shots.size) throw Error('No reviewed shots')
    const history = folders(join(base, 'posts', id))
      .filter((d) => existsSync(join(d, 'history.json')))
      .map((d) => record(join(d, 'history.json')))
    const images = [...shots]
      .map(([image, topic]) => ({
        image,
        topic,
        uses: history.filter((h) => h.image === image && h.status === 'published').length,
      }))
      .sort((a, b) => a.uses - b.uses)
    const description = read(join(path, 'description.txt'))
    if (!description) throw Error('Empty video description')
    const saved = record(join(path, 'run.json')).title
    const lyrics = join(path, 'lyrics.txt')
    const heading = existsSync(lyrics) ? read(lyrics).match(/^#\s+(.+)/)?.[1] : ''
    const title = (typeof saved === 'string' && saved.trim()) || heading?.trim()
    return { id, path, title, description, images, history }
  }

  // Use the same font and subtitle renderer as the lyric videos. ASS alignment 5
  // centers the entire block, including titles that wrap onto multiple lines.
  function titleOverlay(title: string) {
    const longest = Math.max(...title.split(/\s+/).map((word) => word.length))
    const size = Math.floor(Math.min(146, 1480 / longest, 710 / Math.sqrt(title.length)))
    if (size < 48 || /[{}\\\r\n]/.test(title)) throw Error('Check the title before rendering')
    return `[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 608
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Title,Avenir Next Condensed,${size},&H00FFFFFF,&H00FFFFFF,&H001F140B,&H65000000,-1,0,0,0,100,100,0,0,1,6,4,5,64,64,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,0:00:01.00,Title,,0,0,0,,${title}
`
  }

  function captionBody(caption: string) {
    const text = caption.trim()
    return text.endsWith(hashtags) ? text.slice(0, -hashtags.length).trimEnd() : text
  }

  function canonical(s: string) {
    return s
      .toLowerCase()
      .replace(/[^\p{L}\p{N}]+/gu, ' ')
      .trim()
  }
  function prepare(video: string, image: string, caption: string, base = root) {
    const src = source(video, base)
    if (!src.images.some((s) => s.image === image))
      throw Error('Choose a reviewed shot from this video')
    const body = captionBody(caption)
    if (/#[_\p{L}\p{N}]/u.test(body)) throw Error('Write the caption without hashtags')
    const plain = canonical(body)
    caption = `${body}\n\n${hashtags}`
    if (
      !plain ||
      caption.length > 2200 ||
      [src.description, ...src.history.map((h) => captionBody(h.caption))].some((t) =>
        canonical(t).includes(plain),
      )
    )
      throw Error('Write a fresh, distinct caption of up to 2200 characters')
    if (!src.title) throw Error('Missing video title in run.json and lyrics.txt')
    const overlay = titleOverlay(src.title)
    const now = new Date().toISOString()
    const dir = join(
      base,
      'posts',
      src.id,
      now.replace(/[:.]/g, '-') + '-' + randomUUID().slice(0, 8),
    )
    mkdirSync(dir, { recursive: true, mode: 0o700 })
    const jpg = join(dir, 'image.jpg')
    writeFileSync(join(dir, 'title.ass'), overlay)
    execFileSync(
      'ffmpeg',
      [
        '-v',
        'error',
        '-nostdin',
        '-n',
        '-i',
        join(src.path, image),
        '-vf',
        'scale=1080:-2:flags=lanczos,ass=title.ass:fontsdir=/System/Library/Fonts',
        '-q:v',
        '2',
        '-frames:v',
        '1',
        jpg,
      ],
      { cwd: dir },
    )
    writeFileSync(join(dir, 'caption.txt'), caption)
    const file = join(dir, 'post.json')
    save(file, {
      username: channel.username,
      image: 'image.jpg',
      caption,
      sha256: hash('sha256', readFileSync(jpg)),
    })
    const fingerprint = hash('sha256', JSON.stringify(draft(file, channel)))
    const data = {
      video: src.id,
      title: src.title,
      image,
      caption,
      created_at: now,
      status: 'draft',
      fingerprint,
    }
    save(join(dir, 'history.json'), data)
    return { dir, ...data }
  }

  async function publish(
    dir: string,
    fingerprint: string,
    base = root,
    connect: () => Pick<ReturnType<typeof macClient>, 'publish'> = () => macClient(channel),
  ) {
    const meta = join(dir, 'history.json')
    const data = record(meta)
    if (
      resolve(dir) !== join(base, 'posts', basename(data.video), basename(dir)) ||
      data.status !== 'draft' ||
      data.fingerprint !== fingerprint ||
      !/^[a-f0-9]{64}$/.test(fingerprint)
    )
      throw Error('Expected the approved archive draft')
    const file = join(dir, 'post.json')
    const post = draft(file, channel)
    if (
      post.caption !== data.caption ||
      post.caption !== read(join(dir, 'caption.txt')) ||
      hash('sha256', JSON.stringify(post)) !== fingerprint
    )
      throw Error('Draft changed')
    const lock = join(base, 'posts', data.video, '.publishing')
    writeFileSync(lock, basename(dir), { flag: 'wx' })
    try {
      const src = source(data.video, base)
      const plain = canonical(captionBody(post.caption))
      if (
        src.history.some((h) => h.status !== 'draft' && canonical(captionBody(h.caption)) === plain)
      )
        throw Error('Check earlier attempt first')
      const api = connect()
      save(meta, { ...data, status: 'submitting' })
      const result = await api.publish(file, 'relay', fingerprint)
      const published = {
        ...data,
        status: 'published',
        published_at: new Date().toISOString(),
        ...result,
      }
      save(meta, published)
      return published
    } finally {
      unlinkSync(lock)
    }
  }
  async function run() {
    const [action, arg, extra] = process.argv.slice(2)
    if (action === 'source') console.log(JSON.stringify(source(arg), null, 2))
    else if (action === 'draft') console.log(prepare(arg, extra, readFileSync(0, 'utf8').trim()))
    else if (action === 'publish') console.log(await publish(arg, extra))
    else throw Error('Use source [video], draft <video> <shot> or publish <dir> <fingerprint>')
  }
  return { source, prepare, publish, run }
}
