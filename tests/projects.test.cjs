const { test } = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');

class ClassList {
  constructor(initial = []) { this.set = new Set(initial); }
  add(...names) { names.forEach(n => this.set.add(n)); }
  remove(...names) { names.forEach(n => this.set.delete(n)); }
  toggle(name, force) {
    if (force === undefined) {
      if (this.set.has(name)) { this.set.delete(name); return false; }
      this.set.add(name); return true;
    }
    if (force) this.set.add(name); else this.set.delete(name);
    return Boolean(force);
  }
  contains(name) { return this.set.has(name); }
}

class Element {
  constructor(tag = 'div', { classes = [], dataset = {}, textContent = '', attrs = {} } = {}) {
    this.tagName = tag.toUpperCase();
    this.classList = new ClassList(classes);
    this.dataset = { ...dataset };
    this.attributes = { ...attrs };
    this.textContent = textContent;
    this.hidden = false;
    this.disabled = true;
    this.value = '';
    this.listeners = new Map();
    this.children = [];
    this.parentElement = null;
    this.focused = false;
    this.offsetLeft = 0;
    this.offsetWidth = 376;
    this.clientWidth = 1000;
    this.scrollLeft = 0;
    this.style = {
      props: {},
      setProperty(k, v) { this.props[k] = v; },
      removeProperty(k) { delete this.props[k]; },
    };
  }
  setAttribute(k, v) { this.attributes[k] = String(v); }
  getAttribute(k) { return this.attributes[k]; }
  removeAttribute(k) { delete this.attributes[k]; }
  addEventListener(type, fn) {
    if (!this.listeners.has(type)) this.listeners.set(type, []);
    this.listeners.get(type).push(fn);
  }
  dispatch(type, event = {}) {
    const handlers = this.listeners.get(type) || [];
    for (const fn of handlers) fn({ preventDefault() {}, ...event });
  }
  focus() { this.focused = true; }
  scrollTo({ left }) { if (typeof left === 'number') this.scrollLeft = left; }
  querySelector(selector) {
    return this.children.find(c =>
      (selector.startsWith('.') && c.classList.contains(selector.slice(1))) ||
      c.tagName.toLowerCase() === selector.toLowerCase()
    ) || null;
  }
  appendChild(child) { child.parentElement = this; this.children.push(child); return child; }
  removeChild(child) {
    const i = this.children.indexOf(child);
    if (i >= 0) this.children.splice(i, 1);
    child.parentElement = null;
  }
}

const PROJECTS = [
  { id: 'index', title: '总览', pageTitle: 'IceXIV · FF14 工具集', sharePath: '/', shareUrl: 'https://icexiv.top/' },
  { id: 'market', title: 'Market', pageTitle: 'Market · IceXIV', sharePath: '/projects/market.html', shareUrl: 'https://icexiv.top/projects/market.html' },
  { id: 'db', title: 'DB', pageTitle: 'DB · IceXIV', sharePath: '/projects/db.html', shareUrl: 'https://icexiv.top/projects/db.html' },
  { id: 'craft', title: 'icexiv-craft-helper', pageTitle: 'icexiv-craft-helper · IceXIV', sharePath: '/projects/craft.html', shareUrl: 'https://icexiv.top/projects/craft.html' },
  { id: 'eorzea', title: 'Eorzea', pageTitle: 'Eorzea · IceXIV', sharePath: '/projects/eorzea.html', shareUrl: 'https://icexiv.top/projects/eorzea.html' },
];

