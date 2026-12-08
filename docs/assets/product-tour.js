// Match the optional portrait cut and the transcript to the recording.
(() => {
  const figure = document.querySelector('.product-tour');
  if (!figure) return;
  const screen = figure.querySelector('.tour-screen');
  const video = screen.querySelector('video');
  const toggle = figure.querySelector('.tour-toggle');
  const caption = figure.querySelector('.tour-caption');
  const line = caption.querySelector('span');
  const error = figure.querySelector('.tour-error');
  const cues = [...figure.querySelectorAll('[data-start]')];
  const portrait = matchMedia('(orientation: portrait)');
  const landscapePoster = video.getAttribute('poster');
  let nearViewport = !('IntersectionObserver' in window);
  const applyPoster = () => {
    // Defer the large portrait still until the recording is close to the viewport.
    if (portrait.matches && video.dataset.portraitPoster && !nearViewport) return;
    const target = portrait.matches && video.dataset.portraitPoster
      ? video.dataset.portraitPoster : landscapePoster;
    if (video.getAttribute('poster') !== target) video.setAttribute('poster', target);
  };
  applyPoster();
  if (video.dataset.portraitPoster && portrait.addEventListener) {
    portrait.addEventListener('change', () => {
      applyPoster();
      if (!attempted && video.readyState === 0) {
        screen.style.removeProperty('--tour-aspect');
        video.load();
      }
    });
  }
  video.addEventListener('loadedmetadata', () => {
    if (video.videoWidth && video.videoHeight) {
      screen.style.setProperty('--tour-aspect', `${video.videoWidth} / ${video.videoHeight}`);
    }
  });
  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  let reducedMotion = motion.matches;
  let attempted = false;
  let failed = false;
  let current = -1;
  video.muted = true;
  toggle.hidden = false;
  function findCueIndex(time) {
    for (let i = cues.length - 1; i >= 0; i -= 1) {
      if (time >= Number(cues[i].dataset.start)) return i;
    }
    return -1;
  }
  function update() {
    const label = video.paused || video.ended ? toggle.dataset.play : toggle.dataset.pause;
    if (toggle.textContent !== label) toggle.textContent = label;
    const index = findCueIndex(video.currentTime);
    if (index !== current && index >= 0) {
      current = index;
      // Read the whole sentence while the recording demonstrates one action.
      line.textContent = cues[index].textContent;
    }
    caption.hidden = failed || video.readyState < 2;
  }
  async function play() {
    attempted = true;
    try { await video.play(); } catch {
      // Autoplay rejection is normal. Keep the poster and explicit controls.
      update();
    }
  }
  toggle.addEventListener('click', () => {
    attempted = true;
    if (video.paused || video.ended) void play();
    else video.pause();
  });
  // Native controls count as an intentional choice, too: never auto-resume.
  video.addEventListener('play', () => { attempted = true; update(); });
  for (const event of ['pause', 'ended', 'timeupdate', 'loadeddata', 'seeked']) video.addEventListener(event, update);
  const reportFailure = () => {
    failed = true;
    video.hidden = true;
    error.hidden = false;
    toggle.hidden = true;
    caption.hidden = true;
  };
  document.addEventListener('fullscreenchange', () => {
    const inFullscreen = document.fullscreenElement === video ||
      (document.fullscreenElement && figure.contains(document.fullscreenElement));
    for (const track of video.textTracks) {
      if (track.kind === 'captions') track.mode = inFullscreen ? 'showing' : 'disabled';
    }
  });
  video.addEventListener('error', reportFailure);
  const sources = [...video.querySelectorAll('source')].filter(source => video.canPlayType(source.type));
  const failedSources = new Set();
  const exhaustedSources = () => sources
    .filter(source => !source.media || matchMedia(source.media).matches)
    .every(source => failedSources.has(source));
  for (const source of sources) source.addEventListener('error', () => {
    failedSources.add(source);
    if (exhaustedSources()) reportFailure();
  });
  if (exhaustedSources()) reportFailure();
  document.addEventListener('visibilitychange', () => { if (document.hidden) video.pause(); });
  motion.addEventListener('change', event => {
    reducedMotion = event.matches;
    if (reducedMotion) video.pause();
    update();
  });
  if ('IntersectionObserver' in window) {
    const observer = new IntersectionObserver(entries => {
      for (const entry of entries) {
        nearViewport = entry.isIntersecting;
        applyPoster();
        if (!entry.isIntersecting) video.pause();
        else if (entry.intersectionRatio >= .5 && !attempted && !reducedMotion &&
                 !navigator.connection?.saveData && !document.hidden) void play();
      }
    }, {threshold: [0, .5]});
    observer.observe(video);
  }
  update();
})();
