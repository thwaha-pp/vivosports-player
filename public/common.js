export const wrapper = 'https://ehdbsduvsddhbhbsd.blogspot.com/';
export function addresses(id, base = location.href) {
  if (!/^[0-9]{1,32}$/.test(id)) throw Error('Invalid channel ID');
  const url = new URL('player.html', base);
  url.searchParams.set('id', id);
  const blog = new URL(wrapper);
  blog.searchParams.set('vivo', url.href);
  return {player: url.href, blog: blog.href};
}
export const node = id => document.getElementById(id);
export function state(row, now = Date.now()) {
  if (row.ends && Date.parse(row.ends) <= now) return 'ended';
  if (row.starts && Date.parse(row.starts) > now) return 'upcoming';
  if (!row.sources.length) return 'waiting';
  return 'available';
}
export async function directory() {
  const url = new URL('./data/channels.json', import.meta.url);
  url.searchParams.set('t', Math.floor(Date.now() / 60000));
  const response = await fetch(url, {cache:'no-store', signal:AbortSignal.timeout(12000)});
  if (!response.ok) throw Error('Directory unavailable');
  const data = await response.json();
  if (!Array.isArray(data.channels)) throw Error('Invalid directory');
  return data.channels;
}
export function trusted(s) {
  const url = new URL(s.url);
  if (url.protocol !== 'https:' || url.username || url.password || url.search || url.hash || url.port) return false;
  if (s.type === 'youtube') return url.hostname === 'www.youtube-nocookie.com' && /^\/embed\/[a-zA-Z0-9_-]{11}$/.test(url.pathname);
  return ['hls', 'dash'].includes(s.type);
}