function createHarness({
  url = 'https://icexiv.top/',
  initialProject = 'index',
  initialTitle = 'IceXIV · FF14 工具集',
  withCarousel = true,
  clipboard = null,
  execCommand = null,
} = {}) {
  const currentUrl = new URL(url);
  const location = {
    get href() { return currentUrl.href; },
    get origin() { return currentUrl.origin; },
    get pathname() { return currentUrl.pathname; },
    get search() { return currentUrl.search; },
    get hash() { return currentUrl.hash; },
    setHref(next) {
      const parsed = new URL(next, currentUrl.origin);
      currentUrl.href = parsed.href;
    },
  };

  const historyCalls = [];
  const history = {
    pushState(state, _title, next) {
      const parsed = new URL(next, currentUrl.origin);
      currentUrl.href = parsed.href;
      historyCalls.push({ method: 'pushState', state, url: next, href: currentUrl.href });
    },
    replaceState(state, _title, next) {
      const parsed = new URL(next, currentUrl.origin);
      currentUrl.href = parsed.href;
      historyCalls.push({ method: 'replaceState', state, url: next, href: currentUrl.href });
    },
  };

  const track = withCarousel ? new Element('ul', { dataset: { initialProject } }) : null;
  if (track) track.onscrollend = null;

  const cards = withCarousel ? PROJECTS.map((p, i) => {
    const el = new Element('li', {
      classes: p.id === initialProject ? ['project-card', 'is-selected'] : ['project-card'],
      dataset: { project: p.id, pageTitle: p.pageTitle },
    });
    if (p.id === 'index') {
      el.classList.add('is-overview');
      el.offsetLeft = 400;
      el.offsetWidth = 200;
    } else {
      el.offsetLeft = 580 + (i - 1) * 312;
      el.offsetWidth = 376;
    }
    return el;
  }) : [];

  const selectors = withCarousel ? PROJECTS.map(p => new Element('button', {
    dataset: { select: p.id },
    textContent: p.id === 'index' ? 'icexiv' : p.title,
    attrs: {
      'aria-pressed': String(p.id === initialProject),
      ...(p.id === 'index' ? { 'aria-label': p.title, title: p.title } : {}),
    },
  })) : [];

  const panels = withCarousel ? PROJECTS.map(p => {
    const el = new Element('section', { dataset: { projectPanel: p.id } });
    el.hidden = p.id !== initialProject;
    return el;
  }) : [];

  const jumpButtons = withCarousel ? PROJECTS.map((p, i) => {
    const btn = new Element('button', {
      dataset: { jump: p.id },
      textContent: p.title,
      attrs: p.id === initialProject ? { 'aria-current': 'true' } : {},
    });
    if (p.id === 'index') {
      btn.offsetLeft = 0;
      btn.offsetWidth = 42;
    } else {
      btn.offsetLeft = 42 + (i - 1) * 114.5;
      btn.offsetWidth = 114.5;
    }
    return btn;
  }) : [];

  const overviewJumps = withCarousel ? PROJECTS.slice(1).map(p => new Element('a', {
    dataset: { overviewJump: p.id },
    textContent: p.title,
    attrs: { href: p.sharePath },
  })) : [];

  const previous = withCarousel ? new Element('button') : null;
  const next = withCarousel ? new Element('button') : null;
  const position = withCarousel ? new Element('output', { textContent: '1 / 5' }) : null;
  const pagination = withCarousel ? new Element('nav') : null;
  const scrollbar = withCarousel ? new Element('input') : null;

  const copyButtons = PROJECTS.map(p => {
    const wrapper = new Element('div', { classes: ['project-share'] });
    const button = new Element('button', {
      classes: ['project-copy-link'],
      dataset: { copyLink: p.sharePath, shareUrl: p.shareUrl, projectTitle: p.title },
    });
    const label = new Element('span', {
      classes: ['copy-link-label'],
      textContent: p.id === 'index' ? '复制首页链接' : '复制本产品链接',
    });
    const status = new Element('span', { classes: ['copy-link-status'] });
    button.appendChild(label);
    wrapper.appendChild(button);
    wrapper.appendChild(status);
    button._label = label;
    button._status = status;
    return button;
  });

  const windowListeners = new Map();
  const windowObj = {
    location,
    history,
    matchMedia: () => ({ matches: false, addEventListener() {} }),
    addEventListener(type, fn) {
      if (!windowListeners.has(type)) windowListeners.set(type, []);
      windowListeners.get(type).push(fn);
    },
    dispatch(type, event = {}) {
      for (const fn of windowListeners.get(type) || []) fn(event);
    },
  };

  const body = new Element('body');
  const createdElements = [];
  const docListeners = new Map();
  const document = {
    title: initialTitle,
    body,
    activeElement: null,
    getElementById(id) {
      if (id === 'project-track') return track;
      if (id === 'carousel-position') return position;
      return null;
    },
    querySelector(selector) {
      if (selector === '[data-carousel-prev]') return previous;
      if (selector === '[data-carousel-next]') return next;
      if (selector === '.project-pagination') return pagination;
      if (selector === '.project-scrollbar') return scrollbar;
      return null;
    },
    querySelectorAll(selector) {
      if (selector === '[data-project]') return cards;
      if (selector === '[data-select]') return selectors;
      if (selector === '[data-project-panel]') return panels;
      if (selector === '[data-jump]') return jumpButtons;
      if (selector === '[data-overview-jump]') return overviewJumps;
      if (selector === '.download-options') return [];
      if (selector === '.visual-stage') return [];
      if (selector === '.screen') return [];
      if (selector === '[data-copy-link]') return copyButtons;
      return [];
    },
    addEventListener(type, fn) {
      if (!docListeners.has(type)) docListeners.set(type, []);
      docListeners.get(type).push(fn);
    },
    createElement(tag) {
      const el = new Element(tag);
      el.select = () => { el.selected = true; };
      el.setSelectionRange = (a, b) => { el.selection = [a, b]; };
      createdElements.push(el);
      return el;
    },
    execCommand: execCommand || (() => false),
  };

  const navigatorObj = clipboard ? { clipboard } : {};

  const context = {
    window: windowObj,
    document,
    navigator: navigatorObj,
    URL,
    requestAnimationFrame: fn => { fn(); return null; },
    cancelAnimationFrame() {},
    setTimeout: (fn) => { return 1; },
    clearTimeout() {},
  };

  vm.runInNewContext(fs.readFileSync('static/projects.js', 'utf8'), context);

  return {
    window: windowObj,
    document,
    location,
    historyCalls,
    track,
    cards,
    selectors,
    panels,
    jumpButtons,
    overviewJumps,
    previous,
    next,
    position,
    pagination,
    scrollbar,
    copyButtons,
    createdElements,
    activeId() {
      const visible = panels.filter(p => !p.hidden).map(p => p.dataset.projectPanel);
      assert.equal(visible.length, 1);
      return visible[0];
    },
  };
}

