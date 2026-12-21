---
name: file-relay
description: "Upload files privately over Tailscale and return public download links. Use when the user asks to use the file relay, upload a file for sharing, or get a temporary public download link for a local artifact."
---

# File Relay

Upload the requested file to `https://nixpi.tail6650cb.ts.net:8445/upload` and return
the actual download URL from the response.

When delivering a file for download, upload it to the relay and return a verified public HTTPS link that works outside the workspace, never a local file path.

## Service contract

- Only devices signed into the authorized Tailscale account can upload. Use
  the private HTTPS origin above. Never fall back to a public upload endpoint.
  Recipients only need the returned public link on `https://relay.infiniter.tech`.
- Exactly one multipart field named `file` per request, with an optional
  `expires_in` field specifying retention in seconds.
- Maximum file size: **200,000,000 bytes** (200 MB), inclusive.
- Successful upload: HTTP **201**, with JSON fields `url`, `filename`, `size`,
  `uploaded_at`, and `expires_at`. The `Location` header also contains the URL.
- Links download the original file as an attachment and expire **1 hour after
  upload** by default. Custom retention is supported up to **1 month**.
  Downloads do not extend expiry. Anyone with the URL can download.
- No public file listing or deletion API. Unknown or expired URLs return 404.

## Upload

An explicit request to upload or share the specified file is authorization to
publish it here; proceed without asking for the same confirmation again. Upload
only the requested files. Merely creating an artifact does not imply a request
to publish it. If a different sharing destination was requested, use that one.

Resolve the file on the machine where it exists and check that it is a readable
regular file within the size limit. Do not print its contents to inspect size.
Run the upload there with Tailscale connected. No SSH or password is needed.

```sh
curl --fail-with-body --silent --show-error \
  --connect-timeout 15 --max-time 1800 \
  --form 'file=@"/absolute/path/test.txt"' \
  https://nixpi.tail6650cb.ts.net:8445/upload
```

Substitute the real file path and quote it correctly for both the shell and
curl's multipart syntax. Preserve the original filename. For multiple requested
files, issue separate uploads and return a link for each; do not silently zip,
split, or transform them.

When the user asks to relay a file for a specific duration, interpret that as
the requested retention and pass it in seconds using `expires_in`. For example,
one day is:

```sh
curl -F 'file=@example.pdf' -F 'expires_in=86400' \
  https://nixpi.tail6650cb.ts.net:8445/upload
```

Do not suggest custom retention or ask about it unprompted. If no duration is
requested, omit `expires_in` to use the one-hour default. If the requested
duration exceeds one month, explain the limit instead of silently shortening it.

Check the exit status and parse the JSON response. Confirm the `url` is an HTTPS UUID link on `relay.infiniter.tech` and
that `size` matches the local file size. Keep the returned URL; do not invent a
UUID or construct a supposed successful link after an error. A HEAD request can
verify the download without transferring the whole file:

```sh
curl --fail --silent --show-error --head --max-time 30 'RETURNED_URL'
```

Return a clickable download link labeled with the filename, plus the expiry
from `expires_at` (or use the requested retention or one-hour default). If verification
fails after a successful upload, retain the returned URL and explain that the
upload succeeded but the download check failed; do not upload another copy.

## Errors

- **400:** Correct the multipart request; send exactly one `file` field and
  check any supplied `expires_in` value.
- **403:** Check the active Tailscale account and device access.
- **507:** Storage is full or unavailable. Wait for old links to expire.
- **413:** Report the size limit. Do not retry the unchanged file.
- **503 from the relay's upload handler:** It accepts at most four concurrent
  uploads. Honor `Retry-After`, retry at most twice, then report it as busy.
- **Connection loss or timeout after sending data:** Completion is uncertain.
  Do not blindly retry a POST, which may create duplicate files.
- **DNS or TLS failure:** Use the hostname with normal certificate verification.
  Check Tailscale connectivity and MagicDNS for the private upload host.
  Do not reuse an IP from an earlier session or disable TLS verification.

Keep this workflow focused on file sharing. Restarting containers, changing DNS,
or editing deployment configuration requires a deployment/troubleshooting task.
