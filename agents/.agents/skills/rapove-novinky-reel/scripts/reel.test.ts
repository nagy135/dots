import { test } from 'node:test'
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { cpSync, mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { next, prepare, publish } from './reel.ts'
import { client } from '../../instagram/scripts/publisher.ts'

test('three sections per verified video across invocations, independent of photo history', async (t) => {
  const root = mkdtempSync(join(tmpdir(), 'reel-test-'))
  t.after(() => rmSync(root, { recursive: true, force: true }))
  const id = 'test-episode'
  const dir = join(root, 'videos', id)
  const posts = join(root, 'posts', id, '1')
  const put = (file: string, text: string) => writeFileSync(join(dir, file), text)
  for (const path of [posts, join(dir, 'shots'), join(dir, 'check')])
    mkdirSync(path, { recursive: true })
  const prior = 'Already on the feed'
  writeFileSync(
    join(posts, 'history.json'),
    JSON.stringify({ caption: prior, status: 'published' }),
  )
  put('run.json', JSON.stringify({ video_verified_at: '2026-12-25T13:00:00Z' }))
  put('description.txt', 'Example episode')
  put('video.mp4', 'verified')
  put(
    'sections.tsv',
    'start_s\twords\ttopic\timage\n0\tx\tone\tshots/a.png\n3\ty\ttwo\tshots/b.png',
  )
  put(
    'lyrics.txt',
    '[Intro]\nTag\n[Verse 1]\nA\nB\n[Chorus]\nC\nD\n[Verse 2]\nE\nF\n[Chorus]\nC\nD\n[Verse 3]\nG\nH',
  )
  const words = ['Tag', 'A', 'B', 'C', 'D', 'E', 'F', 'C', 'D', 'G', 'H', 'Tag'].map((word, i) => ({
    word: word + '\n',
    start_s: i * 2,
    end_s: i * 2 + 1.9,
  }))
  put('check/alignment.json', JSON.stringify({ words: [] }))
  put('check/alignment-overlay.json', JSON.stringify({ words }))
  const media = (...args: string[]) =>
    execFileSync('ffmpeg', ['-v', 'error', '-f', 'lavfi', ...args], { cwd: dir })
  media('-i', 'anullsrc=r=48000:cl=stereo', '-t', '16', 'song.mp3')
  for (const color of ['blue', 'red'])
    media(
      '-i',
      'color=' + color + ':s=320x180',
      '-frames:v',
      '1',
      color === 'blue' ? 'shots/a.png' : 'shots/b.png',
    )
  assert.throws(() => prepare(id, 'verse-1', prior, root), /fresh/)
  const drafts = []
  for (const [i, part] of ['verse-1', 'chorus', 'verse-2'].entries()) {
    const selection = next(root)
    assert.equal(selection.exhausted, false)
    assert.equal(selection.part, part)
    assert.equal(selection.plan.start, 2 + i * 4)
    assert.equal(selection.plan.end, 6 + i * 4)
    assert.equal(selection.plan.cuts[0].image, i === 0 ? 'shots/a.png' : 'shots/b.png')
    drafts.push(prepare(id, part, 'Test ' + part, root))
    assert.throws(() => prepare(id, part, 'repeated', root), /changed or exhausted/)
  }
  assert.equal(next(root).exhausted, true)
  assert.throws(() => prepare(id, 'verse-3', 'Fourth', root), /exhausted/)
  const first = drafts[0]
  const bytes = readFileSync(join(first.dir, 'reel.mp4'))
  const sample = (time: string, crop: string) =>
    execFileSync('ffmpeg', [
      '-v',
      'error',
      '-ss',
      time,
      '-i',
      join(first.dir, 'reel.mp4'),
      '-frames:v',
      '1',
      '-vf',
      'crop=' + crop,
      '-f',
      'rawvideo',
      '-pix_fmt',
      'rgb24',
      '-',
    ])
  assert.ok(sample('0.5', '16:16:500:600')[2] > 220)
  assert.ok(sample('1.5', '16:16:500:600')[0] > 220)
  // Bright glyphs over the dark background must actually change with the sung line.
  const line = (time: string) => sample(time, '180:160:410:1154')
  assert.ok(line('0.5').some((x) => x > 220))
  assert.notDeepEqual(line('0.5'), line('2.5'))
  let submissions = 0
  const mock = () =>
    client('mock', 'v1.0', async (input, init) => {
      const url = new URL(String(input))
      if (url.pathname === '/upload') {
        const body = init?.body as FormData
        const media = body.get('file') as File
        assert.equal(media.type, 'video/mp4')
        assert.equal(body.get('expires_in'), '3600')
        assert.deepEqual(Buffer.from(await media.arrayBuffer()), bytes)
        return Response.json(
          { size: bytes.length, url: 'https://relay.infiniter.tech/' + 'a'.repeat(36) },
          { status: 201 },
        )
      }
      if (url.hostname === 'relay.infiniter.tech') return new Response(bytes)
      switch (url.pathname.split('/').pop()) {
        case '17841411584586429':
          return Response.json({ id: '17841411584586429', username: 'rapove_novinky' })
        case 'media': {
          const params = init?.body as URLSearchParams
          assert.equal(params.get('media_type'), 'REELS')
          assert.equal(params.get('share_to_feed'), 'false')
          assert.equal(params.get('caption'), first.caption)
          assert.match(params.get('video_url')!, /download=1/)
          assert.equal(params.has('image_url'), false)
          return Response.json({ id: '123' })
        }
        case '123':
          return Response.json({ status_code: 'FINISHED' })
        case 'media_publish':
          submissions++
          return Response.json({ id: '456' })
        case '456':
          return Response.json({ permalink: 'https://example.test/reel/456' })
        default:
          throw Error('Unexpected request')
      }
    })
  const send = (fp: string) => publish(first.dir, fp, root, mock)
  await assert.rejects(send('unreviewed'))
  await send(first.fingerprint)
  await assert.rejects(send(first.fingerprint))
  assert.equal(submissions, 1)
  assert.equal(next(root).history[0].status, 'published')
  assert.equal(next(root).exhausted, true)
  const second = drafts[1]
  const interrupted = () =>
    publish(second.dir, second.fingerprint, root, () => ({
      publish: async () => {
        throw Error('timeout')
      },
    }))
  await assert.rejects(interrupted(), /timeout/)
  await assert.rejects(interrupted(), /approved/)
  assert.equal(next(root).history[1].status, 'submitting')

  const newer = join(root, 'videos', 'second')
  cpSync(dir, newer, { recursive: true })
  const mark = (stamp: string | null) =>
    writeFileSync(join(newer, 'run.json'), JSON.stringify({ video_verified_at: stamp }))
  mark(null)
  assert.equal(next(root).exhausted, true)
  mark('2026-12-26T14:00:00Z')
  const fresh = next(root)
  assert.equal(fresh.exhausted, false)
  assert.equal(fresh.part, 'verse-1')
  assert.equal(fresh.episode, 'second')
  assert.equal(fresh.history.length, 0)
})
