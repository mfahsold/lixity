(() => {
  const story = document.querySelector(".live-story");
  const variants = story.querySelectorAll("[data-quote]");
  const sample = story.querySelector("#variant");
  for (const button of variants) {
    button.addEventListener("click", () => {
      for (const other of variants) other.setAttribute("aria-pressed", String(other === button));
      sample.querySelector("mark").textContent = button.dataset.quote;
      story.querySelector("#question").textContent = button.dataset.question;
    });
  }

  // Reserve the longest passage without announcing each measurement to screen readers.
  function fitPassage() {
    const probe = sample.cloneNode(true);
    probe.removeAttribute("aria-live");
    probe.setAttribute("aria-hidden", "true");
    probe.style.visibility = "hidden";
    probe.style.minHeight = "0";
    sample.replaceWith(probe);
    let height = 0;
    for (const button of variants) {
      probe.querySelector("mark").textContent = button.dataset.quote;
      height = Math.max(height, probe.offsetHeight);
    }
    sample.style.minHeight = height + "px";
    probe.replaceWith(sample);
  }
  document.fonts.ready.then(fitPassage);
  window.addEventListener("resize", fitPassage);

  const shots = [...story.querySelectorAll(".thumbnail")];
  const box = story.querySelector("#photo");
  const viewer = box.querySelector(".viewer");
  const picture = viewer.querySelector("img");
  let index = 0;
  function show(n) {
    index = (n + shots.length) % shots.length;
    const item = shots[index];
    const thumb = item.querySelector("img");
    viewer.classList.remove("zoom");
    viewer.scrollTo(0, 0);
    picture.src = thumb.src;
    picture.alt = thumb.alt;
    box.querySelector("strong").textContent = item.innerText;
    box.querySelector("p").textContent = thumb.alt;
    box.querySelector("a").href = item.href;
    box.querySelector("a").download = item.dataset.file;
  }
  story.addEventListener("click", event => {
    const link = event.target.closest("a[data-id]");
    if (!link || !box.showModal || event.ctrlKey || event.shiftKey || event.metaKey || event.altKey) return;
    const position = shots.findIndex(item => item.dataset.id === link.dataset.id);
    if (position < 0) return;
    event.preventDefault();
    show(position);
    box.showModal();
  });
  box.addEventListener("keydown", event => {
    if (event.key === "ArrowLeft") show(index - 1);
    if (event.key === "ArrowRight") show(index + 1);
  });
  box.querySelector(".prev").addEventListener("click", () => show(index - 1));
  box.querySelector(".next").addEventListener("click", () => show(index + 1));
  box.querySelector(".quit").addEventListener("click", () => box.close());
  picture.addEventListener("click", () => viewer.classList.toggle("zoom"));
  box.addEventListener("click", event => {
    if (event.target !== box) return;
    const b = box.getBoundingClientRect();
    if (event.clientX < b.left || event.clientX > b.right || event.clientY < b.top || event.clientY > b.bottom) box.close();
  });

  // Keep the text clear of the picture and player controls on small screens.
  const movie = story.querySelector("video");
  const caption = story.querySelector(".subtitles");
  const track = movie.textTracks[0];
  const narrow = matchMedia("(max-width: 850px)");
  function showCaption() {
    caption.textContent = track.activeCues?.[0]?.text || (movie.currentTime === 0 ? caption.dataset.initial : "");
  }
  function fitCaptions() {
    const external = narrow.matches && !document.fullscreenElement && !movie.webkitDisplayingFullscreen;
    caption.hidden = !external;
    track.mode = external ? "hidden" : "showing";
    showCaption();
  }
  track.addEventListener("cuechange", showCaption);
  narrow.addEventListener("change", fitCaptions);
  document.addEventListener("fullscreenchange", fitCaptions);
  movie.addEventListener("webkitbeginfullscreen", fitCaptions);
  movie.addEventListener("webkitendfullscreen", fitCaptions);
  movie.addEventListener("loadedmetadata", fitCaptions);
  fitCaptions();
})();
