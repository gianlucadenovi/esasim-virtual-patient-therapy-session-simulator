// ── EsaSim block ──────────────────────────────────────────────────────
// Virtual patient transcript or log (ws-virtual-patient-transcript-or-log) · version 4 · view, JavaScript: function render(ctx)
// A dialog beside the virtual patient call: the live transcript (who said what, affect, interruptions) or the session's log and checklist
// Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
// Saved: 2026-12-07
//
// Inputs   ctx.input("id") gives { files, stream }; ctx.rows("id"), ctx.json("id"), ctx.text("id")
//   live        Stream                    Live · The session block's telemetry (channels transcript, log, patient)
// Settings ctx.params.key
//   mode        select    Shows = "Transcript" of Transcript | Log
// EsaSim rewrites these lines from the block's definition each time it is saved: change the definition, not them.
// ── end of EsaSim block header ────────────────────────────────────────

/* Virtual patient · Transcript or Log: a dialog beside the call.
 * Transcript: the session as it happens (channel transcript), who said what, the patient's affect, where you cut in;
 * Copy and Download (Markdown). Log: what the session block does (channel log), with its steps and timings. */
function render(ctx) {
  var P = ctx.params, mode = String(P.mode || 'Transcript').toLowerCase().indexOf('log') === 0 ? 'log' : 'transcript';
  ctx.keepAcrossRuns(true);
  ctx.el.innerHTML = '<style>'
    + '.vp{position:absolute;inset:0;display:flex;flex-direction:column;font:13px/1.4 system-ui,-apple-system,"Segoe UI",sans-serif}'
    + '.vp .hd{display:flex;align-items:center;gap:8px;padding:8px 10px;border-bottom:1px solid var(--line,#2a2f3a)}.vp .hd b{flex:1}'
    + '.vp .hd button{border:1px solid var(--line,#2a2f3a);background:transparent;color:inherit;border-radius:7px;padding:3px 9px;cursor:pointer;font:inherit;font-size:12px}'
    + '.vp .bd{flex:1;overflow:auto;padding:10px 12px}.vp .ln{margin:0 0 9px}.vp .ln .w{font-size:11px;opacity:.65}.vp .ln.me .w{color:#60a5fa;opacity:1}'
    + '.vp .ln .cut{color:#ef4444;font-size:11px}.vp .lg{font:11.5px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace;white-space:pre-wrap;word-break:break-word;margin:0 0 2px}'
    + '.vp .lg .t{opacity:.55;margin-right:6px}.vp .lg.err{color:#ef4444}.vp .lg.ok{color:#22c55e}.vp .empty{opacity:.6;padding:20px;text-align:center}'
    + '</style><div class="vp"><div class="hd"><b>' + (mode === 'log' ? 'Session log' : 'Transcript') + '</b>'
    + (mode === 'log' ? '<label style="font-size:12px"><input type="checkbox" class="fol" checked> follow</label>' : '')
    + '<button class="cp">Copy</button><button class="dl">Download</button></div><div class="bd"><div class="empty">' + (mode === 'log' ? 'The log of the session appears here.' : 'The conversation appears here as it happens.') + '</div></div></div>';
  var bd = ctx.el.querySelector('.bd'), seen = {}, lines = [], byRid = {};
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function mmss(t) { return t == null ? '' : ('0' + Math.floor(t / 60)).slice(-2) + ':' + ('0' + Math.floor(t % 60)).slice(-2); }
  function addTranscript(d) {
    var key = d.rid && d.who === 'patient' ? 'p' + d.rid : 'x' + lines.length;
    var rec = byRid[key];
    if (!rec || !d.update) { rec = { el: document.createElement('div') }; byRid[key] = rec; lines.push(rec); bd.appendChild(rec.el); }
    rec.d = d;
    rec.el.className = 'ln' + (d.who === 'trainee' ? ' me' : '');
    rec.el.innerHTML = '<div class="w">' + esc(mmss(d.t)) + ' · ' + esc(d.who === 'trainee' ? 'You' : d.name) + (d.affect ? ' · ' + esc(d.affect.emotion) + ' ' + (+d.affect.intensity).toFixed(1) : '') + (d.picture ? ' · shared a picture' : '') + (d.via === 'typed' ? ' · typed' : '') + '</div>'
      + esc(d.interrupted ? (d.heard || '') : d.text) + (d.interrupted ? ' <span class="cut">— you cut in' + (d.text && d.text !== d.heard ? ' (not heard: ' + esc(String(d.text).slice((d.heard || '').length).trim()) + ')' : '') + '</span>' : '');
  }
  function addLog(it) {
    var d = it.data || {}, txt = String(d.text || ''), el = document.createElement('div');
    el.className = 'lg' + (/error|failed|traceback|could not/i.test(txt) ? ' err' : /ready|done|on disk/i.test(txt) ? ' ok' : '');
    el.innerHTML = '<span class="t">' + esc(new Date((it.t || Date.now() / 1000) * 1000).toLocaleTimeString()) + '</span>' + esc(txt);
    lines.push({ el: el, d: { text: txt, t: it.t } }); bd.appendChild(el);
  }
  function update() {
    var any = false;
    [ctx.input('live') || {}].forEach(function (x) {
      (x.stream || []).forEach(function (it) {
        var k = it.id != null ? it.id : it.t + '|' + JSON.stringify(it.data).length; if (seen[k]) return; seen[k] = 1;
        if (it.channel === 'log' && it.data && /^GPUs measured:/.test(String(it.data.text || ''))) {   // a new session begins: start clean
          lines = []; byRid = {};
          bd.innerHTML = '';
        }
        if (mode === 'log' && it.channel === 'log') { if (!any && bd.querySelector('.empty')) bd.innerHTML = ''; addLog(it); any = true; }
        if (mode === 'log' && it.channel === 'patient' && it.data && it.data.type === 'checklist') {
          var st = (it.data.steps || []).filter(function (s) { return s.state === 'doing' || s.state === 'error'; })[0];
          if (st) { if (bd.querySelector('.empty')) bd.innerHTML = ''; addLog({ t: it.t, data: { text: '[' + st.label + '] ' + (st.detail || st.state) } }); any = true; }
        }
        if (mode === 'transcript' && it.channel === 'transcript') { if (bd.querySelector('.empty')) bd.innerHTML = ''; addTranscript(it.data || {}); any = true; }
      });
    });
    var fol = ctx.el.querySelector('.fol');
    if (any && (!fol || fol.checked)) bd.scrollTop = bd.scrollHeight;
  }
  function asText() {
    if (mode === 'log') return lines.map(function (l) { return new Date((l.d.t || 0) * 1000).toLocaleTimeString() + '  ' + l.d.text; }).join('\n');
    return '# Session transcript\n\n' + lines.map(function (l) {
      var d = l.d, who = d.who === 'trainee' ? 'Therapist' : d.name, said = d.interrupted ? (d.heard || '') + ' — *(interrupted)*' : d.text;
      return '**' + mmss(d.t) + ' · ' + who + '**' + (d.affect ? ' *[' + d.affect.emotion + ']*' : '') + ': ' + said;
    }).join('\n\n') + '\n';
  }
  ctx.el.querySelector('.cp').onclick = function () {
    var t = asText(), b = this;
    function done(ok) { b.textContent = ok ? 'Copied' : 'Select and copy'; setTimeout(function () { b.textContent = 'Copy'; }, 1800); }
    function viaBox() {                          // the frame may not be given the clipboard API: the old way works there
      var ta = document.createElement('textarea'); ta.value = t; ta.setAttribute('readonly', '');
      ta.style.cssText = 'position:fixed;left:-9999px;top:0;opacity:0'; document.body.appendChild(ta);
      ta.select(); ta.setSelectionRange(0, t.length);
      var ok = false; try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
      document.body.removeChild(ta);
      if (!ok) {                                  // last resort: select the text in the panel so Ctrl+C copies it
        var r = document.createRange(); r.selectNodeContents(bd); var s = window.getSelection(); s.removeAllRanges(); s.addRange(r);
      }
      done(ok);
    }
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(t).then(function () { done(true); }, viaBox);
    else viaBox();
  };
  ctx.el.querySelector('.dl').onclick = function () { ctx.save(mode === 'log' ? 'session-log.txt' : 'transcript.md', new Blob([asText()], { type: mode === 'log' ? 'text/plain' : 'text/markdown' })); };
  ctx.on('update', update); update();
  ctx.status('');
}
