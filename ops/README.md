# Server deployment

The homepage is served by Caddy at `/srv/icexiv.top/www`. Release manifests live in its `downloads/` subdirectory and are excluded from website rsync deletion.

Use two independent Ed25519 keys, both authorized on the `deploy` account:

- Homepage key: `restrict,command="/usr/bin/rrsync -wo /srv/icexiv.top/www"`. Its CI rsync destination is `deploy@82.156.196.54:./`.
- Eorzea key: `restrict,command="/usr/local/libexec/eorzea-download-publish"`. The forced command permits rsync only inside `downloads/`, validates the TOS-only JSON and promotes it with an atomic rename using `publish-manifest eorzea.json.<run-id>.tmp`.

Install `eorzea-download-publish.py` as a root-owned executable at that path, and maintain the Caddyfile separately on the origin. Use `icexiv.caddy` only as a reference when merging changes into the live site block. Both repositories use their own `DEPLOY_SSH_KEY` and a verified `DEPLOY_KNOWN_HOSTS` secret. Do not commit private keys. Market's authorization and keys are independent and must remain unchanged.

The ICP license matches Market's configured license. The police filing number and icon come from the user's official filing; the homepage and Market both display them on the domestic build only.

The origin proxies only `/_analytics/tracker.js` and `/_analytics/events` to the Analytics collector. The example assumes direct client connections and the sample loopback listener. Preserve the original Host and Origin, the origin’s trusted proxy settings and access logs. Keep management endpoints and secrets private. Unknown analytics routes must never fall back to static files.

Enable the proxy before deploying the static site. CI rejects a domestic artifact containing `_analytics/`. The next rsync with `--delete` removes the obsolete tracker from the web root. Website releases do not install Caddy configuration or change Analytics. To count project pages separately, include `/projects/market.html`, `/projects/db.html`, `/projects/craft.html` and `/projects/eorzea.html` alongside `/` in the home site's Analytics paths. Unlisted paths count as `/_other`.
