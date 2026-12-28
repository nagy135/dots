import { test } from 'node:test'
import assert from 'node:assert/strict'
import { mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { execFileSync } from 'node:child_process'
import { source, prepare, publish } from './archive.ts'

test('latest verified video, unique stills, separate drafts and local history', async (t) => {
  const title = 'Dvetisíc kilometrov'
  const root = mkdtempSync(join(tmpdir(), 'rapove-'))
  t.after(() => rmSync(root, { recursive: true }))
  assert.throws(() => source(undefined, root), /No matching/)
  for (const [id, date] of [
    ['z', '2026-12-23'],
    ['a', '2026-12-25'],
    ['new', null],
  ]) {
    const dir = join(root, 'videos', String(id))
    mkdirSync(join(dir, 'shots'), { recursive: true })
    writeFileSync(
      join(dir, 'run.json'),
      JSON.stringify({ video_verified_at: date, title: id === 'a' ? title : undefined }),
    )
    writeFileSync(join(dir, 'video.mp4'), 'fixture')
    writeFileSync(join(dir, 'description.txt'), 'Doprava a dotácie.')
    writeFileSync(
      join(dir, 'sections.tsv'),
      '0\tslovo\tvlak\tshots/a.png\n5\tiná\tvoda\tshots/b.png\n8\tvlaky\tvlak\tshots/a.png',
    )
    for (const name of ['a', 'b'])
      execFileSync('ffmpeg', [
        '-v',
        'error',
        '-f',
        'lavfi',
        '-i',
        'color=blue:s=320x180',
        '-frames:v',
        '1',
        join(dir, 'shots', name + '.png'),
      ])
  }
  assert.equal(source(undefined, root).id, 'a')
  assert.equal(source('z', root).images.length, 2)
  assert.throws(() => source('new', root))
  const make = (cap: string) => prepare('a', 'shots/a.png', cap, root)
  const tags = '#slovensko #politika #satira #novinky #rap'
  assert.throws(() => make(tags), /fresh/)
  assert.throws(() => make('Text #extra'), /without hashtags/)
  assert.throws(() => make('x'.repeat(2200 - tags.length - 1)), /fresh/)
  assert.throws(() => make('Doprava a dotácie!\n\n' + tags), /fresh/)
  assert.throws(() => make('Doprava a dotácie!'))
  assert.throws(() => prepare('a', '../bad.png', 'Druhý', root))
  assert.throws(() => prepare('z', 'shots/a.png', 'Text', root), /Missing video title/)
  writeFileSync(join(root, 'videos/z/lyrics.txt'), '# Žltý vlak\n[Verse 1]')
  assert.equal(source('z', root).title, 'Žltý vlak')
  const first = make('Vlaky za polovicu.\n\n\n')
  const expected = 'Vlaky za polovicu.\n\n' + tags
  assert.equal(first.caption, expected)
  assert.equal(first.title, title)
  // Locate the white lettering on the solid blue fixture.
  const pixels = execFileSync('ffmpeg', [
    '-v',
    'error',
    '-i',
    join(first.dir, 'image.jpg'),
    '-pix_fmt',
    'gray',
    '-f',
    'rawvideo',
    '-',
  ])
  let left = 1080,
    right = 0,
    top = 608,
    bottom = 0
  pixels.forEach((value, i) => {
    if (value < 220) return
    const x = i % 1080,
      y = Math.floor(i / 1080)
    left = Math.min(left, x)
    right = Math.max(right, x)
    top = Math.min(top, y)
    bottom = Math.max(bottom, y)
  })
  assert.ok(right - left > 250 && left >= 351 && right < 729)
  assert.ok(bottom - top > 70 && top > 40 && bottom < 568)
  assert.ok(Math.abs((left + right) / 2 - 540) < 20)
  assert.ok(Math.abs((top + bottom) / 2 - 304) < 30)
  assert.throws(() => make('VLAKY za polovicu!'))
  const history = join(first.dir, 'history.json')
  let count = 0
  const mock = () => ({
    publish: async (file: string, url: string, key: string) => {
      assert.equal(file, join(first.dir, 'post.json'))
      assert.equal(JSON.parse(readFileSync(file, 'utf8')).caption, expected)
      assert.equal(key, first.fingerprint)
      assert.equal(url, 'relay')
      count++
      return { username: 'rapove_novinky', media: '123', permalink: 'https://example.test/123' }
    },
  })
  await assert.rejects(publish(first.dir, 'bad', root, mock))
  await publish(first.dir, first.fingerprint, root, mock)
  await assert.rejects(publish(first.dir, first.fingerprint, root, mock))
  assert.equal(count, 1)
  const saved = JSON.parse(readFileSync(history, 'utf8'))
  assert.equal(saved.permalink, 'https://example.test/123')
  assert.equal(saved.status, 'published')
  assert.equal(saved.media, '123')
  assert.equal(saved.caption, expected)
  const second = prepare('a', 'shots/b.png', 'Odkiaľ príde voda?\n' + tags, root)
  assert.equal(second.caption, 'Odkiaľ príde voda?\n\n' + tags)
  assert.notEqual(first.dir, second.dir)
  assert.equal(source('a', root).history.length, 2)
  assert.equal(source('a', root).images[0].image, 'shots/b.png')
  assert.equal(readFileSync(join(first.dir, 'caption.txt'), 'utf8'), expected)
  // A single unbreakable word must never silently clip or become tiny type.
  writeFileSync(
    join(root, 'videos/a/run.json'),
    JSON.stringify({
      video_verified_at: '2026-12-25',
      title: 'W'.repeat(50),
    }),
  )
  assert.throws(() => make('Ďalší týždeň'), /does not fit the profile grid/)
})
