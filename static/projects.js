(() => {
  const track = document.getElementById('project-track');
  const cards = [...document.querySelectorAll('[data-project]')];
  const selectors = [...document.querySelectorAll('[data-select]')];
  const panels = [...document.querySelectorAll('[data-project-panel]')];
  const previous = document.querySelector('[data-carousel-prev]');
  const next = document.querySelector('[data-carousel-next]');
  const position = document.getElementById('carousel-position');
  const pagination = document.querySelector('.project-pagination');
  const jumpButtons = [...document.querySelectorAll('[data-jump]')];
  const overviewJumps = [...document.querySelectorAll('[data-overview-jump]')];
  const scrollbar = document.querySelector('.project-scrollbar');
  const downloadOptions = [...document.querySelectorAll('.download-options')];
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  const pointerMotion = window.matchMedia('(hover: hover) and (pointer: fine)');

  function initializeCarousel() {
    let selected = 0;
    let programmaticSelection = null;
    let userScrolling = false;
    let scrubbing = false;

    if (!track || cards.length === 0 || selectors.length !== panels.length) return;

    const projectIds = cards.map(card => card.dataset.project);
    const idToIndex = new Map(projectIds.map((id, index) => [id, index]));

    function canonicalPathFor(id) {
      return id === 'index' ? '/' : `/projects/${id}.html`;
    }

    function resolveProjectFromPathname(pathname) {
      let decoded;
      try {
        decoded = decodeURIComponent(String(pathname || ''));
      } catch {
        return null;
      }
      const normalized = decoded.normalize('NFC').replace(/\/+$/, '').toLowerCase();
      if (normalized === '' || normalized === '/index.html') {
        return idToIndex.has('index') ? idToIndex.get('index') : 0;
      }
      const match = /^\/projects\/([a-z][a-z0-9-]*)\.html$/.exec(normalized);
      if (match && match[1] !== 'index' && idToIndex.has(match[1])) return idToIndex.get(match[1]);
      return null;
    }

    function syncUrl(index, mode) {
      if (mode === 'none') return;
      const key = projectIds[index];
      const targetPath = canonicalPathFor(key);
      let nextUrl;
      try {
        nextUrl = new URL(window.location.href);
        nextUrl.pathname = targetPath;
      } catch {
        return;
      }
      if (nextUrl.pathname === window.location.pathname && nextUrl.href === window.location.href) return;
      const nextHref = `${nextUrl.pathname}${nextUrl.search}${nextUrl.hash}`;
      try {
        if (mode === 'push') {
          window.history.pushState({ project: key }, '', nextHref);
        } else if (mode === 'replace') {
          window.history.replaceState({ project: key }, '', nextHref);
        }
      } catch {
        // Ignore history errors in opaque origins (e.g. file://).
      }
    }

    let indicatorFrame = null;
    function syncEdgeSpace() {
      const firstCard = cards[0];
      const lastCard = cards[cards.length - 1];
      track.style.setProperty('--edge-start', `${Math.max(6, (track.clientWidth - firstCard.offsetWidth) / 2)}px`);
      track.style.setProperty('--edge-end', `${Math.max(6, (track.clientWidth - lastCard.offsetWidth) / 2)}px`);
    }

    function cardCenterLeft(card) {
      return card.offsetLeft + card.offsetWidth / 2 - track.clientWidth / 2;
    }

    function indexFromScrollLeft(scrollLeft) {
      const centers = cards.map(cardCenterLeft);
      if (centers.length <= 1) return 0;
      if (scrollLeft <= centers[0]) return 0;
      const last = centers.length - 1;
      if (scrollLeft >= centers[last]) return last;
      for (let i = 0; i < last; i++) {
        const a = centers[i];
        const b = centers[i + 1];
        if (scrollLeft <= b) {
          return b > a ? i + (scrollLeft - a) / (b - a) : i;
        }
      }
      return last;
    }

    function scrollLeftFromIndex(value) {
      const centers = cards.map(cardCenterLeft);
      if (centers.length <= 1) return centers[0] || 0;
      const clamped = Math.max(0, Math.min(centers.length - 1, value));
      const low = Math.floor(clamped);
      const high = Math.min(centers.length - 1, Math.ceil(clamped));
      const t = clamped - low;
      return centers[low] + t * (centers[high] - centers[low]);
    }

    function thumbMetricsForIndex(value) {
      if (jumpButtons.length === cards.length && jumpButtons.every(btn => btn.offsetWidth > 0)) {
        const clamped = Math.max(0, Math.min(jumpButtons.length - 1, value));
        const low = Math.floor(clamped);
        const high = Math.min(jumpButtons.length - 1, Math.ceil(clamped));
        const t = clamped - low;
        const a = jumpButtons[low];
        const b = jumpButtons[high];
        return {
          left: a.offsetLeft + t * (b.offsetLeft - a.offsetLeft),
          width: a.offsetWidth + t * (b.offsetWidth - a.offsetWidth),
        };
      }
      const width = pagination.clientWidth / cards.length;
      return { left: value * width, width };
    }

    function updateIndicator() {
      indicatorFrame = null;
      if (!pagination) return;
      const index = scrubbing && scrollbar ? Math.max(0, Math.min(cards.length - 1, Number(scrollbar.value))) : indexFromScrollLeft(track.scrollLeft);
      const { left, width } = thumbMetricsForIndex(index);
      pagination.style.setProperty('--indicator-index', String(index));
      pagination.style.setProperty('--thumb-left', `${left}px`);
      pagination.style.setProperty('--thumb-width', `${width}px`);
      if (scrollbar) {
        if (!scrubbing) scrollbar.value = String(index);
        const activeSelector = selectors[Math.round(index)];
        scrollbar.setAttribute('aria-valuetext', (activeSelector.getAttribute('aria-label') || activeSelector.textContent).trim());
      }
    }

    function queueIndicator() {
      if (indicatorFrame === null) indicatorFrame = requestAnimationFrame(updateIndicator);
    }

    if (pagination) pagination.style.setProperty('--project-count', String(cards.length));
    track.addEventListener('scroll', queueIndicator, { passive: true });

    const resetTilt = () => {
      document.querySelectorAll('.screen').forEach(screen => {
        screen.classList.remove('is-tilting');
        screen.style.removeProperty('--tilt-x');
        screen.style.removeProperty('--tilt-y');
      });
    };

    function centerSelected(animate) {
      syncEdgeSpace();
      const card = cards[selected];
      // 以布局位置居中，不让相邻卡片的透视/缩放影响滚动目标。
      const left = cardCenterLeft(card);
      if (Math.abs(left - track.scrollLeft) < 1) { programmaticSelection = null; queueIndicator(); return; }
      programmaticSelection = selected;
      track.scrollTo({ left, behavior: animate && !reducedMotion.matches ? 'smooth' : 'instant' });
      queueIndicator();
    }

    function updateSelection(index) {
      downloadOptions.forEach(details => { details.open = false; });
      selected = (index + cards.length) % cards.length;
      const key = cards[selected].dataset.project;

      cards.forEach((card, cardIndex) => {
        const delta = cardIndex - selected;
        const distance = Math.min(Math.abs(delta), 3);
        card.classList.toggle('is-selected', delta === 0);
        card.dataset.position = delta < 0 ? 'before' : delta > 0 ? 'after' : 'selected';
        card.style.setProperty('--card-angle', `${delta < 0 ? 24 : delta > 0 ? -24 : 0}deg`);
        card.style.setProperty('--card-depth', `${distance * 36}px`);
        card.style.setProperty('--card-scale', String(1 - distance * .04));
        card.style.zIndex = String(cards.length - Math.min(Math.abs(delta), cards.length - 1));
      });
      selectors.forEach(button => button.setAttribute('aria-pressed', String(button.dataset.select === key)));
      jumpButtons.forEach(button => {
        if (button.dataset.jump === key) button.setAttribute('aria-current', 'true');
        else button.removeAttribute('aria-current');
      });
      panels.forEach(panel => { panel.hidden = panel.dataset.projectPanel !== key; });
      position.textContent = `${selected + 1} / ${cards.length}`;
      const pageTitle = cards[selected].dataset.pageTitle;
      if (pageTitle && document.title !== pageTitle) document.title = pageTitle;
      resetTilt();
    }

    function choose(index, { scroll = true, focus = false, animate = true, historyMode = 'push' } = {}) {
      if (scrubbing) stopScrubbing();
      userScrolling = false;
      const prev = selected;
      updateSelection(index);
      if (scroll) {
        centerSelected(animate);
      }
      if (focus) selectors[selected].focus({ preventScroll: true });
      if (selected !== prev || historyMode === 'replace') {
        syncUrl(selected, historyMode);
      }
    }

    selectors.forEach((button, index) => {
      button.disabled = false;
      button.addEventListener('click', () => choose(index));
      button.addEventListener('keydown', event => {
        let target;
        if (event.key === 'ArrowLeft') target = index - 1;
        if (event.key === 'ArrowRight') target = index + 1;
        if (event.key === 'Home') target = 0;
        if (event.key === 'End') target = cards.length - 1;
        if (target !== undefined) {
          event.preventDefault();
          choose(target, { focus: true });
        }
      });
    });

    previous.disabled = false;
    next.disabled = false;
    previous.addEventListener('click', () => choose(selected - 1));
    next.addEventListener('click', () => choose(selected + 1));

    jumpButtons.forEach((button, index) => {
      button.disabled = false;
      button.addEventListener('click', () => choose(index));
      button.addEventListener('keydown', event => {
        let target;
        if (event.key === 'ArrowLeft') target = index - 1;
        if (event.key === 'ArrowRight') target = index + 1;
        if (event.key === 'Home') target = 0;
        if (event.key === 'End') target = cards.length - 1;
        if (target !== undefined) {
          event.preventDefault();
          choose(target);
          jumpButtons[selected].focus({ preventScroll: true });
        }
      });
    });

    overviewJumps.forEach(link => {
      link.addEventListener('click', event => {
        if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
        const target = idToIndex.get(link.dataset.overviewJump);
        if (target === undefined) return;
        event.preventDefault();
        choose(target);
        const panel = panels[selected];
        if (panel && typeof panel.getBoundingClientRect === 'function' && typeof panel.scrollIntoView === 'function') {
          if (panel.getBoundingClientRect().top < 0) {
            panel.scrollIntoView({ behavior: reducedMotion.matches ? 'instant' : 'smooth', block: 'start' });
          }
        }
      });
    });

    function stopScrubbing() {
      scrubbing = false;
      track.classList.remove('is-scrubbing');
    }

    function beginScrubbing() {
      scrubbing = true;
      programmaticSelection = null;
      track.classList.add('is-scrubbing');
      track.scrollTo({ left: track.scrollLeft, behavior: 'instant' });
    }

    function scrub() {
      if (!scrubbing) beginScrubbing();
      const value = Number(scrollbar.value);
      const target = Math.round(value);
      if (target !== selected) updateSelection(target);
      track.scrollTo({ left: scrollLeftFromIndex(value), behavior: 'instant' });
      queueIndicator();
    }

    function finishScrubbing() {
      if (!scrubbing) return;
      const target = Math.round(Number(scrollbar.value));
      stopScrubbing();
      choose(target, { historyMode: 'replace' });
    }

    if (scrollbar) {
      scrollbar.max = String(cards.length - 1);
      scrollbar.disabled = cards.length < 2;
      scrollbar.addEventListener('pointerdown', beginScrubbing);
      scrollbar.addEventListener('input', scrub);
      scrollbar.addEventListener('change', finishScrubbing);
      scrollbar.addEventListener('pointercancel', finishScrubbing);
      scrollbar.addEventListener('blur', finishScrubbing);
      window.addEventListener('pointerup', finishScrubbing);
      window.addEventListener('blur', finishScrubbing);
      scrollbar.addEventListener('keydown', event => {
        let target;
        const current = scrubbing ? Math.round(Number(scrollbar.value)) : selected;
        if (event.key === 'ArrowLeft' || event.key === 'ArrowDown' || event.key === 'PageUp') target = current - 1;
        if (event.key === 'ArrowRight' || event.key === 'ArrowUp' || event.key === 'PageDown') target = current + 1;
        if (event.key === 'Home') target = 0;
        if (event.key === 'End') target = cards.length - 1;
        if (target !== undefined) {
          event.preventDefault();
          choose(Math.max(0, Math.min(cards.length - 1, target)));
        }
      });
    }

    // 原生滑动吸附结束后，同步选中居中的项目，不在滑动途中反复切换详情。
    function selectCenteredCard() {
      if (scrubbing) return;
      const center = track.scrollLeft + track.clientWidth / 2;
      // 非用户手动滑动（程序滚动或窗口缩放引起的重排）不应覆盖当前选中的项目。
      if (!userScrolling || programmaticSelection !== null) {
        const target = cards[selected];
        if (Math.abs(target.offsetLeft + target.offsetWidth / 2 - center) >= 1) centerSelected(false);
        else programmaticSelection = null;
        return;
      }
      userScrolling = false;
      let closest = selected;
      let distance = Infinity;
      cards.forEach((card, index) => {
        const delta = Math.abs(card.offsetLeft + card.offsetWidth / 2 - center);
        if (delta < distance) { closest = index; distance = delta; }
      });
      if (closest !== selected) choose(closest, { animate: false, historyMode: 'replace' });
    }

    for (const event of ['pointerdown', 'touchstart', 'wheel']) {
      track.addEventListener(event, () => {
        programmaticSelection = null;
        userScrolling = true;
      }, { passive: true });
    }

    if ('onscrollend' in track) {
      track.addEventListener('scrollend', selectCenteredCard);
    } else {
      let scrollEndTimer;
      track.addEventListener('scroll', () => {
        clearTimeout(scrollEndTimer);
        scrollEndTimer = setTimeout(selectCenteredCard, 150);
      }, { passive: true });
    }

    if ('ResizeObserver' in window) {
      new ResizeObserver(() => {
        if (scrubbing) {
          syncEdgeSpace();
          scrub();
        } else centerSelected(false);
      }).observe(track, { box: 'border-box' });
    } else {
      window.addEventListener('resize', () => centerSelected(false));
    }

    window.addEventListener('popstate', () => {
      const target = resolveProjectFromPathname(window.location.pathname);
      choose(target ?? 0, { animate: true, historyMode: 'none' });
    });

    const fromPath = resolveProjectFromPathname(window.location.pathname);
    const baked = track.dataset.initialProject;
    const bakedIndex = baked && idToIndex.has(baked) ? idToIndex.get(baked) : 0;
    const initialIndex = fromPath !== null ? fromPath : 0;
    selected = bakedIndex;
    choose(initialIndex, { animate: false, historyMode: fromPath !== null ? 'replace' : 'none' });
  }

  function copyTextFallback(text) {
    if (!document.body || typeof document.createElement !== 'function') return false;
    const area = document.createElement('textarea');
    area.value = text;
    area.setAttribute('readonly', '');
    area.style.position = 'fixed';
    area.style.top = '0';
    area.style.left = '-9999px';
    area.style.opacity = '0';
    document.body.appendChild(area);
    const active = document.activeElement;
    if (typeof area.focus === 'function') area.focus();
    if (typeof area.select === 'function') area.select();
    if (typeof area.setSelectionRange === 'function') area.setSelectionRange(0, text.length);
    let copied = false;
    try {
      copied = Boolean(typeof document.execCommand === 'function' && document.execCommand('copy'));
    } catch {
      copied = false;
    }
    document.body.removeChild(area);
    if (active && typeof active.focus === 'function') active.focus({ preventScroll: true });
    return copied;
  }

  async function copyText(text) {
    if (typeof navigator !== 'undefined' && navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
      try {
        await navigator.clipboard.writeText(text);
        return true;
      } catch {
        // Fall through to execCommand fallback when Clipboard API rejects.
      }
    }
    return copyTextFallback(text);
  }

  function shareUrlForButton(button) {
    const path = button.dataset.copyLink || '/';
    if (window.location && window.location.origin && window.location.origin !== 'null') {
      try {
        return new URL(path, window.location.origin).href;
      } catch {
        // Fall back to baked absolute share URL.
      }
    }
    return button.dataset.shareUrl || path;
  }

  function initializeCopyLinks() {
    document.querySelectorAll('[data-copy-link]').forEach(button => {
      button.disabled = false;
      const label = button.querySelector('.copy-link-label');
      const status = button.parentElement ? button.parentElement.querySelector('.copy-link-status') : null;
      const defaultLabel = label ? label.textContent : '复制本产品链接';
      const title = button.dataset.projectTitle || '';
      let resetTimer = null;

      button.addEventListener('click', async () => {
        const url = shareUrlForButton(button);
        const ok = await copyText(url);
        clearTimeout(resetTimer);
        if (ok) {
          button.dataset.copied = 'true';
          if (label) label.textContent = '已复制链接';
          if (status) status.textContent = title ? `已复制 ${title} 链接` : '已复制链接';
        } else {
          delete button.dataset.copied;
          if (label) label.textContent = '复制失败';
          if (status) status.textContent = '复制失败，请手动复制地址栏链接';
        }
        resetTimer = setTimeout(() => {
          delete button.dataset.copied;
          if (label) label.textContent = defaultLabel;
          if (status) status.textContent = '';
        }, 2000);
      });
    });
  }

  initializeCarousel();
  initializeCopyLinks();

  document.querySelectorAll('.visual-stage').forEach(stage => {
    const screen = stage.querySelector('.screen');
    if (!screen) return;
    let frame = null;
    let point = null;

    function reset() {
      if (frame !== null) cancelAnimationFrame(frame);
      frame = null;
      point = null;
      screen.classList.remove('is-tilting');
      screen.style.removeProperty('--tilt-x');
      screen.style.removeProperty('--tilt-y');
    }

    stage.addEventListener('pointermove', event => {
      if (reducedMotion.matches || !pointerMotion.matches) return;
      point = { x: event.clientX, y: event.clientY };
      if (frame !== null) return;
      frame = requestAnimationFrame(() => {
        frame = null;
        if (!point || reducedMotion.matches || !pointerMotion.matches || stage.closest('[hidden]')) return;
        const bounds = stage.getBoundingClientRect();
        if (bounds.width === 0 || bounds.height === 0) return;
        const x = Math.max(-.5, Math.min(.5, (point.x - bounds.left) / bounds.width - .5));
        const y = Math.max(-.5, Math.min(.5, (point.y - bounds.top) / bounds.height - .5));
        screen.style.setProperty('--tilt-x', `${-y * 5}deg`);
        screen.style.setProperty('--tilt-y', `${x * 6}deg`);
        screen.classList.add('is-tilting');
      });
    });
    stage.addEventListener('pointerleave', reset);
    reducedMotion.addEventListener('change', reset);
    pointerMotion.addEventListener('change', reset);
  });

  document.addEventListener('pointerdown', event => {
    downloadOptions.forEach(details => {
      if (details.open && !details.parentElement.contains(event.target)) details.open = false;
    });
  });
  downloadOptions.forEach(details => {
    details.addEventListener('toggle', () => {
      if (details.open) downloadOptions.forEach(other => {
        if (other !== details) other.open = false;
      });
    });
  });
  document.addEventListener('keydown', event => {
    if (event.key !== 'Escape') return;
    const open = downloadOptions.find(details => details.open);
    if (open) {
      open.open = false;
      open.querySelector('summary').focus({ preventScroll: true });
      event.preventDefault();
    }
  });

})();
