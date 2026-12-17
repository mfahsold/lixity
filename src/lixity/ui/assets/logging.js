// Shared diagnostics for the native workspace and standalone reports.
(function () {
  'use strict';
  if (window.LixityLog) return;

  var KEY = 'lixity_debug';
  function debugDefault() {
    if (window.LIXITY_DEBUG) return true;
    return document.querySelector('meta[name="lixity-debug"]')?.content === 'true';
  }
  var isDebug = (function () {
    try {
      var saved = localStorage.getItem(KEY);
      if (saved === '1') return true;
      if (saved === '0') return false;
    } catch (_) { return debugDefault(); }
    return debugDefault();
  })();

  var MAX_BUFFER = 100;
  var buffer = [];

  function sanitizeArg(arg) {
    if (typeof arg === 'string') return arg.replace(/[?#][^\s]*/g, '');
    if (arg && typeof arg === 'object') {
      try { return JSON.stringify(arg).slice(0, 300); } catch (_) { return '[object]'; }
    }
    return String(arg);
  }

  function record(level, args) {
    if (buffer.length >= MAX_BUFFER) buffer.shift();
    var text = args.filter(function (a) { return a !== undefined; }).map(sanitizeArg).join(' ').slice(0, 500);
    buffer.push({ts: new Date().toISOString(), level: level, message: text});
  }

  function write(level, args) {
    record(level, args);
    if (typeof console[level] === 'function') console[level]('[Lixity:' + level + ']', ...args);
  }

  function diagnosticId() {
    try {
      var key = 'lixity_diagnostic_id';
      var id = sessionStorage.getItem(key);
      if (id) return id;
      var bytes = crypto.getRandomValues(new Uint8Array(8));
      id = Array.from(bytes, byte => byte.toString(16).padStart(2, '0')).join('');
      sessionStorage.setItem(key, id);
      return id;
    } catch (_) { return null; }
  }

  window.LixityLog = {
    isDebug: function () { return isDebug; },
    setDebug: function (enable) {
      isDebug = Boolean(enable);
      try { localStorage.setItem(KEY, isDebug ? '1' : '0'); }
      catch (_) { record('warn', ['Debug setting applies to this page only']); }
    },
    debug: function (...args) { if (isDebug) write('debug', args); },
    info: function (...args) { if (isDebug) write('info', args); },
    perf: function (operation, durationMs, details) {
      if (!isDebug) return;
      write('debug', [operation + ' (' + Number(durationMs).toFixed(1) + 'ms)', details]);
    },
    warn: function (...args) { write('warn', args); },
    error: function (...args) { write('error', args); },
    audioClient: async function (event, correlation) {
      var workspace = document.body?.dataset;
      if (workspace?.readOnly !== 'false' || workspace.speechCapable !== 'true' ||
          !/^\/(?:w\/[a-f0-9]{32}\/)?api$/.test(workspace.api || '') || !/^https?:$/.test(location.protocol)) return;
      var payload = {event: event};
      if (typeof correlation === 'string' && /^[a-f0-9]{16}$/.test(correlation)) payload.diagnostic_id = correlation;
      var endpoint = new URL(workspace.api + '/audio-client-diagnostic', location.origin);
      // WebKit sends Origin: null on a no-referrer POST in same-origin mode.
      // Pin the URL to this origin and use normal CORS mode to preserve Origin.
      try {
        var response = await window.LixityComponents.request(endpoint, {
          method: 'POST', mode: 'cors', credentials: 'same-origin', redirect: 'error', referrerPolicy: 'no-referrer', keepalive: true, silentLog: true,
          headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload)
        });
        if (!response.ok) record('warn', ['Audio diagnostic rejected']);
      } catch (_) {
        record('warn', ['Audio diagnostic unavailable']);
      }
    },
    event: function (name, fields) {
      if (!isDebug) return;
      var parts = ['event=' + name];
      var id = diagnosticId();
      if (id) parts.push('id=' + id);
      Object.keys(fields || {}).sort().forEach(function (key) {
        var value = fields[key];
        if (value === null || value === undefined) return;
        parts.push(key + '=' + (typeof value === 'string' && /[\s="]/.test(value) ? JSON.stringify(value) : String(value)));
      });
      write('debug', [parts.join(' ')]);
    },
    api: function (method, url, durationMs, status) {
      if (!isDebug) return;
      var route = String(url).split(/[?#]/, 1)[0];
      var message = method + ' ' + route + ' -> ' + status + ' (' + Number(durationMs).toFixed(1) + 'ms)';
      write(status >= 400 ? 'error' : 'debug', ['API', message]);
    },
    recent: function (limit) {
      if (typeof limit === 'number' && limit >= 0) {
        return limit === 0 ? [] : buffer.slice(-limit);
      }
      return buffer.slice();
    },
    clearRecent: function () {
      buffer.length = 0;
    }
  };
  window.setLixityDebug = window.LixityLog.setDebug;
})();
