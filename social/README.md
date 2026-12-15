# LinkedIn publishing through Buffer Free

This repository can publish two original image posts per week to a connected **personal LinkedIn profile** through Buffer's current GraphQL API. It does not depend on Metricool's paid LinkedIn publishing tier.

## One-time setup by the account owner

1. Create a Buffer account on the Free plan: https://buffer.com/
2. Connect the personal LinkedIn profile (not a LinkedIn Group) in Buffer.
3. In Buffer, open **Settings → API** and create a personal API key.
4. In this GitHub repository, open **Settings → Secrets and variables → Actions → New repository secret**. Add the secret named `BUFFER_API_KEY` and paste the key there. Never paste the key into chat, a file, an issue, or a workflow log.
5. If the Buffer account has more than one LinkedIn channel, add a repository Actions variable named `BUFFER_LINKEDIN_CHANNEL_ID` with the exact channel ID. With exactly one LinkedIn profile, the workflow discovers it automatically.

The secret is only read by GitHub-hosted Actions. It is not stored in this repository. The public image files contain marketing graphics only, not account credentials or personal documents.

## How it works

- The ChatGPT Afternoon workflow creates exactly two distinct English posts on Mondays and writes them to `social/content_queue.json`.
- At 16:00 Asia/Tehran each Monday, the publisher Action creates two separate 1200×627 JPG assets with Pillow, commits them to this public repository, and uses immutable public `raw.githubusercontent.com` URLs.
- The Action validates the Buffer personal API key and connected LinkedIn profile, checks existing posts to prevent duplicates, creates two custom-time posts for Wednesday and Friday at 11:00 Asia/Tehran, reads each post back, and records the post IDs and scheduled times.
- A dry-run can be started under **Actions → Buffer LinkedIn Publisher → Run workflow** with `dry_run=true`. It validates the API connection, queue and public image URLs without scheduling posts.
- Weekly analytics remain with the connected Metricool LinkedIn integration. Buffer's current support matrix distinguishes personal LinkedIn profiles from LinkedIn Pages; do not assume profile analytics are available through Buffer. Missing Metricool metrics must be reported as unavailable, not zero.

## Cost and safety

Buffer Free currently supports up to three connected channels and ten scheduled posts per channel, and includes API access. Two posts per week use a small fraction of that allowance. The GitHub workflow uses no paid model, paid media host or paid Metricool publishing feature.

Never expose `BUFFER_API_KEY`. Never include personal contact information, country, private resume content or credentials in the public content queue. A queue entry or successful dry run is not a scheduled post; only a Buffer post ID and read-back status count.
