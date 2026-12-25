import { test } from 'node:test'
import assert from 'node:assert/strict'
import { mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { execFileSync } from 'node:child_process'
import { source, prepare, publish } from './archive.ts'

test('latest verified video, unique stills, separate drafts and local history', async (t) => {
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
    writeFileSync(join(dir, 'run.json'), JSON.stringify({ video_verified_at: date }))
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
  assert.throws(() => make('Doprava a dotácie!'))
  assert.throws(() => prepare('a', '../bad.png', 'Druhý', root))
  const first = make('Vlaky za polovicu.')
  assert.throws(() => make('VLAKY za polovicu!'))
  const history = join(first.dir, 'history.json')
  let count = 0
  const mock = () => ({
    publish: async (file: string, url: string, key: string) => {
      assert.equal(file, join(first.dir, 'post.json'))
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
  const second = prepare('a', 'shots/b.png', 'Odkiaľ príde voda?', root)
  assert.notEqual(first.dir, second.dir)
  assert.equal(source('a', root).history.length, 2)
  assert.equal(source('a', root).images[0].image, 'shots/b.png')
  assert.equal(readFileSync(join(first.dir, 'caption.txt'), 'utf8'), 'Vlaky za polovicu.')
})
