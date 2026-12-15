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
- The GitHub Action renders separate 1200×627 JPG assets with Pillow, commits those images, and uses immutable public `raw.githubusercontent.com` URLs.
- At 16:00 Asia/Tehran each Monday, the publisher validates the Buffer account and LinkedIn channel, checks existing scheduled posts to prevent duplicates, creates two custom-time posts for Wednesday and Friday at 11:00 Asia/Tehran, reads each post back, and records the post IDs and scheduled times.
- The weekly review Action reads Buffer's available LinkedIn metrics and writes `social/weekly_report.json`. Missing metrics are recorded as unavailable, not zero.
- No paid Buffer feature or paid media host is used. Buffer's Free API quota is more than sufficient for two posts per week and one weekly review.

## Manual test

Use **Actions → Buffer LinkedIn Publisher → Run workflow** and leave `dry_run=true` to validate the API key, account, channel, queue and public image URLs without scheduling posts. Scheduled runs publish only after the account secret is configured and the queue contains two validated posts.

The publisher never logs the API key. A draft, generated image or successful dry run is not counted as a scheduled/published post; only a Buffer post ID and read-back status count.
