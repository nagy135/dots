import { execFileSync } from 'node:child_process'
import { hash } from 'node:crypto'
import { readFileSync, writeFileSync, existsSync } from 'node:fs'
import { resolve, dirname, basename } from 'node:path'
import { setTimeout as delay } from 'node:timers/promises'

const username = 'rapove_novinky'
const accountId = '17841411584586429'
function keychainToken() {
  return execFileSync('/usr/bin/security', ['find-generic-password', '-s', 'Rapove Novinky Publisher',
    '-a', username, '-w'], {encoding:'utf8'}).trim()
}

export function draft(file: string) {
  const post = JSON.parse(readFileSync(file, 'utf8'))
  if (post.username !== username || typeof post.caption !== 'string')
    throw Error('Wrong account or missing caption')
  const bytes = readFileSync(resolve(dirname(file), post.image))
  if (hash('sha256', bytes) !== post.sha256 || bytes.readUInt16BE() !== 0xffd8)
    throw Error('JPEG does not match the reviewed draft')
  return { username, caption: post.caption as string, sha256: post.sha256 as string }
}

async function relay(file: string, sha256: string, request: typeof fetch) {
  const post = JSON.parse(readFileSync(file, 'utf8'))
  const bytes = readFileSync(resolve(dirname(file), post.image))
  if (hash('sha256', bytes) !== sha256) throw Error('Draft changed')
  const form = new FormData()
  form.append('file', new Blob([bytes], {type:'image/jpeg'}), basename(post.image))
  form.append('expires_in', '3600')
  const response = await request('https://nixpi.tail6650cb.ts.net:8445/upload', {
    method:'POST', body:form, redirect:'error', signal:AbortSignal.timeout(60000)
  })
  if (response.status !== 201) throw Error('Relay upload failed: HTTP ' + response.status)
  const data = await response.json()
  const url = new URL(data.url)
  if (url.origin !== 'https://relay.infiniter.tech' || !/[0-9a-f-]{36}/i.test(url.pathname) ||
      data.size !== bytes.length) throw Error('Unexpected relay response')
  console.log({url:url.href, expires:data.expires_at})
  url.searchParams.set('download', '1')
  return url.href
}

export function client(token: string, version: string, request = fetch) {
  if (!token || !/^v\d+\.\d+$/.test(version)) throw Error('Missing token or invalid graph version')
  async function graph(path: string, fields?: Record<string, string>) {
    const response = await request('https://graph.facebook.com/' + version + '/' + path, {
      method: fields ? 'POST' : 'GET', redirect: 'error', signal: AbortSignal.timeout(30000),
      headers: { Authorization: 'Bearer ' + token },
      body: fields ? new URLSearchParams(fields) : undefined
    })
    const data = await response.json()
    if (!response.ok || data.error) throw Error('Instagram request failed: HTTP ' + response.status +
      ', code ' + (data.error?.code ?? 'unknown'))
    return data
  }
  function id(value: unknown): string {
    if (typeof value !== 'string' || !/^\d+$/.test(value)) throw Error('Missing Instagram ID')
    return value
  }
  async function check() {
    const me = await graph(accountId + '?fields=id,username')
    if (me.username !== username || me.id !== accountId) throw Error('Token belongs to a different account')
    return id(me.id)
  }
  async function publish(file: string, imageUrl: string, approval: string) {
    const post = draft(file)
    const fingerprint = hash('sha256', JSON.stringify(post))
    if (approval !== fingerprint) throw Error('Review the exact account, caption and photo first')
    const receipt = resolve(dirname(file), fingerprint + '.receipt.json')
    if (existsSync(receipt)) throw Error('Receipt already exists. Verify before retrying.')
    const user = await check()
    const url = new URL(imageUrl === 'relay' ? await relay(file, post.sha256, request) : imageUrl)
    if (url.protocol !== 'https:' || url.username || url.password) throw Error('Use an HTTPS image URL')
    const hosted = await request(url, {redirect:'error', signal:AbortSignal.timeout(20000)})
    if (!hosted.ok || hash('sha256', new Uint8Array(await hosted.arrayBuffer())) !== post.sha256)
      throw Error('Hosted image differs from the draft')
    const container = id((await graph(user + '/media', {image_url:url.href,caption:post.caption})).id)
    for (let attempt = 0; attempt < 12; attempt++) {
      const status = (await graph(container + '?fields=status_code')).status_code
      if (status === 'FINISHED') {
        if (await check() !== user) throw Error('Account changed')
        // A timeout after submission can still mean success. Block blind retries.
        writeFileSync(receipt, JSON.stringify({user,container}), {flag:'wx',mode:0o600})
        const media = id((await graph(user + '/media_publish', {creation_id:container})).id)
        writeFileSync(receipt, JSON.stringify({user,container,media}))
        return {username, media, permalink:(await graph(media + '?fields=permalink')).permalink}
      }
      if (status !== 'IN_PROGRESS') throw Error('Container is not ready: ' + status)
      await delay(5000)
    }
    throw Error('Processing timed out before publishing')
  }
  return {check,publish}
}

export function macClient() {
  return client(keychainToken(), 'v27.0')
}

if (import.meta.main) {
  const [action,file,url,approval] = process.argv.slice(2)
  if (action === 'draft') {
    const bytes = readFileSync(url)
    const caption = readFileSync(0,'utf8')
    if (bytes.readUInt16BE() !== 0xffd8) throw Error('Expected JPEG')
    writeFileSync(file, JSON.stringify({username, image:resolve(url), caption, sha256:hash('sha256', bytes)}, null, 2), {flag:'wx',mode:0o600})
  }
  if (action === 'preview' || action === 'draft') {
    const post = draft(file)
    console.log({...post, fingerprint:hash('sha256',JSON.stringify(post))})
  } else {
    const api = macClient()
    if (action === 'check') console.log({username, user:await api.check()})
    else if (action === 'publish') console.log(await api.publish(file,url,approval))
    else throw Error('Expected preview, check or publish')
  }
}
