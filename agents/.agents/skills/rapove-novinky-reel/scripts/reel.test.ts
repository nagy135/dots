import { test } from 'node:test'
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { cpSync, mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { next, prepare, publish } from './reel.ts'
import { client } from '../../instagram/scripts/publisher.ts'

test('three verses and repeated choruses yield four Reels across invocations', async (t) => {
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
  const upload = {
    id: 'TEST_a-b123',
    url: 'https://youtu.be/TEST_a-b123',
    channel_id: 'UCMRc1toI89knx7W_7IXU_Tg',
    visibility: 'public',
    upload_status: 'processed',
  }
  const setUpload = (youtube?: typeof upload) =>
    put('run.json', JSON.stringify({ video_verified_at: '2026-12-25T13:00:00Z', youtube }))
  setUpload()
  put('description.txt', 'Example episode')
  const rows = ['start_s\twords\ttopic\timage', '0\tintro\tintro\tshots/b.png']
  const cues = []
  const labels = ['1. SLOHA', 'REFRÉN', '2. SLOHA', 'REFRÉN', '3. SLOHA', 'REFRÉN']
  const duration = String(2 + 4 * labels.length)
  for (const [i, label] of labels.entries()) {
    const time = (offset: number) => '0:00:' + String(2 + i * 4 + offset).padStart(2, '0') + '.00'
    cues.push(`Dialogue: 0,${time(0)},${time(4)},Label,,0,0,0,,${label}`)
    for (const [j, name] of ['a', 'b'].entries()) {
      rows.push(`${2 + i * 4 + j * 2}\tword\tone story\tshots/${name}.png`)
      cues.push(`Dialogue: 0,${time(j * 2)},${time(j * 2 + 2)},Active,,0,0,0,,${name}`)
    }
  }
  put('lyrics.ass', cues.join('\n'))
  const media = (...args: string[]) =>
    execFileSync('ffmpeg', ['-v', 'error', '-f', 'lavfi', ...args], { cwd: dir })
  media('-i', 'anullsrc=r=48000:cl=stereo', '-t', duration, 'song.mp3')
  for (const color of ['blue', 'red'])
    media(
      '-i',
      'color=' + color + ':s=320x180',
      '-frames:v',
      '1',
      color === 'blue' ? 'shots/a.png' : 'shots/b.png',
    )
  const concat = () =>
    execFileSync(
      'python3',
      [
        '-IB',
        join(import.meta.dirname, '../../rapove-novinky-generate/scripts/shot_list.py'),
        dir,
        duration,
      ],
      { stdio: 'pipe' },
    )
  put('sections.tsv', rows.slice(0, -1).join('\n'))
  assert.throws(concat, /Missing image changes/)
  put('sections.tsv', rows.join('\n').replace('shots/a.png', 'shots/b.png'))
  assert.throws(concat, /different image/)
  put('sections.tsv', rows.join('\n'))
  concat()
  execFileSync(
    'ffmpeg',
    [
      '-v',
      'error',
      '-f',
      'concat',
      '-safe',
      '0',
      '-i',
      'sections.ffconcat',
      '-i',
      'song.mp3',
      '-vf',
      'fps=30,format=yuv420p',
      '-t',
      duration,
      '-c:v',
      'libx264',
      '-c:a',
      'aac',
      'video.mp4',
    ],
    { cwd: dir },
  )
  // Prove the editor reads the finished video even when the stills and song change.
  rmSync(join(dir, 'song.mp3'))
  put('shots/a.png', 'changed')
  const tryDraft = () => prepare(id, 'verse-1', 'Test', root)
  assert.throws(tryDraft, /verified public YouTube/)
  for (const change of [
    { visibility: 'private' },
    { upload_status: 'uploaded' },
    { channel_id: 'other' },
    { id: 'bad id' },
    { url: 'https://youtu.be/WRONG_video' },
  ]) {
    setUpload({ ...upload, ...change })
    assert.throws(tryDraft, /YouTube/)
  }
  setUpload(upload)
  assert.throws(() => prepare(id, 'verse-1', 'Test https://youtu.be/WRONG_video', root), /YouTube/)
  assert.throws(() => prepare(id, 'verse-1', prior, root), /fresh/)
  const tags = '#slovensko #rap #humor #politika #spravy'
  assert.throws(() => prepare(id, 'verse-1', 'Test', root, ['NBA']), /topic tags/)
  const ending = '\n\n' + upload.url + '\n\n' + tags
  assert.throws(() => prepare(id, 'verse-1', tags, root), /fresh/)
  assert.throws(() => prepare(id, 'verse-1', 'Text #extra', root), /without hashtags/)
  assert.throws(() => prepare(id, 'verse-1', 'x'.repeat(2201 - ending.length), root), /fresh/)
  const drafts = []
  for (const [i, part] of ['verse-1', 'chorus', 'verse-2', 'verse-3'].entries()) {
    const selection = next(root)
    assert.equal(selection.exhausted, false)
    assert.equal(selection.part, part)
    const cue = [0, 1, 2, 4][i]
    assert.equal(selection.plan.label, labels[cue])
    assert.equal(selection.plan.start, 2 + cue * 4)
    assert.equal(selection.plan.end, 6 + cue * 4)
    assert.equal(selection.plan.cuts[0].image, 'shots/a.png')
    const body = 'Test ' + part
    const input = body + ['\n\n\n', '\n' + tags, ending, ''][i]
    const result = prepare(id, part, input, root)
    const expected = body + ending
    assert.equal(result.caption, expected)
    assert.equal(readFileSync(join(result.dir, 'caption.txt'), 'utf8'), expected)
    assert.equal(next(root).history[i].caption, expected)
    drafts.push(result)
    assert.throws(() => prepare(id, part, 'repeated', root), /changed or exhausted/)
  }
  assert.equal(next(root).exhausted, true)
  assert.throws(() => prepare(id, 'verse-4', 'Fifth', root), /exhausted/)
  const fourth = drafts[3]
  assert.match(readFileSync(join(fourth.dir, 'lyrics.ass'), 'utf8'), /RAPOVÉ NOVINKY   \/   3\. SLOHA/)
  await publish(fourth.dir, fourth.fingerprint, root, () => ({
    publish: async () => ({
      username: 'rapove_novinky',
      media: '789',
      permalink: 'https://example.test/reel/789',
    }),
  }))
  assert.equal(next(root).history[3].status, 'published')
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
  assert.ok(sample('2.5', '16:16:500:600')[0] > 220)
  // Portrait composition of the reviewed Reel. Check the fade and both highlights.
  const peak = (time: string, y: number) =>
    Math.max(...sample(time, '120:80:440:' + (y - 40)))
  assert.ok(peak('0', 1045) < 100)
  assert.ok(peak('0.5', 1045) > 220)
  assert.ok(peak('0.5', 1240) < 180)
  assert.ok(peak('2.5', 1045) < 180)
  assert.ok(peak('2.5', 1240) > 220)
  assert.ok(sample('0.5', '16:2:500:414')[2] > 220)
  assert.ok(sample('0.5', '16:2:500:412')[2] < 100)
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
  setUpload({ ...upload, id: 'OTHER_video', url: 'https://youtu.be/OTHER_video' })
  await assert.rejects(send(first.fingerprint), /current YouTube link/)
  assert.equal(submissions, 0)
  setUpload(upload)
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
  assert.throws(() => prepare('second', 'verse-1', 'Other episode', root), /verified public YouTube/)
  const youtube = { ...upload, id: 'OTHER_video', url: 'https://www.youtube.com/watch?v=OTHER_video' }
  writeFileSync(
    join(newer, 'run.json'),
    JSON.stringify({ video_verified_at: '2026-12-26T14:00:00Z', youtube }),
  )
  const other = prepare('second', 'verse-1', 'Other episode', root)
  assert.equal(other.caption, 'Other episode\n\nhttps://youtu.be/OTHER_video\n\n' + tags)
})
