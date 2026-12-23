import {addresses, directory, node, state, trusted} from './common.js';
const requested = new URL(location.href).searchParams.get('id');
if (requested) location.replace(addresses(/^[0-9]{1,32}$/.test(requested) ? requested : '0').player);
let selected = location.hash.slice(1), rows = [], embed, toastTimer;

function display(tag, text, cls = '') {
  const el = document.createElement(tag);
  el.textContent = text;
  el.className = cls;
  return el;
}
function toast(text) {
  clearTimeout(toastTimer);
  node('toast').textContent = text;
  node('toast').hidden = false;
  toastTimer = setTimeout(() => node('toast').hidden = true, 2500);
}
const extra = r => r.group === 'Player tests' || (r.sources.length > 0 && r.sources.every(s => s.type === 'youtube'));
function render() {
  const search = node('search').value.toLowerCase().trim();
  const filtered = rows.filter(r => (node('extras').checked || !extra(r)) &&
    [r.name,r.group,r.id].join(' ').toLowerCase().includes(search));
  const target = node('choices');
  target.replaceChildren();
  const groups = [...new Set(filtered.map(r => r.group))];
  groups.sort((a,b) => Number(a === 'Player tests') - Number(b === 'Player tests'));
  for (const group of groups) {
    target.append(display('h3',group));
    for (const row of filtered.filter(r => r.group === group)) {
      const b = display('button','', 'channel');
      b.setAttribute('aria-pressed', String(selected === row.id));
      b.dataset.id = row.id;
      const badge = state(row) === 'available'
        ? row.sources.map(s => s.type === 'youtube' ? 'YouTube' : s.type.toUpperCase()).join(' / ')
        : state(row);
      b.append(display('span',row.id,'id'),display('b',row.name),display('span',badge,'type'));
      b.onclick = () => {
        choose(row);
        document.querySelector('.preview').scrollIntoView({block:'nearest'});
      };
      target.append(b);
    }
  }
  if (!filtered.length) target.append(display('p','No matching channels.'));
}
function choose(row) {
  selected = row.id;
  history.replaceState(null, '', '#' + selected);
  for (const button of document.querySelectorAll('.channel')) button.setAttribute('aria-pressed',String(button.dataset.id === selected));
  const {blog, player} = addresses(selected);
  node('name').textContent = row.name;
  node('num').textContent = 'ID ' + selected;
  node('blog').value = node('open').href = blog;
  node('player').value = node('full').href = player;
  embed = '<iframe src="' + player + '" title="VivoSports" style="width:100%;aspect-ratio:16/9;border:0" allow="autoplay; encrypted-media; fullscreen; picture-in-picture" allowfullscreen></iframe>';
  node('preview').src = player;
  node('links').hidden = false;
  const first = row.sources[0];
  node('hint').textContent = state(row) !== 'available' ? 'Channel ' + state(row) + '.' :
    first?.type === 'youtube' ? 'Official player · ' + first.label + '  ' :
    row.group === 'Player tests' ? 'Shaka Player · Test media only' : 'Shaka Player · ' + first.label;
  if (first?.type === 'youtube' && trusted(first)) {
    const watch = display('a','Watch on YouTube ↗');
    watch.href = 'https://www.youtube.com/watch?v=' + first.url.split('/').pop();
    watch.target = '_blank';
    watch.rel = 'noopener';
    node('hint').append(watch);
  }
}
async function start() {
  try {
    rows = await directory();
    const first = rows.find(r => r.id === selected) || rows.find(r => !extra(r) && state(r) === 'available') ||
      rows.find(r => state(r) === 'available') || rows[0];
    if (!first) throw Error();
    if (extra(first)) node('extras').checked = true;
    render();
    choose(first);
  } catch { node('hint').textContent = 'Directory unavailable. Press Refresh to retry.'; }
}
for (const button of document.querySelectorAll('[data-copy]')) button.onclick = async () => {
  const key = button.dataset.copy;
  const text = key === 'embed' ? embed : node(key).value;
  try {
    await navigator.clipboard.writeText(text);
    toast(({blog:'Blogger link',player:'Player URL',embed:'Iframe'})[key] + ' copied');
  } catch {
    if (key !== 'embed') { node(key).select(); toast('Press Ctrl+C to copy'); }
    else window.prompt('Copy the iframe', text);
  }
};
node('search').oninput = render;
node('extras').onchange = () => {
  const first = rows.find(r => !extra(r) && state(r) === 'available') || rows.find(r => !extra(r));
  if (!node('extras').checked && first && rows.some(r => r.id === selected && extra(r))) choose(first);
  render();
};
node('reload').onclick = start;
if (!requested) start();