test('maps pathname to project id on cold load without extra history writes for canonical URLs', () => {
  const cases = [
    ['https://icexiv.top/', 'index', 'IceXIV · FF14 工具集', '1 / 5'],
    ['https://icexiv.top/projects/market.html', 'market', 'Market · IceXIV', '2 / 5'],
    ['https://icexiv.top/projects/db.html', 'db', 'DB · IceXIV', '3 / 5'],
    ['https://icexiv.top/projects/craft.html', 'craft', 'icexiv-craft-helper · IceXIV', '4 / 5'],
    ['https://icexiv.top/projects/eorzea.html', 'eorzea', 'Eorzea · IceXIV', '5 / 5'],
  ];
  for (const [url, expectedId, expectedTitle, expectedPos] of cases) {
    const h = createHarness({ url, initialProject: expectedId, initialTitle: expectedTitle });
    assert.equal(h.activeId(), expectedId);
    assert.equal(h.document.title, expectedTitle);
    assert.equal(h.position.textContent, expectedPos);
    assert.equal(h.scrollbar.max, '4');
    assert.equal(h.historyCalls.length, 0, `expected no history write for canonical ${url}`);
  }
});

test('normalizes /index.html, uppercase, and trailing slashes with replaceState', () => {
  const cases = [
    ['https://icexiv.top/index.html', 'index', '/'],
    ['https://icexiv.top/INDEX.HTML/', 'index', '/'],
    ['https://icexiv.top/projects/MARKET.HTML', 'market', '/projects/market.html'],
    ['https://icexiv.top/projects/DB.HTML', 'db', '/projects/db.html'],
    ['https://icexiv.top/Projects/Craft.html/', 'craft', '/projects/craft.html'],
    ['https://icexiv.top/PROJECTS/EORZEA.HTML///', 'eorzea', '/projects/eorzea.html'],
  ];
  for (const [url, expectedId, expectedPath] of cases) {
    const h = createHarness({ url });
    assert.equal(h.activeId(), expectedId);
    assert.equal(h.location.pathname, expectedPath);
    assert.equal(h.historyCalls.length, 1);
    assert.equal(h.historyCalls[0].method, 'replaceState');
  }
});

test('unknown paths and malformed percent-encoding fall back to index without throwing', () => {
  const badUrls = [
    'https://icexiv.top/unknown',
    'https://icexiv.top/projects/index.html',
    'https://icexiv.top/projects/missing.html',
    'https://icexiv.top/projects/craft',
    'https://icexiv.top/projects/craft.html/extra',
    'https://icexiv.top/projects/%E0%A4%A.html',
  ];
  for (const url of badUrls) {
    const h = createHarness({ url });
    assert.equal(h.activeId(), 'index');
    assert.equal(h.historyCalls.length, 0);
  }
});

