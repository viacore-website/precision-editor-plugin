// The editor bar on every page of the live preview (added by router.php).
// Shows what Claude is doing, refreshes the page when the website files change (and says so),
// lets the person click a part of the page to say "change this", undo the last edit, and ask
// Claude to send changes to Kyle to go live. Passes script errors on the page to Claude, and says
// so when a contact form "sends" (router.php makes forms only pretend to send in the preview).
(function () {
  'use strict'
  var cfg = window.__PRECISION_EDITOR__ || {}
  if (window.top !== window || !document.body) return
  var secret = cfg.secret || ''
  var lastToken = null
  var selecting = false
  var state = {}
  var narrow = function () { return window.innerWidth <= 520 }
  var store = {
    get: function (k) { try { return sessionStorage.getItem(k) } catch (e) { return null } },
    set: function (k, v) { try { sessionStorage.setItem(k, v) } catch (e) {} },
    del: function (k) { try { sessionStorage.removeItem(k) } catch (e) {} },
  }

  // Keep the scroll position across the automatic refreshes.
  var saved = store.get('pe-scroll:' + location.pathname)
  var refreshed = store.get('pe-refreshed') === location.pathname
  store.del('pe-scroll:' + location.pathname)
  store.del('pe-refreshed')
  if (saved) {
    // The site scrolls smoothly; jump instead, and again once late images have pushed things down.
    var jump = function () { window.scrollTo({ top: +saved, behavior: 'instant' }) }
    window.addEventListener('load', function () { jump(); setTimeout(jump, 400) })
  }

  var host = document.createElement('div')
  host.id = 'precision-editor-bar'
  host.style.cssText = 'position:fixed;left:50%;bottom:12px;transform:translateX(-50%);z-index:2147483647;max-width:calc(100vw - 16px)'
  var shadow = host.attachShadow({ mode: 'open' })
  var FONT = 'font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;'
  shadow.innerHTML =
    '<style>' +
    ':host{all:initial}' +
    '.bar{' + FONT + 'font-size:14px;line-height:1.3;display:flex;align-items:center;gap:10px;' +
    'background:#1f1f1f;color:#f2f2f2;border-radius:14px;padding:8px 10px 8px 14px;box-shadow:0 8px 28px rgba(0,0,0,.35);white-space:nowrap}' +
    '.dot{width:9px;height:9px;border-radius:50%;background:#3fb27f;flex:none}' +
    '.busy .dot{background:#f0b03a;animation:pulse 1s infinite}' +
    '.off .dot{background:#8a8a8a}' +
    '@keyframes pulse{50%{opacity:.35}}' +
    '.label{display:flex;flex-direction:column;min-width:0}' +
    '.status{font-weight:600}.change{font-size:12px;color:#b8b8b8;max-width:240px;overflow:hidden;text-overflow:ellipsis}' +
    'button{' + FONT + 'font-size:13px;border-radius:9px;padding:7px 12px;cursor:pointer;border:1px solid #4a4a4a;background:#2c2c2c;color:#f2f2f2}' +
    'button:hover{background:#383838}button.on{background:#2d5bd7;border-color:#2d5bd7}' +
    'button.primary{background:#f2f2f2;color:#1a1a1a;border-color:#f2f2f2;font-weight:600}button.primary:hover{background:#dcdcdc}' +
    'button.dim{opacity:.45}button.dim:hover{background:#2c2c2c}' +
    '.toast,.tip{' + FONT + 'position:absolute;bottom:calc(100% + 8px);left:50%;transform:translateX(-50%);background:#1f1f1f;color:#f2f2f2;' +
    'border-radius:10px;padding:9px 12px;font-size:13px;line-height:1.4;white-space:normal;width:max-content;max-width:min(360px,calc(100vw - 24px));box-shadow:0 6px 20px rgba(0,0,0,.3);display:none}' +
    '.tip{background:#2d5bd7}.tip button{margin-top:8px;display:block;background:#fff;color:#1a1a1a;border-color:#fff;font-weight:600}' +
    '.status{max-width:260px;overflow:hidden;text-overflow:ellipsis}' +
    '@media (max-width:520px){.bar{gap:6px;padding:6px 6px 6px 10px}.change{display:none}.status{font-size:12px;max-width:120px}' +
    '.off .change{display:block;white-space:normal;max-width:130px;font-size:11px}' +
    'button{padding:6px 9px;font-size:12px;min-height:40px}}' +
    '</style>' +
    '<div class="tip" id="tip"></div>' +
    '<div class="toast" id="toast" role="status"></div>' +
    '<div class="bar off" id="bar"><span class="dot"></span>' +
    '<span class="label"><span class="status" id="status">Connecting…</span><span class="change" id="change"></span></span>' +
    '<button id="select" class="primary" title="Click any words or photo on the page, then tell Claude what it should be">Select</button>' +
    '<button id="undo" title="Ask Claude to put back your last edit (it checks with you first)">Undo</button>' +
    '<button id="preview" title="Puts your saved edits on the preview site, where Kyle and colleagues can see them (not live)">Send to preview site</button>' +
    '<button id="send" title="Claude asks which changes go live and shows you the note for Kyle first; nothing is sent until you say yes">Go live</button></div>'
  document.documentElement.appendChild(host)

  var $ = function (id) { return shadow.getElementById(id) }
  var toastTimer
  function toast(text, ms) {
    var t = $('toast'); t.textContent = text; t.style.display = 'block'
    clearTimeout(toastTimer); toastTimer = setTimeout(function () { t.style.display = 'none' }, ms || 6000)
  }
  function hideToast() { clearTimeout(toastTimer); $('toast').style.display = 'none' }

  // A one-time tip, so a first-timer knows what the bar is for.
  function showTip(approver) {
    var seen = null
    try { seen = localStorage.getItem('pe-tip-seen') } catch (e) {}
    if (seen) return
    var tip = $('tip')
    var tap = ('ontouchstart' in window) ? 'tap' : 'click'
    tip.innerHTML = '<b>This is your copy of the website.</b> Your edits show up here straight away, and only you ' +
      'see them until you press <b>Send to preview site</b>. Nothing goes live until you ask and ' + approver +
      ' approves it.<br>To change something, ' + tap + ' <b>Select</b>, then ' + tap +
      ' the words or photo on the page.' +
      '<button id="tip-ok">Got it</button>'
    tip.style.display = 'block'
    shadow.getElementById('tip-ok').addEventListener('click', function () {
      tip.style.display = 'none'
      try { localStorage.setItem('pe-tip-seen', '1') } catch (e) {}
    })
  }

  function call(name, body) {
    return fetch('/__editor/' + name, {
      method: body ? 'POST' : 'GET',
      headers: { 'X-Editor-Secret': secret, 'Content-Type': 'application/json' },
      body: body ? JSON.stringify(body) : undefined,
      cache: 'no-store',
    }).then(function (r) { return r.ok ? r.json() : Promise.reject(r.status) })
  }

  var failures = 0, connected = false, pressedUntil = 0
  function why(button) {
    if (!connected) return "Claude isn't connected. In the chat, type: open the preview again"
    if (button === 'select') return ''
    if (Date.now() < pressedUntil) return 'Claude is on it - see the chat'
    if (state.busy) return 'Claude is still working - wait a moment'
    if (!state.change && button === 'undo') return 'Nothing to undo yet'
    return ''
  }
  function setConnected(on) {
    connected = on
    ;['select', 'undo', 'preview', 'send'].forEach(function (b) { $(b).classList.toggle('dim', !!why(b)) })
  }
  function poll() {
    call('state').then(function (s) {
      if (!s || !s.connected) return Promise.reject('not connected')
      failures = 0
      store.del('pe-reconnect')
      var first = lastToken === null
      state = s
      $('bar').className = 'bar' + (s.busy ? ' busy' : '')
      $('status').textContent = s.busy ? (s.step || 'Claude is working…') : 'Your copy'
      $('change').textContent = s.change ? 'Working on: ' + s.change : 'Only you see this. Tell Claude what to change.'
      $('send').textContent = 'Go live'
      setConnected(true)
      $('send').title = why('send') || 'Claude asks which changes go live and shows you the note for ' + (s.approver || 'Kyle') + ' first; nothing is sent until you say yes'
      if (first) {
        if (refreshed) toast('Updated ✓', 2500)
        else showTip(s.approver || 'Kyle')
      }
      if (!first && s.token !== lastToken) {
        store.set('pe-scroll:' + location.pathname, String(window.scrollY))
        store.set('pe-refreshed', location.pathname)
        location.reload()
        return
      }
      lastToken = s.token
    }).catch(function (err) {
      failures++
      // A new Claude session has a new key: reload once to pick it up from the preview server.
      var last = +(store.get('pe-reconnect') || 0)
      if (err === 403 && failures >= 2 && Date.now() - last > 15000) {
        store.set('pe-reconnect', String(Date.now()))
        store.set('pe-scroll:' + location.pathname, String(window.scrollY))
        $('status').textContent = 'Reconnecting…'
        location.reload()
        return
      }
      if (failures < 2 && !last) return            // a moment's hiccup: don't alarm anyone yet
      $('bar').className = 'bar off'
      $('status').textContent = "Claude isn't connected"
      $('change').textContent = 'In the chat, type: open the preview again'
      setConnected(false)
    }).then(function () {
      setTimeout(poll, failures > 5 ? 5000 : 1200)     // back off when Claude is not there
    })
  }
  poll()

  // ---- Select: click a part of the page --------------------------------------------------
  var outline = document.createElement('div')
  outline.style.cssText = 'position:fixed;pointer-events:none;border:2px solid #2d5bd7;border-radius:4px;background:rgba(45,91,215,.08);z-index:2147483646;display:none'
  var tag = document.createElement('div')
  tag.style.cssText = 'position:fixed;pointer-events:none;background:#2d5bd7;color:#fff;font:12px -apple-system,Segoe UI,sans-serif;padding:2px 6px;border-radius:4px;z-index:2147483646;display:none'
  document.documentElement.appendChild(outline)
  document.documentElement.appendChild(tag)

  function bgUrl(el) {
    var cs = getComputedStyle(el)
    var all = cs.backgroundImage + ' ' + getComputedStyle(el, '::before').backgroundImage + ' ' +
      getComputedStyle(el, '::after').backgroundImage
    var m = all.match(/url\((["']?)(.*?)\1\)/)
    return m ? m[2].replace(location.origin, '') : ''
  }
  var TEXT = 'h1,h2,h3,h4,h5,h6,p,li,a,button,blockquote,td,th,figcaption,label'
  function pick(el) {
    if (!el || el === host || host.contains(el) || el === document.body || el === document.documentElement) return null
    var img = el.closest('img, picture') || (el.tagName === 'IMG' ? el : null)
    if (img) return img.tagName === 'PICTURE' ? (img.querySelector('img') || img) : img
    var text = el.closest(TEXT)
    if (text) return text
    // a banner or tile whose photo is a CSS background (often on a parent of what was clicked)
    for (var n = el, i = 0; n && n !== document.body && i < 6; n = n.parentElement, i++) {
      if (bgUrl(n)) return n
    }
    // a big block (a whole section) is too vague to change
    if ((el.innerText || '').length > 600) return null
    return el
  }
  function kindOf(el) {
    var t = el.tagName
    if (t === 'IMG') return 'photo'
    if (/^H[1-6]$/.test(t)) return 'heading'
    if (t === 'P' || t === 'BLOCKQUOTE') return 'paragraph'
    if (t === 'LI') return 'list item'
    if (t === 'A') return 'link'
    if (t === 'BUTTON') return 'button'
    if (bgUrl(el)) return 'photo'
    return 'text'
  }
  function cssPath(el) {
    var parts = []
    for (var n = el; n && n.nodeType === 1 && parts.length < 6; n = n.parentElement) {
      if (n.id) { parts.unshift('#' + n.id); break }
      var i = 1, s = n
      while ((s = s.previousElementSibling)) if (s.tagName === n.tagName) i++
      parts.unshift(n.tagName.toLowerCase() + ':nth-of-type(' + i + ')')
    }
    return parts.join(' > ')
  }
  function imageOf(el) {
    if (el.tagName === 'IMG') return el.getAttribute('data-src') || el.getAttribute('src') || el.currentSrc || ''
    return bgUrl(el)
  }
  function show(el, target, x, y) {
    if (!el) {
      outline.style.display = 'none'
      if (target && selecting) {
        tag.textContent = 'Pick something smaller: a heading, words or a photo'
        tag.style.cssText += ';display:block;left:' + Math.min((x || 12) + 14, window.innerWidth - 300) + 'px;top:' + Math.max(0, (y || 12) - 28) + 'px'
      } else tag.style.display = 'none'
      return
    }
    var r = el.getBoundingClientRect()
    outline.style.cssText += ';display:block;left:' + (r.left - 3) + 'px;top:' + (r.top - 3) + 'px;width:' + (r.width + 6) + 'px;height:' + (r.height + 6) + 'px'
    tag.textContent = kindOf(el).replace(/^\w/, function (c) { return c.toUpperCase() })
    tag.style.cssText += ';display:block;left:' + (r.left - 3) + 'px;top:' + Math.max(0, r.top - 24) + 'px'
  }
  function setSelecting(on) {
    selecting = on
    $('select').className = on ? 'on' : 'primary'
    $('select').textContent = on ? (narrow() ? 'Stop' : 'Click something… (Esc to stop)') : 'Select'
    if (on && narrow()) toast('Tap the words or photo you want to change.', 4000)
    document.documentElement.style.cursor = on ? 'crosshair' : ''
    if (on) { if (!narrow()) hideToast(); $('tip').style.display = 'none' } else show(null)
  }
  document.addEventListener('mousemove', function (e) { if (selecting) show(pick(e.target), e.target, e.clientX, e.clientY) }, true)

  function choose(target) {
    var el = pick(target)
    if (!el) { toast('That is a whole section. Click the heading, the words or the photo you mean.'); return }
    swallowUntil = Date.now() + 800
    var menu = !!el.closest('#site-nav, header, .navbar, nav:not([aria-label*="readcrumb"]):not(.breadcrumb)')
    var shared = menu || !!el.closest('footer, .footer, #footer')
    var words = (el.innerText || '').trim()
    var what = kindOf(el) + (words ? ' "' + (words.length > 40 ? words.slice(0, 40) + '…' : words) + '"' : '')
    setSelecting(false)
    call('request', {
      kind: 'select', page: location.pathname, element: kindOf(el),
      text: (el.innerText || el.getAttribute('alt') || '').slice(0, 120),
      image: imageOf(el), where: cssPath(el), shared: shared, menu: menu,
    }).then(function () {
      toast(menu
        ? 'Got it: the ' + what + ' in the menu. The menu is the same on every page, so it changes everywhere. Now type in the chat box what it should be, and press Enter.'
        : 'Got it: the ' + what + '. Now type in the chat box what it should be instead, and press Enter.', 9000)
    }).catch(function () { toast("Claude didn't get that. In the chat, type: open the preview again. Then try once more.") })
  }

  // While selecting (and for a moment after a pick, so a double-click cannot follow a link or press a
  // site button), presses on the page go to the Select tool only. On a touch screen the tap itself picks.
  var swallowUntil = 0
  function ours(e) { return host.contains(e.target) || e.composedPath().indexOf(host) !== -1 }
  ;['pointerdown', 'mousedown', 'mouseup', 'pointerup', 'touchstart', 'touchend', 'dblclick', 'auxclick', 'submit'].forEach(function (type) {
    document.addEventListener(type, function (e) {
      if ((selecting || Date.now() < swallowUntil) && !ours(e)) {
        e.preventDefault(); e.stopPropagation()
        if (selecting && type === 'pointerup' && e.pointerType === 'touch') choose(e.target)
      }
    }, true)
  })
  document.addEventListener('keydown', function (e) { if (selecting && e.key === 'Escape') setSelecting(false) }, true)
  document.addEventListener('click', function (e) {
    if (ours(e)) return
    if (!selecting) {
      if (Date.now() < swallowUntil) { e.preventDefault(); e.stopPropagation() }
      return
    }
    e.preventDefault(); e.stopPropagation()
    choose(e.target)
  }, true)

  function blocked(button) {
    var reason = why(button)
    if (reason) toast(reason)
    return !!reason
  }
  $('select').addEventListener('click', function () { if (!blocked('select')) setSelecting(!selecting) })

  // Script errors on this page go to Claude (site check lists them); a pretend form send gets a toast.
  var sentErrors = 0, formsSeen = 0
  setInterval(function () {
    var errs = window.__peErrors || []
    if (errs.length > sentErrors && secret) {
      var fresh = errs.slice(sentErrors)
      sentErrors = errs.length
      call('errors', { page: location.pathname, errors: fresh }).catch(function () {})
    }
    if ((window.__peFormSent || 0) > formsSeen) {
      formsSeen = window.__peFormSent
      toast('Preview: the form works. Nothing was sent to the office (forms only send for real on the live site).', 8000)
    }
  }, 1500)
  $('undo').addEventListener('click', function () {
    if (blocked('undo')) return
    pressedUntil = Date.now() + 8000; setConnected(true)
    call('request', { kind: 'undo', page: location.pathname })
      .then(function () { toast('Asked Claude to put back your last edit. It will check with you first.') })
      .catch(function () { toast("Claude didn't get that. In the chat, type: open the preview again.") })
  })
  $('preview').addEventListener('click', function () {
    if (blocked('preview')) return
    pressedUntil = Date.now() + 8000; setConnected(true)
    call('request', { kind: 'preview', page: location.pathname })
      .then(function () { toast('Sending your saved edits to the preview site. Claude gives you the link when it is up.', 8000) })
      .catch(function () { toast("Claude didn't get that. In the chat, type: open the preview again.") })
  })
  $('send').addEventListener('click', function () {
    if (blocked('send')) return
    pressedUntil = Date.now() + 8000; setConnected(true)
    call('request', { kind: 'send', page: location.pathname })
      .then(function () { toast('Claude will ask which changes should go live and show you the note for ' + (state.approver || 'Kyle') + ' first. Nothing is sent until you say yes.', 8000) })
      .catch(function () { toast("Claude didn't get that. In the chat, type: open the preview again.") })
  })
})()
