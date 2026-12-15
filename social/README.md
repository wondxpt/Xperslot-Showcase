# LinkedIn content and image pipeline

This public repository hosts two original 1200×627 JPG assets for each weekly LinkedIn content batch. Publishing remains with the already connected Metricool personal-profile integration in ChatGPT; no Buffer account, API key or paid media host is required.

## Weekly process

1. The ChatGPT Afternoon task creates exactly two truthful English LinkedIn posts and two image-card briefs on Monday. It writes them to `social/content_queue.json` using the latest GitHub blob SHA and reads the file back.
2. A GitHub Actions push trigger (and a Monday 16:00 Asia/Tehran backup schedule) runs `social/render_linkedin_assets.py`. Pillow creates two separate 1200×627 JPG files and adds stable raw.githubusercontent.com URLs to the queue.
3. The workflow commits the images, fetches both public URLs and verifies their JPEG content before setting queue status to `assets_verified`.
4. The ChatGPT Evening task reads the verified queue and schedules both posts through Metricool brand 8013727, using the public image URLs, LinkedIn provider, and `autoPublish=true`. It reads Metricool's schedule back and records the post IDs.
5. The Weekly LinkedIn–Metricool Review task checks actual publication status and available analytics. Missing metrics are unavailable, not zero.

## Safety and evidence

- The image builder only creates/hosts image files; it never publishes.
- The Metricool scheduler refuses to create text-only posts when an image is missing or its public URL is not verified.
- A queue entry or successful image build is not a scheduled post. Only a Metricool post ID and read-back status prove scheduling.
- A scheduled post is not published. Only a later published state and public LinkedIn URL prove publication.
- The public queue must contain only post copy intended for public LinkedIn publication. Never include API keys, personal contact data, location, resumes or private email content.
