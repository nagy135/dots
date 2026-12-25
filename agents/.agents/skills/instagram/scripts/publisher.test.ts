import test, { after } from 'node:test'
import assert from 'node:assert/strict'
import { hash } from 'node:crypto'
import { mkdtempSync, writeFileSync, readFileSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { client, draft } from './publisher.ts'

const url = 'https://media.example/test.jpg'
const fixture = mkdtempSync(join(tmpdir(), 'instagram-test-'))
after(() => rmSync(fixture, { recursive: true, force: true }))
const file = join(fixture, 'test-post.json')
const draftImage = join(fixture, 'test.jpg')
// These tests check the JPEG signature and content digest without sending a real photo.
const bytes = Buffer.from([0xff, 0xd8, 0xff, 0xd9])
writeFileSync(draftImage, bytes)
writeFileSync(
  file,
  JSON.stringify({
    username: 'rapove_novinky',
    caption: 'test',
    image: 'test.jpg',
    sha256: hash('sha256', bytes),
  }),
)
const approved = hash('sha256', JSON.stringify(draft(file)))
function mock(user = 'rapove_novinky', altered = false) {
  const calls: string[] = []
  const api = client('mock', 'v1.0', async (input, init) => {
    const path = new URL(String(input)).pathname
    calls.push(path)
    if (String(input) === url) {
      assert.equal(init?.headers, undefined)
      return new Response(altered ? 'wrong' : readFileSync(draftImage))
    }
    assert.deepEqual(init?.headers, { Authorization: 'Bearer mock' })
    switch (path) {
      case '/v1.0/17841411584586429':
        return Response.json({ id: '17841411584586429', username: user })
      case '/v1.0/17841411584586429/media':
        assert.equal((init?.body as URLSearchParams).get('caption'), 'test')
        return Response.json({ id: '456' })
      case '/v1.0/456':
        return Response.json({ status_code: 'FINISHED' })
      case '/v1.0/17841411584586429/media_publish':
        return Response.json({ id: '789' })
      case '/v1.0/789':
        return Response.json({ permalink: 'https://example.com/p/test' })
      default:
        throw Error('Unexpected request')
    }
  })
  return { api, calls }
}

test('no requests for unreviewed content', async () => {
  const { api, calls } = mock()
  await assert.rejects(api.publish(file, url, 'stale'), /Review/)
  assert.equal(calls.length, 0)
})
test('wrong Instagram account blocks upload', async () => {
  const { api, calls } = mock('another_account')
  await assert.rejects(api.publish(file, url, approved), /different account/)
  assert.deepEqual(calls, ['/v1.0/17841411584586429'])
})
test('changed hosted file blocks upload', async () => {
  const { api, calls } = mock(undefined, true)
  await assert.rejects(api.publish(file, url, approved), /differs/)
  assert.equal(calls.length, 2)
})
test('publish once and retrieve permalink', async () => {
  const { api, calls } = mock()
  const publishedDir = mkdtempSync(join(fixture, 'published-'))
  const publishedFile = join(publishedDir, 'post.json')
  writeFileSync(
    publishedFile,
    JSON.stringify({ ...JSON.parse(readFileSync(file, 'utf8')), image: draftImage }),
  )
  const send = () => api.publish(publishedFile, url, approved)
  assert.equal((await send()).media, '789')
  await assert.rejects(send(), /Receipt already exists/)
  assert.equal(calls.filter((p) => p.endsWith('/media_publish')).length, 1)
})
test('relay receives only the approved JPEG with a supported one-hour lifetime', async () => {
  const api = client('mock', 'v1.0', async (input, init) => {
    if (String(input).startsWith('https://graph.facebook.com/'))
      return Response.json({ id: '17841411584586429', username: 'rapove_novinky' })
    assert.equal(String(input), 'https://nixpi.tail6650cb.ts.net:8445/upload')
    assert.equal(init?.headers, undefined)
    const form = init?.body as FormData
    assert.deepEqual([...form.keys()], ['file', 'expires_in'])
    assert.equal(form.get('expires_in'), '3600')
    const jpeg = form.get('file') as File
    assert.equal(jpeg.type, 'image/jpeg')
    assert.deepEqual(Buffer.from(await jpeg.arrayBuffer()), readFileSync(draftImage))
    return new Response('mock rejection', { status: 400 })
  })
  await assert.rejects(api.publish(file, 'relay', approved), /Relay upload failed: HTTP 400/)
})
