import { execFileSync } from 'node:child_process'
import { hash } from 'node:crypto'
import { readFileSync, writeFileSync, existsSync } from 'node:fs'
import { resolve, dirname, basename } from 'node:path'
import { setTimeout as delay } from 'node:timers/promises'
import { rapove, gFunk, type Channel } from './channels.ts'

function keychainToken({ service, username }: Channel) {
  return execFileSync('/usr/bin/security', ['find-generic-password', '-s', service,
    '-a', username, '-w'], {encoding:'utf8'}).trim()
}

export function draft(file: string, { username }: Channel = rapove) {
  const post = JSON.parse(readFileSync(file, 'utf8'))
  if (post.username !== username || typeof post.caption !== 'string')
    throw Error('Wrong account or missing caption')
  const reel = post.video !== undefined
  if (reel === (post.image !== undefined)) throw Error('Expected one image or video')
  const bytes = readFileSync(resolve(dirname(file), reel ? post.video : post.image))
  const valid = reel ? bytes.toString('ascii', 4, 8) === 'ftyp' : bytes.readUInt16BE() === 0xffd8
  if (!valid || hash('sha256', bytes) !== post.sha256)
    throw Error('Media does not match the reviewed draft')
  if (reel && bytes.length > 200_000_000) throw Error('Video exceeds the relay limit')
  // Preserve fingerprints of existing JPEG drafts.
  return { username, caption: post.caption as string, sha256: post.sha256 as string,
    ...(reel ? {media_type:'REELS', share_to_feed:'false'} : {}) }
}

async function relay(file: string, sha256: string, request: typeof fetch) {
  const post = JSON.parse(readFileSync(file, 'utf8'))
  const media = post.video ?? post.image
  const bytes = readFileSync(resolve(dirname(file), media))
  if (hash('sha256', bytes) !== sha256) throw Error('Draft changed')
  const form = new FormData()
  form.append('file', new Blob([bytes], {type:post.video ? 'video/mp4' : 'image/jpeg'}), basename(media))
  form.append('expires_in', '3600')
  const response = await request('https://nixpi.tail6650cb.ts.net:8445/upload', {
    method:'POST', body:form, redirect:'error', signal:AbortSignal.timeout(120000)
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

export function client(token: string, version: string, request = fetch, channel: Channel = rapove) {
  const { username, accountId } = channel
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
  async function publish(file: string, mediaUrl: string, approval: string) {
    const post = draft(file, channel)
    const fingerprint = hash('sha256', JSON.stringify(post))
    if (approval !== fingerprint) throw Error('Review the exact account, caption and media first')
    const receipt = resolve(dirname(file), fingerprint + '.receipt.json')
    if (existsSync(receipt)) throw Error('Receipt already exists. Verify before retrying.')
    const user = await check()
    const url = new URL(mediaUrl === 'relay' ? await relay(file, post.sha256, request) : mediaUrl)
    if (url.protocol !== 'https:' || url.username || url.password) throw Error('Use an HTTPS media URL')
    const hosted = await request(url, {redirect:'error', signal:AbortSignal.timeout(120000)})
    if (!hosted.ok || hash('sha256', new Uint8Array(await hosted.arrayBuffer())) !== post.sha256)
      throw Error('Hosted media differs from the draft')
    const fields: Record<string, string> = {caption:post.caption}
    if (post.media_type) {
      fields.media_type = post.media_type
      fields.video_url = url.href
      fields.share_to_feed = post.share_to_feed!
    } else fields.image_url = url.href
    const container = id((await graph(user + '/media', fields)).id)
    for (let attempt = 0; attempt < (post.media_type ? 60 : 12); attempt++) {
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
  async function verify(file: string) {
    const post = draft(file, channel)
    const fingerprint = hash('sha256', JSON.stringify(post))
    const path = resolve(dirname(file), fingerprint + '.receipt.json')
    const receipt = JSON.parse(readFileSync(path, 'utf8'))
    if (receipt.user !== accountId) throw Error('Wrong account in receipt')
    const media = id(receipt.media)
    await check()
    const live = await graph(media + '?fields=id,username,caption,permalink')
    if (live.id !== media || live.username !== username || live.caption !== post.caption || !live.permalink)
      throw Error('Verify the live media manually. Do not retry publication.')
    return { username, media, permalink: live.permalink }
  }
  return {check,publish,verify}
}

export function macClient(channel: Channel = rapove) {
  return client(keychainToken(channel), 'v27.0', fetch, channel)
}

if (import.meta.main) {
  const args = process.argv.slice(2)
  const channel = args[0] === '--g-funk-news' ? gFunk : rapove
  if (channel === gFunk) args.shift()
  const { username } = channel
  const [action,file,url,approval] = args
  if (action === 'draft') {
    const bytes = readFileSync(url)
    const caption = readFileSync(0,'utf8')
    if (bytes.readUInt16BE() !== 0xffd8) throw Error('Expected JPEG')
    writeFileSync(file, JSON.stringify({username, image:resolve(url), caption, sha256:hash('sha256', bytes)}, null, 2), {flag:'wx',mode:0o600})
  }
  if (action === 'preview' || action === 'draft') {
    const post = draft(file, channel)
    console.log({...post, fingerprint:hash('sha256',JSON.stringify(post))})
  } else {
    const api = macClient(channel)
    if (action === 'check') console.log({username, user:await api.check()})
    else if (action === 'verify') console.log(await api.verify(file))
    else if (action === 'publish') console.log(await api.publish(file,url,approval))
    else throw Error('Expected preview, check, publish or verify')
  }
}