test('clicking tabs and overview entries uses pushState with canonical mapping and syncs document.title', () => {
  const h = createHarness({ url: 'https://icexiv.top/' });
  // Clicking overview card switches to market with pushState
  let prevented = false;
  h.overviewJumps[0].dispatch('click', { button: 0, preventDefault() { prevented = true; } });
  assert.equal(prevented, true);
  assert.equal(h.activeId(), 'market');
  assert.equal(h.location.pathname, '/projects/market.html');
  assert.equal(h.document.title, 'Market · IceXIV');
  assert.equal(h.historyCalls.length, 1);
  assert.equal(h.historyCalls[0].method, 'pushState');

  // Modifier click on overview card does not intercept native link navigation
  let modPrevented = false;
  h.overviewJumps[1].dispatch('click', { button: 0, ctrlKey: true, preventDefault() { modPrevented = true; } });
  assert.equal(modPrevented, false);
  assert.equal(h.activeId(), 'market');
  assert.equal(h.historyCalls.length, 1);

  h.selectors[3].dispatch('click');
  assert.equal(h.activeId(), 'craft');
  assert.equal(h.location.pathname, '/projects/craft.html');
  assert.equal(h.document.title, 'icexiv-craft-helper · IceXIV');
  assert.equal(h.historyCalls.length, 2);
  assert.equal(h.historyCalls[1].method, 'pushState');

  // Clicking already-selected tab does not write history
  h.selectors[3].dispatch('click');
  h.jumpButtons[3].dispatch('click');
  assert.equal(h.historyCalls.length, 2);

  // Switching back to index maps to /
  h.jumpButtons[0].dispatch('click');
  assert.equal(h.activeId(), 'index');
  assert.equal(h.location.pathname, '/');
  assert.equal(h.document.title, 'IceXIV · FF14 工具集');
  assert.equal(h.historyCalls.length, 3);
  assert.equal(h.historyCalls[2].method, 'pushState');
});

test('preserves unrelated query parameters and hash without adding ?tab=', () => {
  const h = createHarness({ url: 'https://icexiv.top/?utm_source=wechat&from=singlemessage#top' });
  h.selectors[2].dispatch('click');
  assert.equal(h.location.pathname, '/projects/db.html');
  assert.equal(h.location.search, '?utm_source=wechat&from=singlemessage');
  assert.equal(h.location.hash, '#top');

  const hNorm = createHarness({ url: 'https://icexiv.top/Projects/Craft.html/?foo=bar#sec' });
  assert.equal(hNorm.location.pathname, '/projects/craft.html');
  assert.equal(hNorm.location.search, '?foo=bar');
  assert.equal(hNorm.location.hash, '#sec');
  assert.equal(hNorm.historyCalls[0].method, 'replaceState');
});

test('scrollbar scrub and scroll snap use replaceState; popstate never writes history', () => {
  const h = createHarness({ url: 'https://icexiv.top/' });

  // Scrollbar drag -> scrub + finishScrubbing -> replaceState
  h.scrollbar.dispatch('pointerdown');
  h.scrollbar.value = '3';
  h.scrollbar.dispatch('input');
  assert.equal(h.activeId(), 'craft');
  assert.equal(h.historyCalls.length, 0);
  h.scrollbar.dispatch('change');
  assert.equal(h.historyCalls.length, 1);
  assert.equal(h.historyCalls[0].method, 'replaceState');
  assert.equal(h.location.pathname, '/projects/craft.html');

  // Manual scroll snap -> replaceState
  h.track.dispatch('touchstart');
  const eorzeaCard = h.cards[4];
  h.track.scrollLeft = eorzeaCard.offsetLeft + eorzeaCard.offsetWidth / 2 - h.track.clientWidth / 2;
  h.track.dispatch('scrollend');
  assert.equal(h.activeId(), 'eorzea');
  assert.equal(h.historyCalls.length, 2);
  assert.equal(h.historyCalls[1].method, 'replaceState');
  assert.equal(h.location.pathname, '/projects/eorzea.html');

  // Browser back/forward (popstate) -> updates UI & title without touching history
  h.location.setHref('https://icexiv.top/projects/market.html');
  h.window.dispatch('popstate');
  assert.equal(h.activeId(), 'market');
  assert.equal(h.document.title, 'Market · IceXIV');
  assert.equal(h.historyCalls.length, 2);

  h.location.setHref('https://icexiv.top/');
  h.window.dispatch('popstate');
  assert.equal(h.activeId(), 'index');
  assert.equal(h.document.title, 'IceXIV · FF14 工具集');
  assert.equal(h.historyCalls.length, 2);
});

