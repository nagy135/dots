import { test } from 'node:test'
import assert from 'node:assert/strict'
import { hash } from 'node:crypto'
import { mkdtempSync, writeFileSync, rmSync, mkdirSync, readFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { execFileSync } from 'node:child_process'
import { client, draft } from './publisher.ts'
import { gFunk, rapove } from './channels.ts'
import * as reels from '../../g-funk-news-reel/scripts/reel.ts'
import * as posts from '../../g-funk-news-post/scripts/archive.ts'

test('G-Funk drafts, account checks, receipts and links stay separate from Rapové Novinky', async (t) => {
  const home = mkdtempSync(join(tmpdir(), 'g-funk-test-'))
  t.after(() => rmSync(home, { recursive: true, force: true }))
  const root = join(home, 'Documents', gFunk.archive)
  const episode = 'test'
  const dir = join(root, 'videos', episode)
  mkdirSync(join(dir, 'shots'), { recursive: true })
  const put = (name: string, value: string) => writeFileSync(join(dir, name), value)
  const metadata = (channel_id: string) =>
    put(
      'run.json',
      JSON.stringify({
        title: 'Steady Hands in Orbit',
        video_verified_at: '2026-12-27T00:00:00Z',
        youtube: {
          id: 'TEST_a-b123',
          visibility: 'public',
          upload_status: 'processed',
          channel_id,
        },
      }),
    )
  metadata(rapove.youtube)
  put('description.txt', 'A week in headlines')
  put('sections.tsv', '0\tintro\tcoast\tshots/art.png')
  put(
    'lyrics.ass',
    [
      'Dialogue: 0,0:00:00.00,0:00:04.00,Label,,0,0,0,,{\\p1}m 0 0 l 90 0',
      'Dialogue: 0,0:00:00.00,0:00:04.00,Label,,0,0,0,,{\\pos(960,862)}VERSE 1',
      'Dialogue: 0,0:00:00.00,0:00:02.00,Active,,0,0,0,,First line',
      'Dialogue: 0,0:00:02.00,0:00:04.00,Active,,0,0,0,,Second line',
      'Dialogue: 0,0:00:04.00,0:00:08.00,Label,,0,0,0,,CHORUS',
      'Dialogue: 0,0:00:04.00,0:00:06.00,Active,,0,0,0,,First hook',
      'Dialogue: 0,0:00:06.00,0:00:08.00,Active,,0,0,0,,Second hook',
    ].join('\n'),
  )
  const ffmpeg = (...args: string[]) =>
    execFileSync(
      'ffmpeg',
      ['-v', 'error', '-f', 'lavfi', '-i', 'color=blue:s=320x180:r=30', ...args],
      { cwd: dir },
    )
  ffmpeg('-frames:v', '1', 'shots/art.png')
  ffmpeg('-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo', '-t', '8', 'video.mp4')
  assert.throws(() => reels.prepare(episode, 'verse-1', 'On the coast', root), /verified public/)
  metadata(gFunk.youtube)
  const photo = posts.prepare(episode, 'shots/art.png', 'High tide', root)
  // The phone preview must show the whole stacked title with clear side gutters.
  const tile = execFileSync('ffmpeg', [
    '-v',
    'error',
    '-i',
    join(photo.dir, 'grid.jpg'),
    '-pix_fmt',
    'gray',
    '-f',
    'rawvideo',
    '-',
  ])
  assert.equal(tile.length, 126 * 168)
  const rows = new Set<number>()
  tile.forEach((value, i) => {
    if (value < 200) return
    const x = i % 126
    assert.ok(x >= 10 && x < 116)
    rows.add(Math.floor(i / 126))
  })
  assert.equal([...rows].filter((y) => !rows.has(y - 1)).length, 3)
  const topics = ['NBA', 'LeBronJames', 'BronnyJames']
  for (const invalid of [
    [],
    ['NBA'],
    [...topics, 'Lakers'],
    ['NBA', 'nba', 'Lakers'],
    ['NBA', 'GFunk', 'Lakers'],
    ['NBA', '#Lakers', 'LA'],
    ['NBA', 'Los Angeles', 'LA'],
  ]) {
    assert.throws(() => reels.prepare(episode, 'verse-1', 'Tipoff', root, invalid), /topic tags/)
  }
  assert.throws(
    () => reels.prepare(episode, 'verse-1', 'Tipoff #extra', root, topics),
    /without hashtags/,
  )
  const both = reels.prepare(episode, 'verse-1+chorus', 'Tipoff and hook', root, topics)
  const overlay = readFileSync(join(both.dir, 'lyrics.ass'), 'utf8')
  assert.match(overlay, /0:00:00\.00,0:00:04\.00,Label,.*VERSE 1\n/)
  assert.match(overlay, /0:00:04\.00,0:00:08\.00,Label,.*CHORUS\n/)
  assert.equal(overlay.match(/,Active,/g)?.length, 4)
  assert.equal(reels.next(root).exhausted, true)
  assert.throws(() => reels.prepare(episode, 'verse-1', 'Again', root, topics), /Selection changed/)
  const alone = reels.prepare(episode, 'chorus', 'Only the hook', root, topics)
  assert.throws(() => reels.next(root, 'chorus'), /not available/)
  rmSync(alone.dir, { recursive: true })
  rmSync(both.dir, { recursive: true })
  assert.throws(() => reels.next(root, 'chorus'), /not available/)
  const reel = reels.prepare(episode, 'verse-1', 'Tipoff', root, topics)
  assert.throws(() => reels.next(root, 'with-chorus'), /No unused verse and chorus/)
  assert.equal(photo.caption, 'High tide\n\n' + gFunk.postTags)
  assert.equal(
    reel.caption,
    'Tipoff\n\nhttps://youtu.be/TEST_a-b123\n\n#gfunk #rapnews #NBA #LeBronJames #BronnyJames',
  )
  assert.equal(readFileSync(join(reel.dir, 'caption.txt'), 'utf8'), reel.caption)
  assert.match(readFileSync(join(reel.dir, 'lyrics.ass'), 'utf8'), /G-FUNK NEWS   \/   VERSE 1/)
  assert.equal(reels.next(root).part, 'chorus')
  const tool = join(import.meta.dirname, '../../g-funk-news-reel/scripts/reel.ts')
  execFileSync(process.execPath, [tool, 'draft', episode, 'chorus', 'NASA', 'Spacewalk', 'ISS'], {
    env: { ...process.env, HOME: home },
    input: 'The hook',
  })
  const hookDir = join(root, 'reels', episode, 'chorus')
  const file = join(hookDir, 'reel.json')
  const hook = JSON.parse(readFileSync(file, 'utf8'))
  assert.ok(hook.caption.endsWith('#gfunk #rapnews #NASA #Spacewalk #ISS'))
  writeFileSync(file, JSON.stringify({ ...hook, topicTags: topics }))
  await assert.rejects(
    reels.publish(hookDir, hook.fingerprint, root, () => assert.fail('Unexpected connection')),
    /hashtags/,
  )
  assert.equal(reels.next(root).exhausted, true)
  metadata(rapove.youtube)
  await assert.rejects(
    reels.publish(reel.dir, reel.fingerprint, root, () => assert.fail('Unexpected connection')),
    /verified public/,
  )
  metadata(gFunk.youtube)

  for (const [item, name, workflow] of [
    [photo, 'post.json', posts],
    [reel, 'reel.json', reels],
  ] as const) {
    const file = join(item.dir, name)
    const post = draft(file, gFunk)
    assert.equal(post.username, 'g_funk_news')
    assert.throws(() => draft(file, rapove), /Wrong account/)
    const other = join(item.dir, 'other.json')
    writeFileSync(
      other,
      JSON.stringify({ ...JSON.parse(readFileSync(file, 'utf8')), username: rapove.username }),
    )
    assert.throws(() => draft(other, gFunk), /Wrong account/)
    assert.notEqual(hash('sha256', JSON.stringify(draft(other))), item.fingerprint)
    const wrong = client(
      'mock',
      'v1.0',
      async () => Response.json({ id: rapove.accountId, username: rapove.username }),
      gFunk,
    )
    await assert.rejects(wrong.publish(file, 'relay', item.fingerprint), /different account/)
    let submissions = 0
    const media = '123'
    const permalink = 'https://www.instagram.com/p/TEST/'
    const data = readFileSync(join(item.dir, name === 'post.json' ? 'image.jpg' : 'reel.mp4'))
    const api = client(
      'mock',
      'v1.0',
      async (url, init) => {
        const u = new URL(String(url))
        if (u.hostname === 'nixpi.tail6650cb.ts.net')
          return Response.json(
            {
              url: 'https://relay.infiniter.tech/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa',
              size: data.length,
            },
            { status: 201 },
          )
        if (u.hostname === 'relay.infiniter.tech') return new Response(data)
        const path = u.pathname.slice('/v1.0/'.length)
        if (path === gFunk.accountId) return Response.json({ id: path, username: gFunk.username })
        if (path === gFunk.accountId + '/media') {
          const fields = init?.body as URLSearchParams
          assert.equal(fields.get('caption'), item.caption)
          assert.equal(fields.get('share_to_feed'), name === 'post.json' ? null : 'false')
          return Response.json({ id: '456' })
        }
        if (path === '456') return Response.json({ status_code: 'FINISHED' })
        if (path === gFunk.accountId + '/media_publish') {
          submissions++
          return Response.json({ id: media })
        }
        assert.equal(path, media)
        return Response.json({
          id: media,
          username: gFunk.username,
          caption: item.caption,
          permalink,
        })
      },
      gFunk,
    )
    const result = await workflow.publish(item.dir, item.fingerprint, root, () => api)
    assert.equal(result.username, gFunk.username)
    assert.equal((await api.verify(file)).permalink, permalink)
    await assert.rejects(api.publish(file, 'relay', item.fingerprint), /Receipt already exists/)
    assert.equal(submissions, 1)
  }
})

test('G-Funk keeps one opening chorus and orders all numbered verses numerically', (t) => {
  const dir = mkdtempSync(join(tmpdir(), 'g-funk-parts-'))
  t.after(() => rmSync(dir, { recursive: true, force: true }))
  const parts = (labels: string[]) => {
    const time = (i: number) => '0:00:' + String(i).padStart(2, '0') + '.00'
    const cues = labels.map(
      (label, i) =>
        `Dialogue: 0,${time(i)},${time(i + 1)},Label,,0,0,0,,{\\pos(960,862)}${label}`,
    )
    writeFileSync(join(dir, 'lyrics.ass'), cues.join('\n'))
    const script = join(import.meta.dirname, 'render.py')
    return JSON.parse(
      execFileSync('python3', ['-IB', script, 'parts', dir, 'en'], { encoding: 'utf8' }),
    )
  }
  const numbers = Array.from({ length: 10 }, (_, i) => i + 1)
  assert.deepEqual(parts(['CHORUS', ...numbers.flatMap((n) => ['VERSE ' + n, 'CHORUS'])]), [
    'verse-1',
    'chorus',
    ...numbers.slice(1).map((n) => 'verse-' + n),
  ])
  assert.deepEqual(parts(['VERSE 1', 'VERSE 2']), ['verse-1', 'verse-2'])
})
