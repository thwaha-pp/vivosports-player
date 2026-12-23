import {directory, node, state, trusted} from './common.js';

const id = new URL(location.href).searchParams.get('id') || '';
const stage = node('stage'), media = node('media'), bar = node('top'), select = node('sources');
let shakaReady, current, row, version = 0, active = 0, idleTimer, stall, timer, lastRead = 0;
let cleanup = Promise.resolve();

function library() {
  if (!shakaReady) shakaReady = new Promise((resolve, reject) => {
    const tag = document.createElement('script');
    tag.src = 'https://cdn.jsdelivr.net/npm/shaka-player@5.2.4/dist/shaka-player.ui.min.js';
    tag.onload = () => resolve(window.shaka);
    tag.onerror = () => { shakaReady = null; reject(Error('No player')); };
    document.head.appendChild(tag);
  });
  return shakaReady;
}

function notice(text, retry = false, pending = false) {
  node('overlay').hidden = false;
  node('message').textContent = text;
  node('loader').hidden = !pending;
  node('retry').hidden = !retry;
}
function stop() {
  version++;
  clearTimeout(stall);
  stage.append(node('brand'), bar);
  const old = current;
  if (old) cleanup = old.destroy().catch(() => {});
  current = null;
  media.replaceChildren();
  node('brand').hidden = bar.hidden = true;
}
function wake() {
  bar.classList.remove('idle');
  clearTimeout(idleTimer);
  idleTimer = setTimeout(() => bar.classList.add('idle'), 3800);
}
for (const event of ['pointermove','pointerdown','touchstart','keydown']) stage.addEventListener(event, wake);
function expire() {
  clearTimeout(timer);
  if (!row?.ends) return;
  const left = Date.parse(row.ends) - Date.now();
  if (left <= 0) { stop(); notice('This event has ended.'); }
  else timer = setTimeout(expire, Math.min(left, 2147483647));
}

async function play(index, attempts = 0) {
  stop();
  const run = version;
  if (!row || state(row) !== 'available') return reload(true);
  const entries = row.sources;
  active = index;
  const entry = entries[index];
  let switching = false;
  const fail = () => {
    if (run !== version || switching) return;
    switching = true;
    if (attempts + 1 < entries.length) return play((index + 1) % entries.length, attempts + 1);
    stop();
    notice('This feed is unavailable. Try again or check whether it airs in your region.', true);
  };
  try {
    if (!trusted(entry)) throw Error('Invalid source');
    if (entry.type === 'youtube') {
      const frame = document.createElement('iframe');
      frame.title = row.name;
      frame.allow = 'autoplay; fullscreen; encrypted-media; picture-in-picture';
      frame.allowFullscreen = true;
      frame.referrerPolicy = 'strict-origin-when-cross-origin';
      frame.src = entry.url + '?playsinline=1&rel=0';
      media.append(frame);
      node('overlay').hidden = true;
      return;
    }
    notice(attempts ? 'Switching to an alternate feed…' : 'Opening ' + row.name + '…', false, true);
    stall = setTimeout(fail, 42000);
    const [shaka] = await Promise.all([library(), cleanup]);
    if (run !== version) return;
    shaka.polyfill.installAll();
    if (!shaka.Player.isBrowserSupported()) throw Error('Unsupported browser');
    const container = document.createElement('div');
    container.id = 'container';
    const video = document.createElement('video');
    video.playsInline = true;
    video.muted = true;
    video.autoplay = true;
    video.setAttribute('aria-label',row.name);
    container.append(video);
    media.append(container);
    const player = current = new shaka.Player();
    player.addEventListener('error', e => {
      if (e.detail.severity === shaka.util.Error.Severity.CRITICAL) fail();
    });
    await player.attach(video);
    if (run !== version) return;
    const ui = new shaka.ui.Overlay(player, container, video);
    current = ui;
    ui.configure({
      controlPanelElements:['play_pause','mute','volume','time_and_duration','spacer','fullscreen','overflow_menu'],
      overflowMenuButtons:['quality','language','captions','playback_rate','picture_in_picture'],
      seekBarColors:{base:'rgba(255,255,255,.33)',buffered:'rgba(255,255,255,.65)',played:'#5ff3ce'}
    });
    player.configure({
      abr:{enabled:true,defaultBandwidthEstimate:1000000,useNetworkInformation:false},
      streaming:{bufferingGoal:12,rebufferingGoal:2,bufferBehind:20,stallEnabled:true,
        retryParameters:{maxAttempts:3,baseDelay:700,timeout:10000}},
      manifest:{retryParameters:{maxAttempts:3,baseDelay:500,timeout:10000}}
    });
    const types = {dash:'application/dash+xml',hls:'application/x-mpegURL'};
    await player.load(entry.url, null, types[entry.type]);
    if (run !== version) return;
    clearTimeout(stall);
    node('overlay').hidden = true;
    node('signal').textContent = player.isLive() ? 'LIVE' : entry.type.toUpperCase();
    node('channel').textContent = row.name;
    select.replaceChildren(...entries.map((source, i) => new Option(source.label, String(i))));
    select.value = String(index);
    select.hidden = entries.length < 2;
    container.append(node('brand'),bar);
    node('brand').hidden = bar.hidden = false;
    wake();
    video.addEventListener('waiting', () => {
      if (version !== run) return;
      clearTimeout(stall);
      stall = setTimeout(fail, 30000);
    });
    video.addEventListener('playing', () => { if (run === version) clearTimeout(stall); });
    await video.play().catch(() => {});
  } catch { fail(); }
}

async function reload(force = false) {
  if (!/^[0-9]{1,32}$/.test(id)) { notice('Choose a numeric channel ID in the VivoSports directory.'); return; }
  const serial = ++lastRead;
  try {
    const found = (await directory()).find(c => c.id === id);
    if (lastRead !== serial) return;
    if (!found) {
      stop();
      row = null;
      notice('Channel ' + id + ' is unavailable.',true);
      return;
    }
    if (!force && JSON.stringify(row) === JSON.stringify(found)) return;
    const previous = row?.sources[active]?.url;
    row = found;
    document.title = row.name + ' | VivoSports';
    expire();
    const status = state(row);
    if (status === 'ended') return;
    if (status !== 'available') {
      stop();
      notice(status === 'upcoming' ? 'Starts ' + new Date(row.starts).toLocaleString() : 'Waiting for the next update.',true);
      return;
    }
    const keep = row.sources.findIndex(s => s.url === previous);
    await play(force || keep < 0 ? 0 : keep);
  } catch {
    if (serial === lastRead && (!row || force)) notice('Could not update the channel list.', true);
  }
}

node('retry').onclick = () => reload(true);
select.onchange = () => play(Number(select.value));
reload();
setInterval(() => reload(), 60000);
document.addEventListener('visibilitychange', () => { if (!document.hidden) {expire();reload();} });