test('centers variable-width overview tile and aligns rail thumb to icon-only Home tab', () => {
  const h = createHarness({ url: 'https://icexiv.top/' });
  assert.equal(h.track.style.props['--edge-start'], '400px');
  assert.equal(h.track.style.props['--edge-end'], '312px');
  assert.equal(h.pagination.style.props['--thumb-left'], '0px');
  assert.equal(h.pagination.style.props['--thumb-width'], '42px');
  assert.equal(h.scrollbar.getAttribute('aria-valuetext'), '总览');

  h.jumpButtons[1].dispatch('click');
  assert.equal(h.activeId(), 'market');
  assert.equal(h.pagination.style.props['--thumb-left'], '42px');
  assert.equal(h.pagination.style.props['--thumb-width'], '114.5px');

  // Midpoint scrub between index (0) and market (1) interpolates both scrollLeft and thumb geometry
  h.scrollbar.dispatch('pointerdown');
  h.scrollbar.value = '0.5';
  h.scrollbar.dispatch('input');
  assert.equal(h.pagination.style.props['--thumb-left'], '21px');
  assert.equal(h.pagination.style.props['--thumb-width'], '78.25px');
  h.scrollbar.dispatch('change');
  // Reflow/resize scrollend without user scroll gesture keeps current selection centered
  h.jumpButtons[0].dispatch('click');
  assert.equal(h.activeId(), 'index');
  h.track.scrollLeft = 232;
  h.track.dispatch('scrollend');
  assert.equal(h.activeId(), 'index');
  assert.equal(h.track.scrollLeft, 0);
});

test('does nothing to history or title when carousel is absent', () => {
  const h = createHarness({
    url: 'https://icexiv.top/other.html',
    initialTitle: 'Other Page',
    withCarousel: false,
  });
  assert.equal(h.historyCalls.length, 0);
  assert.equal(h.document.title, 'Other Page');
});

test('copy-link button copies canonical URL via clipboard API and falls back to execCommand', async () => {
  const copied = [];
  const h = createHarness({
    url: 'https://icexiv.top/projects/craft.html',
    initialProject: 'craft',
    clipboard: { writeText: async text => { copied.push(text); } },
  });
  assert.equal(h.copyButtons[0].disabled, false);
  h.copyButtons[0].dispatch('click');
  await new Promise(resolve => setImmediate(resolve));
  assert.deepEqual(copied, ['https://icexiv.top/']);
  assert.equal(h.copyButtons[0].dataset.copied, 'true');
  assert.equal(h.copyButtons[0]._label.textContent, '已复制链接');

  h.copyButtons[1].dispatch('click');
  await new Promise(resolve => setImmediate(resolve));
  assert.deepEqual(copied, ['https://icexiv.top/', 'https://icexiv.top/projects/market.html']);

  h.copyButtons[3].dispatch('click');
  await new Promise(resolve => setImmediate(resolve));
  assert.deepEqual(copied, [
    'https://icexiv.top/',
    'https://icexiv.top/projects/market.html',
    'https://icexiv.top/projects/craft.html',
  ]);

  // Fallback when navigator.clipboard is unavailable
  const fallbackValues = [];
  const hFallback = createHarness({
    url: 'https://icexiv.github.io/projects/db.html',
    initialProject: 'db',
    execCommand(cmd) {
      if (cmd === 'copy') {
        fallbackValues.push(hFallback.createdElements[hFallback.createdElements.length - 1].value);
        return true;
      }
      return false;
    },
  });
  hFallback.copyButtons[2].dispatch('click');
  await new Promise(resolve => setImmediate(resolve));
  assert.deepEqual(fallbackValues, ['https://icexiv.github.io/projects/db.html']);
  assert.equal(hFallback.copyButtons[2].dataset.copied, 'true');
});
