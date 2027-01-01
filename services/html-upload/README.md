# Temporary guest uploads

Send one standalone UTF-8 HTML file to the HTTPS endpoint. Embed local assets.
Use the supplied password at the prompt. Keep it out of the page and the URL.

```bash
read -rs -p 'Upload password: ' password
printf '\n'
printf 'Authorization: Bearer %s\n' "$password" | curl --fail-with-body --silent --show-error \
  --header @- --header 'Content-Type: text/html' --data-binary @index.html \
  https://html.infiniter.tech/api/upload
unset password
```

A successful POST returns HTTP 201 and a JSON object with a public `url`.
Every upload creates a fresh link. There is no update or delete API.
The server accepts up to 10 MiB per file, 100 pages and 250 MiB in total.
Guest pages allow scripts in a browser sandbox. Use self-contained pages
that do not need cookies, local storage, form submissions or a backend.

Run `python3 -m unittest -v` in this directory. The Hetzner configuration in
`nagy135/nix-hosts` pins upload.py by commit and hash. It supplies the
password as a systemd credential, configures the deadline and serves the
published files independently of the upload process. Run one synchronous
Gunicorn worker so the quota check stays serialized.
