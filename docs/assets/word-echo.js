// Old bookmarks and the no-script reading edition share the same exercise IDs.
(() => {
  'use strict';
  const workspace = document.currentScript.dataset.workspace;
  const anchor = location.hash.slice(1);
  const links = document.querySelectorAll('.workshop-index a');
  const match = Array.from(links).some(link => link.hash === '#' + anchor);
  location.replace(workspace + '#workshop' + (match ? '-' + anchor : ''));
})();
