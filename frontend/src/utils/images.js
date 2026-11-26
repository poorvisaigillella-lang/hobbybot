/** Route poster/cover URLs through HobbyBot's image cache (/api/image), which downloads each image once
 * and serves it locally. Unknown hosts and local URLs are returned unchanged. */
const CACHED_HOSTS = [
  'upload.wikimedia.org', 'thumb.wikimedia.org', 'static.tvmaze.com', 'covers.openlibrary.org', 'mzstatic.com',
  'media.kitsu.app', 'media.kitsu.io', 'steamstatic.com', 'image.tmdb.org',
]

export function imageSrc(url) {
  if (!url || !url.startsWith('https://')) return url
  const host = new URL(url).hostname
  return CACHED_HOSTS.some((h) => host === h || host.endsWith(`.${h}`) || host.endsWith(h)) ? `/api/image?u=${encodeURIComponent(url)}` : url
}
