import {test} from 'node:test';
import assert from 'node:assert/strict';
import {addresses, state, trusted} from '../public/common.js';
const root = 'https://thwaha-pp.github.io/vivosports-player/';
test('Blogger receives one complete nested player URL', () => {
  const {blog,player} = addresses('123',root + 'index.html?other=foo#10');
  assert.equal(player,root + 'player.html?id=123');
  const wrapper = new URL(blog);
  assert.equal(wrapper.host,'ehdbsduvsddhbhbsd.blogspot.com');
  assert.equal(wrapper.searchParams.get('vivo'),player);
  assert.equal(wrapper.searchParams.size,1);
});
test('reject injected parameters', () => {
  for(const id of ['123&url=example','abc','?','', '123%26']) assert.throws(()=>addresses(id,root));
});
test('hide elapsed feeds even while the published copy is cached', () => {
  const row={starts:'2030-01-01T12:00Z',ends:'2030-01-01T13:00Z',sources:[{}]};
  assert.equal(state(row,Date.parse('2030-01-01T11:00Z')),'upcoming');
  assert.equal(state(row,Date.parse('2030-01-01T12:00Z')),'available');
  assert.equal(state(row,Date.parse('2030-01-01T13:00Z')),'ended');
  assert.equal(state({...row,sources:[]},Date.parse('2030-01-01T12:30Z')),'waiting');
});
test('only official YouTube iframe hosts', () => {
  assert.equal(trusted({type:'youtube',url:'https://www.youtube-nocookie.com/embed/eVYrNZr0C10'}),true);
  assert.equal(trusted({type:'youtube',url:'https://other.example.org/embed/eVYrNZr0C10'}),false);
  assert.equal(trusted({type:'dash',url:'https://example.org/video?secret=abc'}),false);
});
