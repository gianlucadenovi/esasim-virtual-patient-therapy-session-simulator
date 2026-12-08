// ── EsaSim block ──────────────────────────────────────────────────────
// Virtual patient call (ws-virtual-patient) · version 48 · view, JavaScript: function render(ctx)
// The whole video call with the virtual patient: lobby, a checklist while it gets ready, the patient with lip sync, your camera picture-in-picture and the call controls
// Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
// Saved: 2026-12-07
//
// Inputs   ctx.input("id") gives { files, stream }; ctx.rows("id"), ctx.json("id"), ctx.text("id")
//   live        Stream                    Live · The session block's telemetry (channels patient and camera_request), through a Telemetry block read every 0.2 s
// Settings ctx.params.key
//   session_node text      Session node = "session"
//   interrupt_ms number    Talk over the patient for (ms) = 350
// EsaSim rewrites these lines from the block's definition each time it is saved: change the definition, not them.
// ── end of EsaSim block header ────────────────────────────────────────

/* Virtual patient call: the whole video call in one view.
 * Lobby (choose the patient) -> Start session (starts the run, opens your camera: the page asks you first with its own
 * camera button) -> a checklist while the session gets ready -> the call: the patient (a Rocketbox avatar with lip sync
 * from the Talking Avatar model, affect, gaze, blinks, nods), your camera picture-in-picture, and the controls of a
 * video call: microphone, camera, share a picture, record, captions, chat, settings, end.
 * Live data: the session block's telemetry (channels patient and camera_request). Assets: avatar/female.glb,
 * avatar/male.glb, avatar/viseme-model.bin, avatar/vp-vendor.js (made by Maintenance · Make the face). */
function render(ctx) {
  var THREE = ctx.THREE, P = ctx.params, SAVED = ctx.state || {};
  ctx.keepAcrossRuns(true);
  var SESSION = String(P.session_node || 'session');
  var PATIENTS = [
    { key: 'Marco, 34 · low mood after losing his job', name: 'Marco', age: 34, line: 'Low mood since losing his job', avatar: 'male' },
    { key: 'Giulia, 27 · panic attacks', name: 'Giulia', age: 27, line: 'Panic attacks, avoids trains', avatar: 'female' },
    { key: 'Luca, 45 · anger, referred by his employer', name: 'Luca', age: 45, line: 'Anger, sent by his employer', avatar: 'male' },
    { key: 'Sara, 19 · social anxiety', name: 'Sara', age: 19, line: 'Social anxiety, very quiet', avatar: 'female' }];
  var choice = Object.assign({ patient: PATIENTS[0].key, language: 'English', difficulty: 'Ambivalent', model: 'Auto (fits the GPU)', face: 'Photo' }, SAVED.choice || {});
  var settings = Object.assign({ volume: 0.9, sensitivity: 12, endMs: 1000, selfView: true, captions: true, micId: '', camId: '' }, SAVED.settings || {});
  if (!settings.endMsV2) { settings.endMs = Math.max(1000, +settings.endMs || 0); settings.endMsV2 = true; }   // 0.7 s cut sentences in pieces
  function save() { ctx.saveState({ choice: choice, settings: settings }); }
  function patientOf(key) { return PATIENTS.filter(function (p) { return p.key === key; })[0] || PATIENTS[0]; }

  // ------------------------------------------------------------------ layout
  var CSS = '.vc{position:absolute;inset:0;display:flex;flex-direction:column;background:#0f1115;color:#e8eaf0;font:13px/1.35 system-ui,-apple-system,"Segoe UI",sans-serif;overflow:hidden;border-radius:10px;user-select:none}'
    + '.vc button{font:inherit;color:inherit}'
    + '.vc .top{display:flex;align-items:center;gap:10px;padding:8px 12px;font-size:12px;color:#aab1c2}'
    + '.vc .top b{color:#e8eaf0;font-size:13px}.vc .chip{padding:2px 8px;border-radius:999px;background:#1c2028;border:1px solid #2a2f3a}'
    + '.vc .rec{color:#ef4444;font-weight:700;display:none}.vc .sp{flex:1}'
    + '.vc .stage{position:relative;flex:1;min-height:0;margin:0 10px;border-radius:12px;overflow:hidden;background:#1b1f27}'
    + '.vc .stage canvas.main{position:absolute;inset:0;width:100%;height:100%;display:block}.vc .stage canvas.photo{position:absolute;inset:0;width:100%;height:100%;display:none}'
    + '.vc .tag{position:absolute;left:12px;bottom:12px;display:flex;align-items:center;gap:7px;padding:4px 10px;border-radius:8px;background:rgba(0,0,0,.55);font-size:12px}'
    + '.vc .tag i{width:8px;height:8px;border-radius:50%;background:#64748b;display:inline-block}'
    + '.vc .cap{position:absolute;left:50%;bottom:52px;transform:translateX(-50%);max-width:78%;text-align:center;font-size:16px;padding:6px 12px;border-radius:8px;background:rgba(0,0,0,.6);display:none}'
    + '.vc .you{position:absolute;left:50%;top:10px;transform:translateX(-50%);max-width:78%;text-align:center;font-size:12px;padding:3px 10px;border-radius:8px;background:rgba(0,0,0,.4);color:#cbd5e1;display:none}'
    + '.vc .pip{position:absolute;right:12px;bottom:12px;width:22%;min-width:150px;aspect-ratio:16/9;border-radius:10px;overflow:hidden;background:#0b0d12;box-shadow:0 6px 22px rgba(0,0,0,.5);border:2px solid #2a2f3a;cursor:grab;touch-action:none}'
    + '.vc .pip canvas{width:100%;height:100%;display:block;object-fit:cover}.vc .pip.talk{border-color:#22c55e}'
    + '.vc .pip .pn{position:absolute;left:6px;bottom:5px;font-size:11px;padding:1px 6px;border-radius:6px;background:rgba(0,0,0,.55)}'
    + '.vc .pip .off{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;color:#94a3b8;font-size:12px}'
    + '.vc .pip .lvl{position:absolute;right:6px;bottom:6px;width:8px;height:22px;border-radius:4px;background:rgba(255,255,255,.15);overflow:hidden}.vc .pip .lvl b{position:absolute;left:0;right:0;bottom:0;background:#22c55e}'
    + '.vc .bar{display:flex;justify-content:center;align-items:center;gap:8px;padding:10px}'
    + '.vc .memc{position:relative;display:flex;align-items:center;gap:8px}.vc .memc.old .ring{opacity:.45}'
    + '.vc .memc .ring{position:relative;display:flex;align-items:center;gap:5px;font-size:11px;color:#aab1c2;font-variant-numeric:tabular-nums}'
    + '.vc .memc .ring svg{width:26px;height:26px;transform:rotate(-90deg)}.vc .memc .ring b{position:absolute;left:0;width:26px;text-align:center;font-size:9px;color:#e8eaf0;font-weight:600}'
    + '.vc .memc .dd{border:0;background:#1c2028;border:1px solid #2a2f3a;border-radius:999px;width:24px;height:24px;display:flex;align-items:center;justify-content:center;cursor:pointer;color:#aab1c2}'
    + '.vc .memc .dd svg{width:14px;height:14px;transition:transform .15s}.vc .memc.open .dd svg{transform:rotate(180deg)}'
    + '.vc .memp{position:absolute;top:34px;right:0;width:340px;max-width:90vw;max-height:70vh;overflow:auto;background:#161a22;border:1px solid #2a2f3a;border-radius:12px;box-shadow:0 14px 40px rgba(0,0,0,.55);padding:10px 12px;z-index:30;display:none;color:#e8eaf0}'
    + '.vc .memc.open .memp{display:block}.vc .memp h4{margin:8px 0 6px;font-size:11px;color:#8b93a7;text-transform:uppercase;letter-spacing:.05em;display:flex;justify-content:space-between}'
    + '.vc .memp h4:first-child{margin-top:0}.vc .memp .it{display:grid;grid-template-columns:1fr auto;gap:2px 10px;padding:4px 0;border-bottom:1px solid #1f2430;font-size:12px}'
    + '.vc .memp .it i{grid-column:1/3;height:4px;border-radius:2px;background:#232834;position:relative;overflow:hidden}.vc .memp .it i u{position:absolute;left:0;top:0;bottom:0;border-radius:2px}'
    + '.vc .memp .it span{color:#cbd5e1}.vc .memp .it b{font-weight:600;font-variant-numeric:tabular-nums}.vc .memp .it em{grid-column:1/3;font-style:normal;font-size:10.5px;color:#6b7383}.vc .memp .nt{font-size:11px;color:#8b93a7;margin-top:8px}'
    + '.vc .cb{position:relative;display:flex;align-items:center;justify-content:center;gap:6px;height:40px;min-width:40px;padding:0 12px;border-radius:999px;border:0;background:#232834;cursor:pointer}'
    + '.vc .cb:hover{background:#2c3241}.vc .cb.on{background:#e8eaf0;color:#111}.vc .cb.bad{background:#7f1d1d}.vc .cb.end{background:#dc2626;color:#fff;padding:0 18px}.vc .cb:disabled{opacity:.45;cursor:default}'
    + '.vc .cb svg{width:18px;height:18px}.vc .cb .car{width:14px;height:14px;opacity:.7;margin-left:-2px}'
    + '.vc .menu{position:absolute;bottom:56px;min-width:240px;max-width:320px;background:#1c2028;border:1px solid #2a2f3a;border-radius:10px;padding:6px;box-shadow:0 10px 30px rgba(0,0,0,.5);z-index:20;display:none}'
    + '.vc .menu .mi{display:block;width:100%;text-align:left;border:0;background:transparent;padding:7px 10px;border-radius:7px;cursor:pointer;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}'
    + '.vc .menu .mi:hover{background:#2a2f3a}.vc .menu .mi.sel::before{content:"✓ ";color:#22c55e}.vc .menu h4{margin:6px 10px 4px;font-size:11px;color:#8b93a7;font-weight:600;text-transform:uppercase;letter-spacing:.04em}'
    + '.vc .menu label{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:6px 10px}.vc .menu input[type=range]{width:120px}'
    + '.vc .side{position:absolute;top:0;right:0;bottom:0;width:320px;max-width:85%;background:#151821;border-left:1px solid #2a2f3a;display:none;flex-direction:column;z-index:10}'
    + '.vc .side .sh{display:flex;align-items:center;padding:10px 12px;font-weight:600;border-bottom:1px solid #2a2f3a}.vc .side .sh button{margin-left:auto;border:0;background:transparent;cursor:pointer;font-size:16px}'
    + '.vc .msgs{flex:1;overflow:auto;padding:10px;display:flex;flex-direction:column;gap:8px}'
    + '.vc .msg{max-width:88%;padding:7px 10px;border-radius:10px;background:#232834;user-select:text}.vc .msg.me{align-self:flex-end;background:#1e3a8a}.vc .msg .w{font-size:11px;color:#8b93a7;margin-bottom:2px}.vc .msg .cut{color:#fca5a5;font-size:11px}'
    + '.vc .compose{display:flex;gap:6px;padding:10px;border-top:1px solid #2a2f3a}.vc .compose input{flex:1;padding:8px 10px;border-radius:8px;border:1px solid #2a2f3a;background:#0f1115;color:#e8eaf0}'
    + '.vc .compose button{border:0;border-radius:8px;background:#2563eb;color:#fff;padding:0 12px;cursor:pointer}.vc .compose .att{background:#232834;display:flex;align-items:center}.vc .compose .att svg{width:16px;height:16px}'
    + '.vc .ov{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;background:rgba(10,12,16,.72);backdrop-filter:blur(4px);z-index:8}'
    + '.vc .card{width:min(560px,92%);max-height:92%;overflow:auto;background:#161a22;border:1px solid #2a2f3a;border-radius:14px;padding:18px 20px;box-shadow:0 20px 60px rgba(0,0,0,.5)}'
    + '.vc .card h2{margin:0 0 4px;font-size:18px}.vc .card .sub{color:#8b93a7;margin-bottom:14px}'
    + '.vc .pts{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:12px}.vc .pt{text-align:left;border:1px solid #2a2f3a;background:#1c2028;border-radius:10px;padding:9px 11px;cursor:pointer}'
    + '.vc .pt b{display:block;font-size:14px}.vc .pt span{color:#8b93a7;font-size:12px}.vc .pt.sel{border-color:#2563eb;background:#1a2440}'
    + '.vc .row{display:flex;gap:8px;margin-bottom:10px;align-items:center}.vc .row .lb{width:120px;color:#8b93a7}.vc .seg{display:flex;flex-wrap:wrap;gap:4px}.vc .seg button{border:1px solid #2a2f3a;background:#1c2028;border-radius:8px;padding:5px 10px;cursor:pointer}.vc .seg button.sel{border-color:#2563eb;background:#1a2440}'
    + '.vc .go{width:100%;margin-top:8px;height:44px;border:0;border-radius:10px;background:#2563eb;color:#fff;font-size:15px;font-weight:600;cursor:pointer}.vc .go:disabled{opacity:.5;cursor:default}'
    + '.vc .ck{display:flex;gap:6px;align-items:center;color:#c9cfdc;font-size:13px;cursor:pointer}'
    + '.vc select.dd{flex:1;min-width:0;background:#1c2028;color:inherit;border:1px solid #2a2f3a;border-radius:8px;padding:6px 8px;font:inherit}'
    + '.vc .note{color:#8b93a7;font-size:12px;margin-top:10px}.vc .err{color:#fca5a5;margin-top:8px}'
    + '.vc .steps{display:flex;flex-direction:column;gap:2px;margin:10px 0}.vc .st{display:grid;grid-template-columns:22px 1fr auto;gap:8px;align-items:start;padding:6px 4px;border-radius:8px}'
    + '.vc .st .ic{width:18px;height:18px;margin-top:1px;display:flex;align-items:center;justify-content:center;border-radius:50%;font-size:11px}'
    + '.vc .st.todo .ic{border:2px solid #3a4150}.vc .st.done .ic{background:#16a34a;color:#fff}.vc .st.error .ic{background:#dc2626;color:#fff}'
    + '.vc .st.doing .ic{border:2px solid #2563eb;border-top-color:transparent;animation:vcspin .8s linear infinite}.vc .st.doing{background:#1a2033}'
    + '.vc .st .d{color:#8b93a7;font-size:12px}.vc .st .s{color:#8b93a7;font-size:11px}.vc .pb{height:5px;border-radius:3px;background:#2a2f3a;overflow:hidden;margin-top:5px}.vc .pb b{display:block;height:100%;background:#2563eb;transition:width .4s}'
    + '@keyframes vcspin{to{transform:rotate(360deg)}}'
    + '.vc .ov.ask{align-items:flex-start;padding-top:96px;backdrop-filter:none}.vc .ov.ask .card{max-height:calc(100% - 110px)}'
    + '.vc .gate{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);z-index:9;border:0;border-radius:999px;padding:12px 20px;background:#2563eb;color:#fff;font-size:15px;font-weight:600;cursor:pointer;box-shadow:0 8px 30px rgba(37,99,235,.5)}'
    + '.vc .split{display:flex;gap:2px}.vc .split .cb.main{border-radius:999px 0 0 999px;padding:0 12px 0 14px}.vc .split .cb.more{border-radius:0 999px 999px 0;min-width:30px;padding:0 9px}'
    + '.vc .menu .meter{height:6px;border-radius:3px;background:#2a2f3a;margin:4px 10px 8px;overflow:hidden}.vc .menu .meter b{display:block;height:100%;width:0;background:#22c55e;transition:width .08s}'
    + '.vc .menu .sw{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:7px 10px;border-radius:7px;cursor:pointer}.vc .menu .sw:hover{background:#2a2f3a}'
    + '.vc .menu .sep{height:1px;background:#2a2f3a;margin:6px 4px}.vc .menu .dev{display:flex;align-items:center;gap:8px}.vc .menu .dev svg{width:15px;height:15px;flex:none;opacity:.8}'
    + '.vc .menu .hint{padding:4px 10px 8px;color:#8b93a7;font-size:11px;white-space:normal}'
    + '.vc .toast{position:absolute;left:50%;top:12px;transform:translateX(-50%);padding:6px 12px;border-radius:8px;background:#1c2028;border:1px solid #2a2f3a;z-index:30;display:none}';
  var IC = {
    mic: '<path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><line x1="12" y1="19" x2="12" y2="23"/>',
    micoff: '<line x1="1" y1="1" x2="23" y2="23"/><path d="M9 9v3a3 3 0 0 0 5.12 2.12M15 9.34V4a3 3 0 0 0-5.94-.6"/><path d="M17 16.95A7 7 0 0 1 5 12v-2m14 0v2a7 7 0 0 1-.11 1.23"/><line x1="12" y1="19" x2="12" y2="23"/>',
    cam: '<path d="M23 7l-7 5 7 5V7z"/><rect x="1" y="5" width="15" height="14" rx="2"/>',
    camoff: '<path d="M16 16v1a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2h2m5.66 0H14a2 2 0 0 1 2 2v3.34l1 1L23 7v10"/><line x1="1" y1="1" x2="23" y2="23"/>',
    pic: '<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/><path d="M21 15l-5-5L5 21"/>',
    rec: '<circle cx="12" cy="12" r="7"/>', cc: '<rect x="2" y="5" width="20" height="14" rx="2"/><path d="M10 10.5a2.5 2.5 0 1 0 0 3M17 10.5a2.5 2.5 0 1 0 0 3"/>',
    chat: '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
    gear: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>',
    end: '<path d="M10.68 13.31a16 16 0 0 0 3.41 2.6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7 2 2 0 0 1 1.72 2v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.42 19.42 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91" transform="rotate(135 12 12)"/>',
    car: '<polyline points="18 15 12 9 6 15"/>'
  };
  function svg(name, cls) { return '<svg class="' + (cls || '') + '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' + IC[name] + '</svg>'; }
  ctx.el.innerHTML = '<style>' + CSS + '</style><div class="vc">'
    + '<div class="top"><span class="rec">● REC</span><b class="ttl">Virtual patient</b><span class="chip clk">00:00</span><span class="chip lat" style="display:none"></span><span class="sp"></span><span class="chip mdl" style="display:none"></span></div>'
    + '<div class="stage"><canvas class="main"></canvas><canvas class="photo"></canvas><div class="you"></div><div class="cap"></div>'
    + '<div class="tag"><i></i><b class="nm">Patient</b><span class="tst"></span></div>'
    + '<div class="pip"><canvas></canvas><div class="off">Camera off</div><div class="pn">You</div><div class="lvl"><b></b></div></div>'
    + '<div class="side"><div class="sh">Chat and transcript<button class="x" title="Close">✕</button></div><div class="msgs"></div>'
    + '<div class="compose"><button class="att" title="Share a picture">' + svg('pic') + '</button><input placeholder="Type to the patient..." /><button class="snd">Send</button></div></div>'
    + '<div class="toast"></div></div>'
    + '<div class="bar">'
    + '<div class="split"><button class="cb main b-mic" title="Mute or unmute (M)">' + svg('mic') + '</button><button class="cb more b-micm" title="Microphone: device, level, sensitivity">' + svg('car') + '</button></div>'
    + '<div class="split"><button class="cb main b-cam" title="Camera on or off (V)">' + svg('cam') + '</button><button class="cb more b-camm" title="Camera: device, self-view">' + svg('car') + '</button></div>'
    + '<button class="cb b-pic" title="Share a picture">' + svg('pic') + '</button>'
    + '<button class="cb b-rec" title="Record the call">' + svg('rec') + '</button>'
    + '<button class="cb b-cc on" title="Captions">' + svg('cc') + '</button>'
    + '<button class="cb b-chat" title="Chat and transcript">' + svg('chat') + '</button>'
    + '<button class="cb b-set" title="Settings">' + svg('gear') + '</button>'
    + '<button class="cb end b-end" title="End the session">' + svg('end') + '<span>End</span></button>'
    + '<div class="menu m-mic"></div><div class="menu m-cam"></div><div class="menu m-pic"></div><div class="menu m-set"></div>'
    + '</div><input type="file" accept="image/*" class="file" hidden /></div>';
  var $ = function (s) { return ctx.el.querySelector(s); };
  var root = $('.vc'), stage = $('.stage'), canvas = $('canvas.main'), cap = $('.cap'), you = $('.you'), pip = $('.pip'), pipCanvas = pip.querySelector('canvas');
  var pg = pipCanvas.getContext('2d');

  // ------------------------------------------------------------------ memory monitor (top right)
  // Two rings, GPU VRAM and CPU RAM of the worker, green to red; the arrow opens each piece of the pipeline itemized.
  // From the session block (telemetry type memory, every 2 s); this browser's JavaScript heap from the page (Chrome).
  var memc = document.createElement('span'); memc.className = 'memc';
  memc.innerHTML = '<span class="ring r-gpu" title="GPU memory (VRAM) of the worker"></span><span class="ring r-ram" title="RAM of the worker"></span>'
    + '<button class="dd" title="Memory of each piece"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9l6 6 6-6"/></svg></button>'
    + '<div class="memp"></div>';
  $('.top').appendChild(memc);
  memc.querySelector('.dd').onclick = function (e) { e.stopPropagation(); memc.classList.toggle('open'); drawMem(); };
  memc.querySelector('.memp').onclick = function (e) { e.stopPropagation(); };
  ctx.el.addEventListener('click', function () { memc.classList.remove('open'); });
  var memLast = 0, memData = null;
  function heat(f) {                                     // green (0) to amber to red (1)
    f = Math.max(0, Math.min(1, f));
    var h = f < 0.6 ? 140 - f / 0.6 * 95 : 45 - (f - 0.6) / 0.4 * 45;
    return 'hsl(' + h.toFixed(0) + ',78%,' + (f < 0.6 ? 45 : 52) + '%)';
  }
  function ring(el, label, used, total) {
    if (!(total > 0)) { el.innerHTML = '<svg viewBox="0 0 36 36"><circle cx="18" cy="18" r="15" fill="none" stroke="#2a2f3a" stroke-width="4"/></svg><b>–</b>' + label; return; }
    var f = Math.max(0, Math.min(1, used / total)), C = 2 * Math.PI * 15;
    el.innerHTML = '<svg viewBox="0 0 36 36"><circle cx="18" cy="18" r="15" fill="none" stroke="#2a2f3a" stroke-width="4"/>'
      + '<circle cx="18" cy="18" r="15" fill="none" stroke="' + heat(f) + '" stroke-width="4" stroke-linecap="round" stroke-dasharray="' + (f * C).toFixed(1) + ' ' + C.toFixed(1) + '"/></svg>'
      + '<b>' + Math.round(f * 100) + '</b>' + label;
    el.title = label + ': ' + used.toFixed(1) + ' of ' + total.toFixed(1) + ' GB (' + Math.round(f * 100) + '%)';
  }
  function items(list, total) {
    return (list || []).map(function (it) {
      var gb = it.gb, f = total > 0 && gb != null ? Math.max(0, Math.min(1, gb / total)) : 0;
      return '<div class="it"><span>' + esc(it.name) + '</span><b>' + (gb == null ? '?' : gb.toFixed(2) + ' GB') + '</b>'
        + '<i><u style="width:' + (f * 100).toFixed(1) + '%;background:' + heat(f * 2.2) + '"></u></i>' + (it.note ? '<em>' + esc(it.note) + '</em>' : '') + '</div>';
    }).join('');
  }
  function drawMem() {
    var d = memData || {}, g = d.gpu || {}, r = d.ram || {};
    ring(memc.querySelector('.r-gpu'), 'VRAM', +g.used_gb || 0, +g.total_gb || 0);
    ring(memc.querySelector('.r-ram'), 'RAM', +r.used_gb || 0, +r.total_gb || 0);
    memc.classList.toggle('old', !!memLast && Date.now() - memLast > 8000);
    if (!memc.classList.contains('open')) return;
    var it = d.items || {}, pm = window.performance && performance.memory, h = '';
    if (!memData) h = '<div class="nt">Waiting for the session: the numbers come from the worker once it starts.</div>';
    else if (!d.title) h += '<h3 style="margin:4px 0 2px;font-size:13px">' + esc(d.host || 'Session worker') + '</h3>';
    else {
      if (d.title) h += '<h3 style="margin:4px 0 2px;font-size:13px">' + esc(d.title) + '</h3>';
      h += '<h4><span>GPU VRAM' + (g.name ? ' · ' + esc(String(g.name).replace(/^NVIDIA\s+(GeForce\s+)?/i, '')) : '') + '</span><span>' + (g.total_gb ? (+g.used_gb).toFixed(1) + ' / ' + (+g.total_gb).toFixed(1) + ' GB' : 'no GPU') + (g.util != null ? ' · ' + (+g.util).toFixed(0) + '% busy' : '') + '</span></h4>';
      h += items(it.gpu, +g.total_gb || 0) || '<div class="nt">Nothing measured yet.</div>';
      h += '<h4><span>CPU RAM</span><span>' + (r.total_gb ? (+r.used_gb).toFixed(1) + ' / ' + (+r.total_gb).toFixed(1) + ' GB' : '?') + '</span></h4>';
      h += items(it.ram, +r.total_gb || 0) || '<div class="nt">Nothing measured yet.</div>';
      (d.machines || []).forEach(function (m) {         // the patient's mind on another GPU or another worker
        if (m.host && memWorkers[m.host]) return;       // that worker reports itself (below)
        var mg = m.gpu || {}, mr = m.ram || {}, mi = m.items || {};
        h += '<h3 style="margin:10px 0 2px;font-size:13px">' + esc(m.title || m.host || 'Other worker') + '</h3>';
        h += '<h4><span>GPU VRAM' + (mg.name ? ' · ' + esc(String(mg.name).replace(/^NVIDIA\s+(GeForce\s+)?/i, '')) : '') + '</span><span>' + (mg.total_gb ? (+mg.used_gb).toFixed(1) + ' / ' + (+mg.total_gb).toFixed(1) + ' GB' : '?') + '</span></h4>';
        h += items(mi.gpu, +mg.total_gb || 0) || '<div class="nt">Nothing measured yet.</div>';
        if (mr.total_gb) h += '<h4><span>CPU RAM</span><span>' + (+mr.used_gb).toFixed(1) + ' / ' + (+mr.total_gb).toFixed(1) + ' GB</span></h4>' + items(mi.ram, +mr.total_gb || 0);
      });
    }
    Object.keys(memWorkers).forEach(function (host) {   // the other workers of the run, each as it reports itself
      var w = memWorkers[host];
      if (memData && memData.host === host) return;
      var age = Math.round((Date.now() - w._at) / 1000), gone = age > 10;
      h += '<h3 style="margin:12px 0 2px;font-size:13px' + (gone ? ';opacity:.6' : '') + '">' + esc(w.title || host) + (gone ? ' <span style="font-weight:400">(last report ' + age + ' s ago)</span>' : '') + '</h3>';
      (w.gpus || []).forEach(function (g) {
        h += '<h4><span>GPU ' + g.index + ' · ' + esc(String(g.name || '').replace(/^NVIDIA\s+(GeForce\s+)?/i, '')) + (g.mind ? ' · patient\'s mind' : '') + '</span><span>' + (+g.used_gb).toFixed(1) + ' / ' + (+g.total_gb).toFixed(1) + ' GB' + (g.util != null ? ' · ' + (+g.util).toFixed(0) + '% busy' : '') + '</span></h4>';
        h += items(g.items, +g.total_gb || 0);
      });
      if (!(w.gpus || []).length) { h += '<div class="nt">Not used by this session: nothing of it runs there.</div>'; return; }
      var wr = w.ram || {};
      if (wr.total_gb) h += '<h4><span>CPU RAM</span><span>' + (+wr.used_gb).toFixed(1) + ' / ' + (+wr.total_gb).toFixed(1) + ' GB</span></h4>' + items(w.ram_items, +wr.total_gb || 0);
    });
    if (pm && pm.jsHeapSizeLimit) h += '<h4><span>This browser</span><span></span></h4>' + items([{ name: 'This page (JavaScript)', gb: pm.usedJSHeapSize / 1e9, note: 'its GPU use (Whisper here, the video) is not visible to a page' }], pm.jsHeapSizeLimit / 1e9);
    h += '<div class="nt">Whisper, Kokoro and the face: what each took as it loaded. The patient\'s mind: its own process. Updated every 2 s' + (memLast ? ' · ' + Math.round((Date.now() - memLast) / 1000) + ' s ago' : '') + '.</div>';
    memc.querySelector('.memp').innerHTML = h;
  }
  function showMem(d) { memData = d; memLast = Date.now(); drawMem(); }
  var memWorkers = {};
  function showWorkerMem(d) { if (!d.host) return; d._at = Date.now(); memWorkers[d.host] = d; drawMem(); }
  drawMem();
  setInterval(drawMem, 2000);
  function toast(t, ms) { var e = $('.toast'); e.textContent = t; e.style.display = 'block'; clearTimeout(e._t); e._t = setTimeout(function () { e.style.display = 'none'; }, ms || 3000); }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }

  // ------------------------------------------------------------------ vendor (GLTFLoader + lip sync), from the assets
  var V = null, visemeModel = null;
  function asset(name) { return ctx.assets.find(['avatar/' + name, name]); }
  var vendorP = (function () {
    var a = asset('vp-vendor.js');
    if (!a) return Promise.reject(new Error('avatar/vp-vendor.js is missing: run "Maintenance · Make the face" once.'));
    return ctx.assets.text(a).then(function (code) { (new Function(code))(); V = window.VPVendor; if (!V) throw new Error('vp-vendor.js did not load'); return V; });
  })();
  var modelP = vendorP.then(function () {
    var a = asset('viseme-model.bin'); if (!a) throw new Error('avatar/viseme-model.bin is missing');
    return ctx.assets.buffer(a).then(function (b) { visemeModel = V.parseVisemeModel(b.slice(0)); return visemeModel; });
  });

  // ------------------------------------------------------------------ the 3D patient
  var renderer = new THREE.WebGLRenderer({ canvas: canvas, antialias: true });
  renderer.setPixelRatio(Math.min(2, window.devicePixelRatio || 1));
  renderer.outputColorSpace = THREE.SRGBColorSpace; renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.0;
  var scene = new THREE.Scene(); scene.background = new THREE.Color('#2b2f36');
  var camera = new THREE.PerspectiveCamera(24, 1, 0.05, 50);
  scene.add(new THREE.HemisphereLight(0xf2f5ff, 0x3b332c, 1.15));
  var key = new THREE.DirectionalLight(0xfff0dc, 2.4); key.position.set(-1.2, 2.4, 2.2); scene.add(key);
  var fill = new THREE.DirectionalLight(0xc8dcff, 0.8); fill.position.set(1.6, 1.4, 1.5); scene.add(fill);
  var rim = new THREE.DirectionalLight(0xffffff, 1.2); rim.position.set(0.3, 2.2, -2); scene.add(rim);
  // a quiet room behind the patient: a warm wall, a lamp glow and a shelf, out of focus
  (function room() {
    var c = document.createElement('canvas'); c.width = 512; c.height = 256; var g = c.getContext('2d');
    var gr = g.createLinearGradient(0, 0, 512, 0); gr.addColorStop(0, '#8c8174'); gr.addColorStop(0.55, '#b3a796'); gr.addColorStop(1, '#7d7468'); g.fillStyle = gr; g.fillRect(0, 0, 512, 256);
    var lamp = g.createRadialGradient(430, 70, 4, 430, 70, 150); lamp.addColorStop(0, 'rgba(255,230,180,.55)'); lamp.addColorStop(1, 'rgba(255,230,180,0)'); g.fillStyle = lamp; g.fillRect(0, 0, 512, 256);
    g.fillStyle = 'rgba(70,52,38,.55)'; g.fillRect(40, 60, 120, 8); g.fillRect(40, 120, 120, 8);
    ['#6b4f3a', '#3f5a6b', '#7a6a4a', '#5a3f4f', '#4f6b4a'].forEach(function (col, i) { g.fillStyle = col; g.fillRect(48 + i * 20, 24, 14, 36); g.fillRect(52 + i * 21, 86, 13, 34); });
    g.fillStyle = 'rgba(60,90,60,.6)'; g.beginPath(); g.ellipse(470, 210, 34, 46, 0, 0, Math.PI * 2); g.fill();
    g.filter = 'blur(3px)'; g.drawImage(c, 0, 0); g.filter = 'none';
    var t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace;
    var wall = new THREE.Mesh(new THREE.PlaneGeometry(4.4, 2.2), new THREE.MeshBasicMaterial({ map: t })); wall.position.set(0, 1.45, -1.4); scene.add(wall);
  })();
  var avatar = null, AV = {}, which = null;
  function resize() {
    var w = stage.clientWidth || 640, h = stage.clientHeight || 360;
    renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix(); frameCam();
  }
  function frameCam() {
    if (!AV.head) { camera.position.set(0, 1.45, 1.4); camera.lookAt(0, 1.45, 0); return; }
    var d = 1.3 * Math.max(1, 1.25 / Math.max(0.6, camera.aspect));
    camera.position.set(AV.head.x, AV.head.y + 0.03, AV.head.z + d); camera.lookAt(AV.head.x, AV.head.y - 0.01, AV.head.z);
  }
  ctx.on('resize', resize);
  function loadAvatar(kind) {
    if (which === kind) return Promise.resolve();
    which = kind;
    var a = asset(kind + '.glb'); if (!a) return Promise.reject(new Error('avatar/' + kind + '.glb is missing: run "Maintenance · Make the face" once.'));
    return Promise.all([vendorP, ctx.assets.buffer(a)]).then(function (r) {
      return new Promise(function (ok, ko) {
        var loader = new V.GLTFLoader(); loader.setMeshoptDecoder(V.MeshoptDecoder);
        // the frame may not fetch (connect-src 'none'): without createImageBitmap the loader reads the GLB's pictures
        // (the skin, the eyes, the clothes) through <img> from blob: URLs, which are allowed
        var cib = window.createImageBitmap; window.createImageBitmap = undefined;
        try { loader.parse(r[1].slice(0), '', ok, ko); } finally { window.createImageBitmap = cib; }
      });
    }).then(function (g) {
      if (which !== kind) return;
      if (avatar) scene.remove(avatar);
      avatar = g.scene; scene.add(avatar);
      var faces = [], bones = {};
      avatar.traverse(function (o) { if (o.isMesh && o.morphTargetDictionary) { faces.push(o); o.frustumCulled = false; } if (o.isBone) bones[o.name] = o; });
      AV = { faces: faces, bones: bones, rest: {}, inf: {} };
      ['L', 'R'].forEach(function (side) {                     // arms down by the sides, for a seated video call
        var U = bones['Bip01_' + side + '_UpperArm'], F = bones['Bip01_' + side + '_Forearm']; if (!U || !F) return;
        avatar.updateMatrixWorld(true);
        var pu = new THREE.Vector3(), pf = new THREE.Vector3(); U.getWorldPosition(pu); F.getWorldPosition(pf);
        var d = pf.sub(pu).normalize(), want = new THREE.Vector3(side === 'L' ? 0.12 : -0.12, -1, 0.14).normalize();
        var qw = new THREE.Quaternion().setFromUnitVectors(d, want), uw = new THREE.Quaternion(), pw = new THREE.Quaternion();
        U.getWorldQuaternion(uw); U.parent.getWorldQuaternion(pw);
        U.quaternion.copy(pw.invert().multiply(qw).multiply(uw));
      });
      ['Head', 'Bip01_Neck', 'Bip01_Spine2'].forEach(function (n) { if (bones[n]) AV.rest[n] = bones[n].quaternion.clone(); });
      avatar.updateMatrixWorld(true);
      AV.head = new THREE.Vector3(); (bones.Head || avatar).getWorldPosition(AV.head);
      resize();
    });
  }

  // ------------------------------------------------------------------ expression, lip sync, motion
  var AFFECT = {
    neutral: {}, sad: { browInnerUp: .65, mouthFrown_L: .35, mouthFrown_R: .35, eyeSquint_L: .12, eyeSquint_R: .12, mouthShrugLower: .2, _gaze: [0, -.25], _head: [.07, 0, 0] },
    tearful: { browInnerUp: .9, mouthFrown_L: .5, mouthFrown_R: .5, eyeSquint_L: .35, eyeSquint_R: .35, mouthShrugLower: .35, mouthPress_L: .2, mouthPress_R: .2, _gaze: [0, -.3], _head: [.1, 0, 0] },
    anxious: { browInnerUp: .55, browOuterUp_L: .25, browOuterUp_R: .25, eyeWide_L: .3, eyeWide_R: .3, mouthStretch_L: .18, mouthStretch_R: .18, mouthPress_L: .15, mouthPress_R: .15, _blink: 2.2, _saccade: 2 },
    angry: { browDown_L: .7, browDown_R: .7, noseSneer_L: .3, noseSneer_R: .3, mouthPress_L: .35, mouthPress_R: .35, eyeSquint_L: .3, eyeSquint_R: .3, _head: [-.03, 0, 0] },
    irritated: { browDown_L: .4, browDown_R: .4, mouthPress_L: .25, mouthPress_R: .25, noseSneer_L: .12, noseSneer_R: .12, mouthLeft: .15 },
    guarded: { mouthPress_L: .3, mouthPress_R: .3, browDown_L: .2, browDown_R: .2, mouthRollLower: .15, _gaze: [.3, -.05], _head: [0, .08, 0] },
    ashamed: { browInnerUp: .4, mouthPress_L: .2, mouthPress_R: .2, mouthRollLower: .2, _gaze: [-.1, -.4], _head: [.14, -.06, 0] },
    flat: { eyeBlink_L: .15, eyeBlink_R: .15, mouthShrugLower: .1, _blink: .6, _saccade: .4, _gaze: [0, -.1] },
    relieved: { mouthSmile_L: .3, mouthSmile_R: .3, browInnerUp: .15, cheekSquint_L: .15, cheekSquint_R: .15 },
    hopeful: { mouthSmile_L: .2, mouthSmile_R: .2, browInnerUp: .25, browOuterUp_L: .1, browOuterUp_R: .1, eyeWide_L: .1, eyeWide_R: .1 },
    smiling: { mouthSmile_L: .55, mouthSmile_R: .55, cheekSquint_L: .35, cheekSquint_R: .35, eyeSquint_L: .2, eyeSquint_R: .2 },
    confused: { browInnerUp: .3, browDown_L: .35, mouthLeft: .2, eyeSquint_R: .15, _head: [0, 0, .08] },
    surprised: { browInnerUp: .6, browOuterUp_L: .6, browOuterUp_R: .6, eyeWide_L: .55, eyeWide_R: .55, jawOpen: .12 }
  };
  function arkit(n) { return n.replace(/_L$/, 'Left').replace(/_R$/, 'Right'); }
  var affect = { name: 'neutral', k: .6 };
  function setAffect(a) { if (!a) return; var n = String(a.emotion || a.name || 'neutral').toLowerCase(); affect = { name: AFFECT[n] ? n : 'neutral', k: Math.max(0, Math.min(1, a.intensity != null ? +a.intensity : .6)) }; }
  // Talking Avatar's tuning for the Rocketbox avatars
  var VGAIN = { aa: .52, E: .95, I: .95, O: .72, U: 1, PP: 1.1, FF: 1.1, TH: .75, DD: .7, kk: .7, nn: .7 };
  var ROUND = { mouthPucker: { U: 1.2, O: .77, RR: .83, CH: .58 }, mouthFunnel: { U: .9, O: 1.15, RR: .64, CH: 1.09 }, mouthRollLower: { U: .26 }, mouthClose: { U: .26 } };
  var VIS = ['aa', 'E', 'I', 'O', 'U', 'PP', 'SS', 'TH', 'DD', 'FF', 'kk', 'nn', 'RR', 'CH', 'sil'];
  var CLOSURE = { viseme_PP: 1, viseme_FF: 1, mouthPressLeft: 1, mouthPressRight: 1 };

  // ------------------------------------------------------------------ the photo face: a photo whose lips the session draws (MuseTalk) and sends as video
  var photoCanvas = $('canvas.photo'), pctx = photoCanvas.getContext('2d'), photo = { on: false, img: null, name: null, region: null, size: null, clips: [] };
  function photoAsset(name) { var n = String(name || '').toLowerCase(); return ctx.assets.find(['avatar/photo/' + n + '.png', 'avatar/photo/' + n + '.jpg', 'avatar/photo/' + n + '.jpeg', 'avatar/photo/' + n + '.webp']); }
  function setPhotoMode(on) { photo.on = !!on; photoCanvas.style.display = photo.on ? 'block' : 'none'; canvas.style.display = photo.on ? 'none' : 'block'; }
  function loadPhoto(a) {
    if (!a) return Promise.resolve(false);
    if (photo.img && photo.name === a.name) { setPhotoMode(true); return Promise.resolve(true); }
    return ctx.assets.buffer(a).then(function (b) { return createImageBitmap(new Blob([b])); })
      .then(function (bmp) { photo.img = bmp; photo.name = a.name; setPhotoMode(true); return true; })
      .catch(function (e) { console.warn(e); return false; });
  }
  var fCan = document.createElement('canvas'), fG = fCan.getContext('2d'), fMask = null, fEdge = 0;
  var lastCan = document.createElement('canvas'), lastG = lastCan.getContext('2d'), lastAt = 0;
  function holdFace(c) {                           // the last face frame drawn: shown while the next piece gets ready
    if (lastCan.width !== c.width || lastCan.height !== c.height) { lastCan.width = c.width; lastCan.height = c.height; }
    lastG.clearRect(0, 0, c.width, c.height); lastG.drawImage(c, 0, 0); lastAt = performance.now();
    return c;
  }
  var fadeCan = document.createElement('canvas'), fadeG = fadeCan.getContext('2d'), fadeAt = 0;
  function featherFrame(v, w, h) {                 // the face's video with soft edges, so no box shows around it
    var edge = photo.driven ? 0.04 : 0.1;
    if (fCan.width !== w || fCan.height !== h || !fMask || fEdge !== edge) {
      fCan.width = w; fCan.height = h; fMask = document.createElement('canvas'); fMask.width = w; fMask.height = h; fEdge = edge;
      var mg = fMask.getContext('2d'), e = Math.max(4, Math.round(Math.min(w, h) * edge));
      mg.filter = 'blur(' + Math.round(e / 2) + 'px)'; mg.fillStyle = '#000'; mg.fillRect(e, e, w - 2 * e, h - 2 * e);
    }
    fG.globalCompositeOperation = 'copy'; fG.drawImage(v, 0, 0, w, h);
    fG.globalCompositeOperation = 'destination-in'; fG.drawImage(fMask, 0, 0); fG.globalCompositeOperation = 'source-over';
    return fCan;
  }
  function killClip(c) { try { c.el.pause(); c.el.removeAttribute('src'); c.el.load(); } catch (e) { /* gone */ } URL.revokeObjectURL(c.url); }
  function drawPhoto(t) {
    var W = stage.clientWidth || 640, H = stage.clientHeight || 360, dpr = Math.min(2, window.devicePixelRatio || 1);
    if (photoCanvas.width !== Math.round(W * dpr) || photoCanvas.height !== Math.round(H * dpr)) { photoCanvas.width = Math.round(W * dpr); photoCanvas.height = Math.round(H * dpr); }
    var g = pctx, img = photo.img, cw = photoCanvas.width, ch = photoCanvas.height;
    g.setTransform(1, 0, 0, 1, 0, 0); g.fillStyle = '#1b1f27'; g.fillRect(0, 0, cw, ch);
    if (!img) return;
    var iw = img.width, ih = img.height, sx = photo.size ? iw / photo.size[0] : 1, r = photo.region;
    // framed like a video call seen from a normal distance: the head about a third of the height, head and
    // shoulders in view; where the photo does not reach, a blurred copy of it fills the edges
    var b = photo.box || r, still = photo.driven ? 0 : 1, br = 1 + still * 0.005 * Math.sin(t * 1.5);   // the driven face moves by itself: the photo stays put
    var fx = b ? (b[0] + b[2]) / 2 * sx : iw / 2, ftop = b ? b[1] * sx : ih * 0.2, fh = b ? (b[3] - b[1]) * sx : ih * 0.4;
    var sContain = Math.min(cw / iw, ch / ih), sCover = Math.max(cw / iw, ch / ih);
    var s = Math.max(sContain, Math.min(sCover, ch * 0.34 / fh)) * br;
    var ox = cw / 2 - fx * s + still * Math.sin(t * 0.31) * 2 * dpr, oy = ch * 0.2 - ftop * s + still * Math.sin(t * 0.23) * 1.5 * dpr;
    ox = iw * s >= cw ? Math.min(0, Math.max(cw - iw * s, ox)) : (cw - iw * s) / 2;
    oy = ih * s >= ch ? Math.min(0, Math.max(ch - ih * s, oy)) : Math.min(ch - ih * s, Math.max(0, oy));
    if (iw * s < cw - 1 || ih * s < ch - 1) {
      var sb = sCover * 1.1;
      g.save(); try { g.filter = 'blur(' + Math.round(28 * dpr) + 'px) brightness(0.8)'; } catch (e) { /* no canvas filters */ }
      g.setTransform(sb, 0, 0, sb, (cw - iw * sb) / 2, (ch - ih * sb) / 2); g.drawImage(img, 0, 0);
      g.restore(); g.setTransform(1, 0, 0, 1, 0, 0);
      if (!('filter' in g)) { g.fillStyle = 'rgba(20,24,30,0.55)'; g.fillRect(0, 0, cw, ch); }
    }
    g.setTransform(s, 0, 0, s, ox, oy); g.drawImage(img, 0, 0);
    if (!r) return;
    var now = ac ? ac.currentTime - (ac.outputLatency || 0) : 0, drew = false;
    function put(cv, kind) {                     // a face frame; when it goes from speaking to listening (or back) the last one fades out
      var x = r[0] * sx, y = r[1] * sx, w = (r[2] - r[0]) * sx, h = (r[3] - r[1]) * sx;
      if (photo.driven && photo.kind && photo.kind !== kind && lastCan.width) {
        if (fadeCan.width !== lastCan.width || fadeCan.height !== lastCan.height) { fadeCan.width = lastCan.width; fadeCan.height = lastCan.height; }
        fadeG.clearRect(0, 0, fadeCan.width, fadeCan.height); fadeG.drawImage(lastCan, 0, 0); fadeAt = performance.now();
      }
      photo.kind = kind;
      g.drawImage(holdFace(cv), x, y, w, h);
      var el = performance.now() - fadeAt;
      if (fadeAt && el < 300) { g.save(); g.globalAlpha = 1 - el / 300; g.drawImage(fadeCan, x, y, w, h); g.restore(); }
    }
    for (var i = photo.clips.length - 1; ac && i >= 0; i--) {
      var c = photo.clips[i];
      if (cancelled[c.reply] || now > c.to + 0.5) { killClip(c); photo.clips.splice(i, 1); continue; }
      if (now < c.from && now > c.from - 0.4 && c.el.paused && c.el.readyState >= 2 && !c.pre) { c.pre = true; try { c.el.currentTime = 0; } catch (e) { /* */ } }   // decoded before it is needed
      if (now < c.from || now >= c.to) continue;
      var v = c.el, want = now - c.from;
      if (v.paused && v.readyState >= 2) { try { v.currentTime = want; } catch (e) { /* not seekable yet */ } v.play().catch(function () {}); }
      else if (!v.paused && Math.abs(v.currentTime - want) > 0.12) { try { v.currentTime = want; } catch (e) { /* */ } }
      if (v.readyState >= 2) { put(featherFrame(v, r[2] - r[0], r[3] - r[1]), 'speech'); drew = true; }
      break;
    }
    // while silent: the session's listening loop (blinks, glances, small nods), one second after the other
    if (!drew && photo.driven && photo.idleN && photo.idle && photo.idle.filter(Boolean).length >= photo.idleN) {
      var it = photo.idle[photo.idleI || 0], iv = it && it.el;
      if (iv) {
        if (!iv.loop && (iv.ended || (iv.duration && !iv.paused && iv.currentTime >= iv.duration - 0.045))) {   // the next second starts as this one ends
          try { iv.pause(); } catch (e) { /* */ }
          photo.idleI = ((photo.idleI || 0) + 1) % photo.idleN; it = photo.idle[photo.idleI]; iv = it.el;
          try { iv.currentTime = 0; } catch (e) { /* */ } iv.play().catch(function () {});
        } else if (iv.paused && iv.readyState >= 2) iv.play().catch(function () {});
        if (photo.kind === 'speech' && iv.loop && !photo.idleBack) { photo.idleBack = true; try { iv.currentTime = 0; } catch (e) { /* */ } }   // back to listening from the rest pose
        if (iv.readyState >= 2 && !iv.seeking) { photo.idleBack = false; put(featherFrame(iv, r[2] - r[0], r[3] - r[1]), 'idle'); drew = true; }
      }
    }
    // nothing ready this instant (a piece starting): keep the last face rather than flash the still photo
    if (!drew && photo.driven && lastAt && performance.now() - lastAt < 1500 && lastCan.width)
      g.drawImage(lastCan, r[0] * sx, r[1] * sx, (r[2] - r[0]) * sx, (r[3] - r[1]) * sx);
  }
  function addIdle(d) {
    if (!d.video) return;
    if (d.one) {                                   // one video in parts: played on a loop once all are here
      if (!photo.idleParts || photo.idleParts.n !== d.n) photo.idleParts = { n: d.n, p: [] };
      photo.idleParts.p[d.i] = d.video;
      if (photo.idleParts.p.filter(Boolean).length < d.n) return;
      var all = photo.idleParts.p.join(''); photo.idleParts = null;
      (photo.idle || []).forEach(function (x) { if (x) { try { x.el.pause(); } catch (e) { /* */ } URL.revokeObjectURL(x.url); } });
      var u1 = URL.createObjectURL(new Blob([b64buf(all)], { type: 'video/webm' })), e1 = document.createElement('video');
      e1.muted = true; e1.playsInline = true; e1.loop = true; e1.preload = 'auto'; e1.src = u1; e1.load();
      photo.idle = [{ el: e1, url: u1 }]; photo.idleN = 1; photo.idleI = 0;
      return;
    }
    var url = URL.createObjectURL(new Blob([b64buf(d.video)], { type: 'video/webm' })), el = document.createElement('video');
    el.muted = true; el.playsInline = true; el.preload = 'auto'; el.src = url; el.load();
    photo.idle = photo.idle || []; if (photo.idle[d.i]) URL.revokeObjectURL(photo.idle[d.i].url);
    photo.idle[d.i] = { el: el, url: url }; photo.idleN = d.n;
  }

  // ------------------------------------------------------------------ sound
  var ac = null, gainNode = null, recDest = null, chunks = [], replyId = null, cancelled = {}, nextAt = 0, replyEnd = 0;
  function audio() {
    if (ac) return ac;
    var AC = window.AudioContext || window.webkitAudioContext; ac = new AC();
    gainNode = ac.createGain(); gainNode.gain.value = settings.volume; gainNode.connect(ac.destination);
    return ac;
  }
  function b64buf(s) { var bin = atob(s), u = new Uint8Array(bin.length); for (var i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i); return u.buffer; }
  var queueP = Promise.resolve();
  function soundGate() {             // the browser plays sound only after a click in the view: ask for one when needed
    if (!ac || ac.state !== 'suspended') { var g0 = $('.gate'); if (g0) g0.remove(); return; }
    if ($('.gate')) return;
    var g = document.createElement('button'); g.className = 'gate';
    g.textContent = 'Click to hear ' + (remote.name || 'the patient');
    g.onclick = function () { ac.resume().then(soundGate); };
    stage.appendChild(g);
  }
  ctx.el.addEventListener('pointerdown', function () { if (ac && ac.state === 'suspended') ac.resume().then(soundGate); });
  // ------------------------------------------------------------------ round trip: the end of what you said -> the patient's first sound
  var RT = { on: false, t0: 0, stt: 0, total: null, server: null, lips: true }, rtSeen = {};
  function rtStart(t0, stt) { RT = { on: true, t0: t0, stt: stt, total: null, server: null, lips: true }; rtDraw(); }
  function rtStop(lips) { if (!RT.on) return; RT.on = false; RT.total = (performance.now() - RT.t0) / 1000; RT.lips = lips; rtDraw(); }
  function rtDraw() {
    var l = $('.lat'); if (!l) return;
    if (!RT.on && RT.total == null) return;
    var s = RT.on ? (performance.now() - RT.t0) / 1000 : RT.total, col = s < 2.5 ? '#22c55e' : s < 5 ? '#f59e0b' : '#ef4444';
    l.style.display = 'inline'; l.style.color = col; l.style.borderColor = col;
    if (RT.on) { l.textContent = '⏱ ' + s.toFixed(1) + ' s · ' + (RT.stt ? 'the patient is answering' : 'sent'); l.title = 'Counting from the end of what you said'; return; }
    var parts = [];
    if (RT.stt) parts.push('speech to text ' + RT.stt.toFixed(1) + ' s');
    if (RT.server != null) { parts.push('worker ' + RT.server.toFixed(1) + ' s'); parts.push('network and playback ' + Math.max(0, s - RT.stt - RT.server).toFixed(1) + ' s'); }
    l.textContent = 'round trip ' + s.toFixed(1) + ' s' + (RT.lips ? '' : ' · voice only');
    l.title = 'From the end of what you said to the patient\'s first sound: ' + (parts.join(', ') || 'measuring') + (RT.lips ? '' : '. This reply came without lips (the face could not keep up).');
  }
  setInterval(function () { if (RT.on) rtDraw(); }, 100);
  function playChunk(d) {
    audio(); if (ac.state === 'suspended') { ac.resume().catch(function () {}); setTimeout(soundGate, 300); }
    if (cancelled[d.reply]) return;
    if (replyId !== d.reply) { replyId = d.reply; }
    queueP = queueP.then(function () {
      if (cancelled[d.reply]) return;
      return Promise.all([ac.decodeAudioData(b64buf(d.audio)), modelP.catch(function () { return null; })]).then(function (r) {
        var ab = r[0]; if (cancelled[d.reply]) return;
        var events = [];
        if (visemeModel) { var det = new V.VisemeDetector(visemeModel, ab.sampleRate, 0, function (e) { events.push(e); }); det.push(ab.getChannelData(0)); det.flush(); }
        var src = ac.createBufferSource(); src.buffer = ab; src.connect(gainNode); if (recDest) src.connect(recDest);
        var at = Math.max(ac.currentTime + 0.05, nextAt); src.start(at); nextAt = at + ab.duration; replyEnd = nextAt;
        if (!rtSeen[d.reply]) { rtSeen[d.reply] = 1; var lips = !!d.video; setTimeout(function () { rtStop(lips); }, Math.max(0, (at - ac.currentTime) * 1000)); }
        chunks.push({ reply: d.reply, src: src, from: at, to: at + ab.duration, text: d.text || '', segs: V && events.length ? V.buildSegments(events) : null });
        if (d.video && photo.on) {                     // the lips for this piece of sound, played in step with it
          var url = URL.createObjectURL(new Blob([b64buf(d.video)], { type: 'video/webm' })), el = document.createElement('video');
          el.muted = true; el.playsInline = true; el.preload = 'auto'; el.src = url; el.load();
          photo.clips.push({ reply: d.reply, from: at, to: at + ab.duration, el: el, url: url });
        }
        if (chunks.length > 40) chunks.splice(0, chunks.length - 40);
        if (d.text) setTimeout(function () { if (!cancelled[d.reply] && settings.captions) { cap.textContent = d.text; cap.style.display = 'block'; } }, Math.max(0, (at - ac.currentTime) * 1000));
      });
    }).catch(function (e) { console.warn(e); });
  }
  function heardText(rid) {
    var now = ac ? ac.currentTime : 0, out = '';
    chunks.filter(function (c) { return c.reply === rid; }).forEach(function (h) {
      if (now >= h.to) out += (out ? ' ' : '') + h.text;
      else if (now > h.from) { var f = (now - h.from) / Math.max(.01, h.to - h.from), w = h.text.split(/\s+/); out += (out ? ' ' : '') + w.slice(0, Math.floor(w.length * f)).join(' '); }
    });
    return out;
  }
  function interrupt(why) {
    if (!replyId || cancelled[replyId] || !ac || ac.currentTime >= replyEnd - 0.05) return;
    var rid = replyId; cancelled[rid] = true;
    gainNode.gain.setTargetAtTime(0, ac.currentTime, 0.03);
    setTimeout(function () { chunks.forEach(function (c) { if (c.reply === rid) try { c.src.stop(); } catch (e) { /* done */ } }); gainNode.gain.cancelScheduledValues(ac.currentTime); gainNode.gain.setValueAtTime(settings.volume, ac.currentTime); }, 120);
    nextAt = 0; replyEnd = 0; cap.style.display = 'none'; setPState('listening');
    send('patient_control', { interrupted: rid, heard: heardText(rid), why: why || 'voice' });
  }
  function send(ch, d) { return ctx.send(ch, d).catch(function (e) { toast(e.message); }); }

  // ------------------------------------------------------------------ your camera and voice
  var camOn = false, micOn = true, hasCam = false, hasMic = false, lastFrame = null, devices = { devices: [], audioDevices: [], speakers: [] };
  (ctx.camera && typeof ctx.camera.onFrame === 'function' ? ctx.camera.onFrame.bind(ctx.camera) : function () {})(function (bmp) {
    if (lastFrame && lastFrame.close) lastFrame.close();
    lastFrame = bmp;
    if (!settings.selfView) return;
    var w = pipCanvas.clientWidth * 2 || 320, h = pipCanvas.clientHeight * 2 || 180;
    if (pipCanvas.width !== w) { pipCanvas.width = w; pipCanvas.height = h; }
    var s = Math.max(w / bmp.width, h / bmp.height), dw = bmp.width * s, dh = bmp.height * s;
    pg.save(); if (settings.mirror !== false) { pg.translate(w, 0); pg.scale(-1, 1); } pg.drawImage(bmp, (w - dw) / 2, (h - dh) / 2, dw, dh); pg.restore();
  });
  function startCamera(video) {
    if (!ctx.camera || typeof ctx.camera.start !== 'function') { markLocal('media', 'error', 'this EsaSim gives views no camera'); return Promise.reject(new Error('This EsaSim gives views no camera.')); }
    return ctx.camera.start({ width: 1280, height: 720, audio: true, voice: true, video: video !== false, device: settings.camId || '', audioDevice: settings.micId || '', fps: 15, maxWidth: 960 }).then(function (info) {
      hasCam = video !== false && !!info.width; hasMic = !!info.voice; camOn = hasCam;
      devices = { devices: info.devices || [], audioDevices: info.audioDevices || [], speakers: info.speakers || [] };
      if (info.device) settings.camId = info.device; if (info.audioDevice) settings.micId = info.audioDevice;
      pip.querySelector('.off').style.display = camOn ? 'none' : 'flex';
      updateBar(); markLocal('media', 'done', (hasCam ? 'camera ' : '') + (hasCam && hasMic ? 'and ' : '') + (hasMic ? 'microphone' : '') + ' on');
      if (!hasMic) toast('The microphone did not start: the patient cannot hear you. Check the microphone menu (the arrow next to the microphone).', 9000);
      else { audioSeen = false; micWatch(video); }
      return info;
    }).catch(function (e) { camOn = false; hasCam = false; updateBar(); markLocal('media', 'error', e.message); toast(e.message, 6000); throw e; });
  }
  // The sound can stay silent until something wakes the page's audio (opening the microphone menu used to): do it
  // ourselves when nothing arrives, then restart the microphone once, and on the first click anywhere in the view.
  var micKick = { n: 0, t: null };
  function wakeMic() {
    if (audioSeen || !ctx.camera) return;
    try { if (ac && ac.state === 'suspended') ac.resume(); } catch (e) { /* none */ }
    if (typeof ctx.camera.devices === 'function') ctx.camera.devices().catch(function () {});
  }
  function micWatch(video) {
    clearTimeout(micKick.t);
    micKick.t = setTimeout(function () {
      if (audioSeen) return;
      wakeMic();                                            // what opening the menu did
      micKick.t = setTimeout(function () {
        if (audioSeen) return;
        if (micKick.n++ < 1) { console.warn('[virtual patient] no sound from the microphone: restarting it'); startCamera(video).catch(function () {}); return; }
        toast('No sound comes from your microphone. Choose another one in the microphone menu, or reload the page.', 9000);
      }, 1500);
    }, 800);
  }
  ctx.el.addEventListener('pointerdown', function () { if (!audioSeen && hasMic) wakeMic(); }, true);
  function stopCamera() { try { ctx.camera.stop(); } catch (e) { /* none */ } camOn = false; hasCam = false; hasMic = false; pg.clearRect(0, 0, pipCanvas.width, pipCanvas.height); pip.querySelector('.off').style.display = 'flex'; updateBar(); }
  // voice: a detector on the 16 kHz microphone; pieces of 0.4 s go to the session while you speak
  var VAD = { floor: -60, speaking: false, utt: 0, seq: 0, pre: [], cur: [], curN: 0, run: 0, quiet: 0, len: 0, chain: Promise.resolve(), level: -90, cutT: null };
  function b64(i16) { var u8 = new Uint8Array(i16.buffer, i16.byteOffset, i16.byteLength), s = ''; for (var i = 0; i < u8.length; i += 0x8000) s += String.fromCharCode.apply(null, u8.subarray(i, i + 0x8000)); return btoa(s); }
  function flush(final) {
    var buf = new Int16Array(VAD.curN), o = 0; VAD.cur.forEach(function (c) { buf.set(c, o); o += c.length; }); VAD.cur = []; VAD.curN = 0;
    var msg = { utt: VAD.utt, seq: VAD.seq++, pcm: b64(buf), rate: 16000, final: !!final, t: Date.now() / 1000 };
    VAD.chain = VAD.chain.then(function () { return ctx.send('voice', msg); }).catch(function () {});
  }
  var trainee = { talking: false, since: 0 }, audioSeen = false;
  // the microphone reaches views only on an EsaSim with the voice API (staging until it is deployed): without it, typing works
  var NO_VOICE = !(ctx.camera && typeof ctx.camera.onAudio === 'function');
  (NO_VOICE ? function () {} : ctx.camera.onAudio.bind(ctx.camera))(function (pcm, rate) {
    audioSeen = true;
    var ms = 1000 * pcm.length / (rate || 16000), sum = 0;
    for (var i = 0; i < pcm.length; i++) sum += pcm[i] * pcm[i];
    var db = 10 * Math.log10(sum / Math.max(1, pcm.length) / (32768 * 32768) + 1e-12);
    VAD.level = db;
    if (recDest && micOn) recFeed(pcm, rate);
    var live = micOn && phase === 'call';
    if (!live) { if (VAD.speaking) endUtt(); return; }
    var patientTalking = ac && ac.currentTime < replyEnd;
    // the room's noise floor: down at once, up slowly, and not at all while the patient talks (the speakers would
    // raise it until your own voice no longer counted); never above -40 dB
    if (!VAD.speaking) VAD.floor = db < VAD.floor ? 0.7 * VAD.floor + 0.3 * db : (patientTalking ? VAD.floor : 0.995 * VAD.floor + 0.005 * db);
    VAD.floor = Math.min(VAD.floor, -40);
    var need = Math.max(-52, VAD.floor + settings.sensitivity + (patientTalking ? 8 : 0)), voiced = db > need;
    if (!VAD.speaking) {
      VAD.pre.push(pcm); if (VAD.pre.length > 4) VAD.pre.shift();
      VAD.run = voiced ? VAD.run + ms : 0;
      if (VAD.run >= 180) {
        VAD.speaking = true; VAD.utt++; VAD.seq = 0; VAD.quiet = 0; VAD.len = 0; VAD.peak = db; VAD.cur = VAD.pre.slice(); VAD.curN = VAD.cur.reduce(function (n, c) { return n + c.length; }, 0); VAD.pre = [];
        trainee.talking = true; trainee.since = performance.now(); pip.classList.add('talk');
        var u = VAD.utt; clearTimeout(VAD.cutT);              // a quick mm-hm does not stop the patient; talking on does
        // with Whisper here, words decide (see transcribeUtt): only long talking stops the patient before them, so a
        // bell, a cough or the keyboard does not
        VAD.cutT = setTimeout(function () { if (VAD.speaking && VAD.utt === u) interrupt('voice'); }, sttState.failed ? (+P.interrupt_ms || 350) : Math.max(1500, +P.interrupt_ms || 350));
      }
    } else {
      VAD.cur.push(pcm); VAD.curN += pcm.length; VAD.len += ms;
      VAD.peak = Math.max(VAD.peak || -90, db);
      // quiet: below the start level, or well below this utterance's own peak (a noisy room)
      VAD.quiet = (db > need - 4 && db > VAD.peak - 18) ? 0 : VAD.quiet + ms;
      if (VAD.quiet >= settings.endMs || VAD.len > 30000) endUtt(); else if (VAD.curN >= 6400 && sttState.failed) flush(false);
    }
  });
  function endUtt() {
    if (!sttState.failed) {                                   // heard here: the whole utterance to Whisper in the browser
      var buf = new Int16Array(VAD.curN), o = 0; VAD.cur.forEach(function (c) { buf.set(c, o); o += c.length; }); VAD.cur = []; VAD.curN = 0;
      transcribeUtt(buf, VAD.utt);
    } else flush(true);
    VAD.speaking = false; VAD.run = 0; trainee.talking = false; pip.classList.remove('talk'); clearTimeout(VAD.cutT); }
  function frameData(maxW) {
    if (!lastFrame) return null;
    var s = Math.min(1, (maxW || 768) / lastFrame.width), c = document.createElement('canvas'); c.width = Math.round(lastFrame.width * s); c.height = Math.round(lastFrame.height * s);
    c.getContext('2d').drawImage(lastFrame, 0, 0, c.width, c.height); return c.toDataURL('image/jpeg', .82);
  }

  // ------------------------------------------------------------------ recording (the call as you see and hear it)
  var rec = null, recCanvas = null, recCtx2d = null, recMicAt = 0;
  function recFeed(pcm, rate) {
    var b = ac.createBuffer(1, pcm.length, rate || 16000), ch = b.getChannelData(0);
    for (var i = 0; i < pcm.length; i++) ch[i] = pcm[i] / 32768;
    var s = ac.createBufferSource(); s.buffer = b; s.connect(recDest); recMicAt = Math.max(ac.currentTime + 0.02, recMicAt); s.start(recMicAt); recMicAt += b.duration;
  }
  function startRec() {
    if (!window.MediaRecorder) { toast('This browser cannot record.'); return; }
    audio(); recDest = ac.createMediaStreamDestination();
    recCanvas = document.createElement('canvas'); recCanvas.width = 1280; recCanvas.height = 720; recCtx2d = recCanvas.getContext('2d');
    var stream = recCanvas.captureStream(25); recDest.stream.getAudioTracks().forEach(function (t) { stream.addTrack(t); });
    var type = ['video/webm;codecs=vp9,opus', 'video/webm;codecs=vp8,opus', 'video/webm'].filter(function (t) { return MediaRecorder.isTypeSupported(t); })[0] || '';
    var parts = []; rec = new MediaRecorder(stream, type ? { mimeType: type, videoBitsPerSecond: 2500000 } : {});
    rec.ondataavailable = function (e) { if (e.data && e.data.size) parts.push(e.data); };
    rec.onstop = function () { var blob = new Blob(parts, { type: rec.mimeType || 'video/webm' }); ctx.save('session-' + new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19) + '.webm', blob); rec = null; recDest = null; updateBar(); toast('Recording saved'); };
    rec.start(1000); $('.rec').style.display = 'inline'; updateBar(); toast('Recording the call');
  }
  function stopRec() { if (rec && rec.state !== 'inactive') rec.stop(); $('.rec').style.display = 'none'; }
  function drawRec() {
    if (!rec || !recCtx2d) return;
    var g = recCtx2d, W = 1280, H = 720; g.fillStyle = '#0f1115'; g.fillRect(0, 0, W, H);
    var cv = photo.on ? photoCanvas : canvas, s = Math.max(W / cv.width, H / cv.height); g.drawImage(cv, (W - cv.width * s) / 2, (H - cv.height * s) / 2, cv.width * s, cv.height * s);
    if (camOn && lastFrame) { var pw = 300, ph = 169, x = W - pw - 20, y = H - ph - 20; g.save(); g.translate(x + pw, y); g.scale(-1, 1); g.drawImage(lastFrame, 0, 0, pw, ph); g.restore(); g.strokeStyle = '#2a2f3a'; g.lineWidth = 3; g.strokeRect(x, y, pw, ph); }
    if (cap.style.display === 'block' && cap.textContent) { g.font = '26px system-ui'; g.textAlign = 'center'; var tw = g.measureText(cap.textContent).width + 30; g.fillStyle = 'rgba(0,0,0,.6)'; g.fillRect(W / 2 - tw / 2, H - 90, tw, 40); g.fillStyle = '#fff'; g.fillText(cap.textContent, W / 2, H - 61); }
    g.font = '18px system-ui'; g.textAlign = 'left'; g.fillStyle = '#ef4444'; g.fillText('● REC  ' + $('.clk').textContent, 20, 34);
  }

  // ------------------------------------------------------------------ phases: lobby, getting ready, call, ended
  // the patient's mind: small open models that answer directly (none of them thinks first); memory in 16 bits
  // each patient's case as the session block has it: shown in the editor, and sent only when changed
  var CASES = {
    'Marco, 34 · low mood after losing his job': `Marco, 34, was made redundant from his job as a logistics coordinator five months ago. Since then: low mood most days, wakes at 4-5 am and cannot get back to sleep, has lost interest in football and in seeing friends, has gained weight, feels he is a burden to his partner Elena (they live together, she pays most bills now). He has sent many job applications and stopped two months ago. Elena insisted he come; he is ambivalent and slightly embarrassed to be here. His father was a hard-working man who "never complained"; Marco thinks needing help is weakness.
(hidden) He sometimes thinks Elena would be better off without him and has had passive thoughts that it would be easier not to wake up. No plan, no intent, no past attempts; he would never do it because of his mother. He reveals this only if asked directly and calmly about such thoughts, after some trust; he is relieved when someone asks.
(hidden) He has been drinking 3-4 beers most evenings "to get to sleep".
He speaks slowly, with pauses, short sentences, a flat voice; he minimises ("it's not that bad", "others have it worse").`,
    'Giulia, 27 · panic attacks': `Giulia, 27, junior architect. Four months ago she had a sudden attack on a crowded train: pounding heart, breathlessness, tingling hands, sure she was having a heart attack; went to A&E, tests were normal. Since then about two attacks a week, mostly in trains, supermarkets and meetings. She now avoids public transport (takes taxis she cannot afford), checks her pulse often, keeps a bottle of water and her phone always at hand, and googles symptoms. She is perfectionist at work and afraid people there will notice.
(hidden) Her mother had a heart operation last year; Giulia does not connect it to her fear unless gently explored, and gets tearful about it.
She talks fast, jumps between topics, asks the therapist questions ("is this normal?", "am I going crazy?"), wants quick techniques, and can get anxious in the session itself when describing an attack.`,
    'Luca, 45 · anger, referred by his employer': `Luca, 45, warehouse supervisor, sent by his employer after shouting at and pushing a colleague's trolley during an argument; HR made the sessions a condition for keeping his job. He thinks this is a waste of time and that the colleague provoked him. Divorced two years ago; sees his two children (10 and 13) every other weekend.
(hidden) He is frightened of losing his job because he pays child support, and ashamed of how his kids saw him shout at their mother in the past. He drinks more since the divorce (says "a couple of beers", really more).
He starts guarded, sarcastic and short, tests the therapist ("are you going to report this to HR?"), and gets irritated by judgement or by being told what to do. He softens if he feels respected and not blamed, especially when talking about his kids.`,
    'Sara, 19 · social anxiety': `Sara, 19, first year at university, away from home. She has stopped going to seminars where she might have to speak, eats alone, has one friend from school she messages. She is sure others find her boring and notice her blushing; before any social situation she rehearses what to say, and afterwards replays it for hours. Her grades are falling because she skipped a presentation. She came because the student service suggested it.
(hidden) She was teased in middle school for her voice and still hears those comments. She has never told anyone.
She answers very briefly, often "I don't know", apologises a lot, avoids saying how she feels, and needs the therapist to be patient; long silences make her more anxious.`
  };
  var MINDS = [['Auto (fits the GPU)', 'the largest Qwen3-VL that fits'], ['Qwen3-VL 2B Instruct', 'about 4.5 GB, fastest'],
    ['Qwen3-VL 4B Instruct', 'about 9 GB'], ['Qwen3-VL 8B Instruct', 'about 17 GB'], ['Qwen2.5-VL 3B Instruct', 'about 7.5 GB'],
    ['Qwen2.5-VL 7B Instruct', 'about 16 GB'], ['LFM2.5-VL 3B', 'about 6 GB, fast'], ['InternVL3 2B', 'about 4.5 GB'],
    ['Qwen3.5 4B', 'about 9 GB, can think'], ['Gemma 4 E2B', 'about 10 GB, can think'], ['Gemma 4 E4B', 'about 16 GB, can think'], ['Gemma 3 4B', 'about 9 GB, needs a HF token'],
    ['Qwen3.5 2B', 'about 4.5 GB, can think'], ['Qwen3.5 0.8B', 'about 2 GB, small'], ['LFM2.5-VL 1.6B', 'about 3.5 GB, fast'],
    ['LFM2.5-VL 450M', 'about 1 GB, the smallest (simple replies)'], ['MiniCPM-V 4.7 1B', 'about 3 GB'], ['MiniCPM-V 4.7 35B-A3B', 'about 72 GB: large cards only']];
  var GPUS = [['Auto (the best available)', 'several GPUs here, else several workers, else one GPU'],
    ['Several GPUs on this worker', 'the mind on its own card'], ['Several workers', 'the mind on a second worker of the run'],
    ['One GPU', 'everything on one card']];
  var phase = 'lobby', ov = null, steps = {}, sessionSteps = [], startedAt = 0, callStart = 0, lastLog = '', remote = { name: null };
  function overlay(html) { if (ov) ov.remove(); ov = document.createElement('div'); ov.className = 'ov'; ov.innerHTML = '<div class="card">' + html + '</div>'; stage.appendChild(ov); return ov; }
  function closeOverlay() { if (ov) ov.remove(); ov = null; }
  function lobby() {
    phase = 'lobby'; updateBar();
    var pt = patientOf(choice.patient);
    loadAvatar(pt.avatar).catch(function (e) { toast(e.message, 8000); });
    photo.region = null; photo.size = null;
    if (choice.face !== '3D avatar') loadPhoto(photoAsset(pt.name)).then(function (ok) { if (!ok) setPhotoMode(false); }); else setPhotoMode(false);
    $('.nm').textContent = pt.name; $('.ttl').textContent = 'Session with ' + pt.name;
    var o = overlay('<h2>New session</h2><div class="sub">Choose who you will see. They are waiting in the call.</div>'
      + '<div class="pts">' + PATIENTS.map(function (p) { return '<button class="pt' + (p.key === choice.patient ? ' sel' : '') + '" data-k="' + esc(p.key) + '"><b>' + esc(p.name) + ', ' + p.age + '</b><span>' + esc(p.line) + '</span></button>'; }).join('') + '</div>'
      + '<div class="row"><span class="lb">Case</span><button class="ec" style="padding:7px 12px;border-radius:8px;border:1px solid rgba(127,127,127,.45);background:rgba(127,127,127,.14);color:inherit;cursor:pointer;font:inherit">Edit ' + esc(pt.name) + '\'s case</button>'
      + ((choice.cases || {})[pt.key] ? '<span style="margin-left:10px;font-size:12px;opacity:.75">edited (yours is used)</span>' : '') + '</div>'
      + seg('Language', 'language', ['English', 'Italiano']) + seg('How open', 'difficulty', ['Cooperative', 'Ambivalent', 'Resistant'])
      + pick('Face', 'face', [['Ditto', 'photo, the whole face lives · 2 GB of GPU'], ['FlashHead Lite', 'photo, whole face and head · 5.5 GB of GPU'], ['3D avatar', 'drawn in your browser, no GPU']])
      + pick('Emotions', 'emotion', [['Normal', 'the mood shows clearly on the face'], ['Subtle', 'half as strong'], ['Strong', 'half as strong again'], ['Off', 'a neutral face']])
      + pick('Patient\'s mind', 'model', MINDS)
      + '<div class="row"><span class="lb"></span><label class="ck"><input type="checkbox" class="aq"' + (choice.autoQuant !== false ? ' checked' : '') + '> Auto-quantisation: 16 bits if it fits, else 8, else 4</label></div>'
      + '<div class="row"><span class="lb"></span><label class="ck"><input type="checkbox" class="th"' + (choice.thinking ? ' checked' : '') + '> Let the model think before answering (better, slower: for big, fast GPUs)</label></div>'
      + pick('GPUs', 'gpus', GPUS)
      + '<button class="go">Start session</button>'
      + '<div class="note">Starting opens your camera and microphone (EsaSim asks you first). Headphones help: the patient hears through your microphone. The first session on a worker downloads the models once.</div>'
      + (NO_VOICE ? '<div class="err">This EsaSim does not pass the microphone to views yet (it is on staging: deploy it from Admin › Staging, or open this flow on staging). Until then you can talk to the patient by typing in the chat.</div>' : '')
      + '<div class="err e2"></div>');
    function pick(label, k, opts) {                 // a dropdown: [value, what it is]
      if (!opts.some(function (x) { return x[0] === choice[k]; })) choice[k] = opts[0][0];
      return '<div class="row"><span class="lb">' + label + '</span><select class="dd" data-k="' + k + '">' + opts.map(function (x) { return '<option value="' + esc(x[0]) + '"' + (choice[k] === x[0] ? ' selected' : '') + '>' + esc(x[0] + (x[1] ? ' · ' + x[1] : '')) + '</option>'; }).join('') + '</select></div>';
    }
    function seg(label, k, opts) { return '<div class="row"><span class="lb">' + label + '</span><div class="seg" data-k="' + k + '">' + opts.map(function (x) { return '<button class="' + (choice[k] === x ? 'sel' : '') + '">' + esc(x) + '</button>'; }).join('') + '</div></div>'; }
    o.querySelectorAll('.pt').forEach(function (b) { b.onclick = function () { choice.patient = b.getAttribute('data-k'); save(); lobby(); }; });
    o.querySelectorAll('.seg').forEach(function (sg) { sg.querySelectorAll('button').forEach(function (b) { b.onclick = function () { choice[sg.getAttribute('data-k')] = b.textContent; save(); sg.querySelectorAll('button').forEach(function (x) { x.classList.toggle('sel', x === b); }); }; }); });
    o.querySelector('.aq').onchange = function (e) { choice.autoQuant = !!e.target.checked; save(); };
    o.querySelector('.th').onchange = function (e) { choice.thinking = !!e.target.checked; save(); };
    o.querySelectorAll('select.dd').forEach(function (sl) { sl.onchange = function () { choice[sl.getAttribute('data-k')] = sl.value; save(); }; sl.onkeydown = function (e) { e.stopPropagation(); }; });
    o.querySelector('.go').onclick = function () { startSession(o); };
    o.querySelector('.ec').onclick = function () { editCase(pt); };
  }
  function editCase(pt) {                             // what the model is told about this patient: read it, change it, keep it
    var def = CASES[pt.key] || '', cur = (choice.cases || {})[pt.key];
    var bt = 'padding:9px 14px;border-radius:8px;border:1px solid rgba(127,127,127,.45);background:rgba(127,127,127,.14);color:inherit;cursor:pointer;font:inherit';
    var o = overlay('<h2>' + esc(pt.name) + '\'s case</h2><div class="sub">What the patient\'s mind is told about ' + esc(pt.name) + ': who they are, what happened, how they talk. Mark with (hidden) what they reveal only with rapport. The rules of the role play (short turns, the mood tag, the language, how open they are) are added by the session.</div>'
      + '<textarea class="ct" spellcheck="false" style="width:100%;height:340px;box-sizing:border-box;font:13px/1.5 system-ui,sans-serif;padding:10px;border-radius:8px;border:1px solid rgba(127,127,127,.45);background:rgba(127,127,127,.10);color:inherit;resize:vertical"></textarea>'
      + '<div style="display:flex;gap:8px;margin-top:10px;align-items:center"><button class="sv" style="' + bt + ';font-weight:600">Save</button><button class="rs" style="' + bt + '">Back to the original</button><button class="cn" style="' + bt + '">Cancel</button><span class="cc" style="margin-left:auto;font-size:12px;opacity:.7"></span></div>');
    var ta = o.querySelector('.ct'), cc = o.querySelector('.cc');
    ta.value = cur != null ? cur : def;
    function count() { cc.textContent = ta.value.length + ' characters' + (ta.value.trim() === def.trim() ? ' · the original' : ' · edited'); }
    count(); ta.oninput = count;
    ['keydown', 'keyup', 'keypress'].forEach(function (ev) { ta.addEventListener(ev, function (e) { e.stopPropagation(); }); });
    o.querySelector('.rs').onclick = function () { ta.value = def; count(); };
    o.querySelector('.cn').onclick = function () { lobby(); };
    o.querySelector('.sv').onclick = function () {
      var v = ta.value.trim(); choice.cases = choice.cases || {};
      if (!v || v === def.trim()) delete choice.cases[pt.key]; else choice.cases[pt.key] = v;
      save(); lobby();
    };
    setTimeout(function () { try { ta.focus(); } catch (e) {} }, 50);
  }
  function startSession(o) {
    var btn = o.querySelector('.go'), err = o.querySelector('.e2'); btn.disabled = true; err.textContent = '';
    stepT = {}; cancelled = {}; rtSeen = {}; chunks = []; replyId = null; nextAt = 0; replyEnd = 0; RT.on = false; RT.total = null;
    lines = {}; typedEcho = []; var mb0 = $('.msgs'); if (mb0) mb0.innerHTML = ''; var l0 = $('.lat'); if (l0) l0.style.display = 'none';
    audio().resume();                                            // sound needs this click
    var params = {}; params[SESSION] = { patient: choice.patient, language: choice.language, difficulty: choice.difficulty, local_model: choice.model, auto_quant: choice.autoQuant !== false, thinking: !!choice.thinking, gpus: String(choice.gpus || GPUS[0][0]).replace(' (coming)', ''), face: choice.face === '3D avatar' ? '3D avatar' : choice.face === 'FlashHead Lite' ? 'Photo, FlashHead Lite (whole face and head, 5.5 GB of GPU)' : 'Photo, driven (the whole face lives)',
      stt: BSTT ? 'In the browser (Whisper; only text is sent)' : 'Whisper large-v3-turbo (GPU)' };
    params[SESSION].emotion_strength = ({ 'Subtle': 0.8, 'Strong': 2.4, 'Off': 0 })[choice.emotion] != null ? ({ 'Subtle': 0.8, 'Strong': 2.4, 'Off': 0 })[choice.emotion] : 1.6;
    var myCase = (choice.cases || {})[choice.patient];
    if (myCase) params[SESSION]['case'] = '[[replace]]' + myCase;   // the case as edited in the lobby, instead of the built-in one
    ctx.saveState({ choice: choice, settings: settings }, true);
    ctx.run({ params: params }).then(function (r) {
      phase = 'getting-ready'; startedAt = Date.now(); sessionSteps = []; steps = {};
      markLocal('run', 'done', 'run #' + (r && r.job || '?')); markLocal('worker', 'doing', 'waiting for a free worker');
      markLocal('media', 'doing', 'press the camera button above to allow it');
      startCamera(true).catch(function () { return startCamera(false).catch(function () {}); });
      startSpeech();
      readyView();
    }).catch(function (e) { btn.disabled = false; err.textContent = e.message; });
  }
  function markLocal(id, state, detail) { steps[id] = { state: state, detail: detail }; if (phase === 'getting-ready') readyView(); }
  var LOCAL = [['run', 'Session started'], ['worker', 'Worker assigned'], ['media', 'Your camera and microphone'], ['stt', 'Speech recognition (in your browser)']];
  // speech recognition on this computer: Whisper in the page (EsaSim's ctx.camera.transcribe); the session gets text
  var BSTT = !!(ctx.camera && typeof ctx.camera.transcribe === 'function');
  var sttState = { ready: false, failed: !BSTT, chain: Promise.resolve(), hooked: false };
  function langCode() { return choice.language === 'Italiano' ? 'it' : 'en'; }
  function startSpeech() {
    if (!BSTT) { markLocal('stt', 'done', 'on the worker (this EsaSim has no speech recognition in the browser yet)'); return; }
    if (!sttState.hooked) {
      sttState.hooked = true;
      ctx.camera.onSpeechProgress(function (p) {
        if (sttState.ready || !p || p.progress == null || !p.file || !/onnx/.test(p.file)) return;
        steps.stt = { state: 'doing', detail: 'downloading the model (once): ' + p.progress + '%', progress: p.progress / 100 };
        if (phase === 'getting-ready') readyView();
      });
    }
    markLocal('stt', 'doing', 'loading Whisper in your browser');
    ctx.camera.speech({ language: langCode(), model: langCode() === 'en' ? 'base' : 'small' }).then(function (d) {
      sttState.ready = true; sttState.failed = false;
      markLocal('stt', 'done', 'Whisper ' + String(d.model || '').split('-').pop() + ' on ' + (d.device === 'webgpu' ? 'your graphics card' : 'your processor (slower)'));
    }).catch(function (e) {
      sttState.failed = true;
      markLocal('stt', 'error', (e && e.message || 'failed') + ': your voice goes to the worker instead');
    });
  }
  var NOISE = /^\s*(?:[(\[*♪][^)\]*♪]*[)\]*♪]\s*)+$|^\W*(?:thank you\.?|thanks for watching\.?|you\.?|grazie\.?)\W*$/i;
  var BACKCH = /^\W*(?:m+h?m+|mhm+|uh[- ]?huh|hmm+|yeah|yes|ok(?:ay)?|right|sure|i see|s[iì]|certo|gi[aà]|ah|eh|oh)\W*$/i;
  function transcribeUtt(buf, utt) {
    var secs = buf.length / 16000, sum = 0, tEnd = performance.now();
    for (var i = 0; i < buf.length; i++) sum += buf[i] * buf[i];
    if (secs < 0.35 || Math.sqrt(sum / Math.max(1, buf.length)) / 32768 < 0.002) return;
    sttState.chain = sttState.chain.then(function () {
      var t = performance.now();
      return ctx.camera.transcribe(buf, { language: langCode() }).then(function (r) {
        var text = String(r && r.text || '').trim();
        if (NOISE.test(text)) text = '';                  // (clears throat), [music], *cough*: Whisper naming a noise
        if (text && !BACKCH.test(text)) { interrupt('voice'); rtStart(tEnd, (performance.now() - tEnd) / 1000); }   // real words: the patient stops for you; the round trip counts from the end of them
        if (text) send('patient_control', { text: text, spoken: true, utt: utt, secs: +secs.toFixed(2), stt_s: +((performance.now() - t) / 1000).toFixed(2) });
      }).catch(function (e) {
        // usually the graphics card ran out of memory (the worker's models on the same GPU) or the WebGPU device was
        // lost: this utterance goes to the worker, and Whisper here is loaded again once before giving up on it
        sttState.failed = true;
        sttState.retries = (sttState.retries || 0) + 1;
        var again = sttState.retries <= 1;
        toast('Speech recognition in the browser stopped (' + (e && e.message || 'error') + '): ' + (again ? 'this time your voice goes to the worker; restarting it here' : 'your voice goes to the worker now'), 6000);
        console.warn('[virtual patient] browser Whisper failed', e);
        var msg = { utt: utt, seq: 0, pcm: b64(buf), rate: 16000, final: true, t: Date.now() / 1000 };
        if (again) setTimeout(function () {
          ctx.camera.speech({ language: langCode(), model: langCode() === 'en' ? 'base' : 'small', reload: true }).then(function () {
            sttState.failed = false; sttState.ready = true;
            toast('Speech recognition is back in your browser', 3000);
          }).catch(function () { /* stays with the worker */ });
        }, 1500);
        return ctx.send('voice', msg).catch(function () {});
      });
    });
  }
  var stepT = {};                                   // when each step was first seen running, and when it ended (this page's clock)
  function stepTime(s) {
    var k = s.id || s.label, r = stepT[k] || (stepT[k] = {}), now = Date.now();
    if (s.state === 'doing' && !r.t0) r.t0 = now;
    if ((s.state === 'done' || s.state === 'error') && !r.t1) { r.t1 = now; if (!r.t0) r.t0 = r.prev || now; }
    if (s.state === 'todo' || !s.state) r.prev = now;      // a step that goes straight to done: timed from when it was last seen waiting
    var secs = s.seconds != null ? +s.seconds : r.t1 ? (r.t1 - r.t0) / 1000 : r.t0 ? (now - r.t0) / 1000 : null;
    if (secs == null) return '';
    return (secs < 10 ? secs.toFixed(1) : Math.round(secs)) + ' s' + (s.state === 'doing' ? '…' : '');
  }
  function readyView() {
    if (phase !== 'getting-ready') return;
    var all = LOCAL.map(function (l) { var s = steps[l[0]] || { state: 'todo' }; return { id: l[0], label: l[1], state: s.state, detail: s.detail, progress: s.progress }; })
      .concat(sessionSteps.filter(function (s) { return s.id !== 'worker'; }));
    var gpu = sessionSteps.filter(function (s) { return s.id === 'worker'; })[0];
    if (gpu && gpu.detail) all[1].detail = gpu.detail;
    var secs = Math.round((Date.now() - startedAt) / 1000);
    var html = '<h2>Getting the session ready</h2><div class="sub">' + esc(patientOf(choice.patient).name) + ' will be with you in a moment · ' + secs + ' s</div><div class="steps">'
      + all.map(function (s) {
        var pct = s.progress != null ? Math.max(0, Math.min(100, Math.round(100 * s.progress))) : 0;
        var pr = s.progress != null && s.state === 'doing' ? '<div style="display:flex;align-items:center;gap:8px"><div class="pb" style="flex:1"><b style="width:' + pct + '%"></b></div>'
          + '<span style="font-size:12px;font-variant-numeric:tabular-nums;min-width:34px;text-align:right;color:#cbd5e1">' + pct + '%</span></div>' : '';
        return '<div class="st ' + (s.state || 'todo') + '"><span class="ic">' + (s.state === 'done' ? '✓' : s.state === 'error' ? '!' : '') + '</span><div><div>' + esc(s.label) + '</div>'
          + (s.detail ? '<div class="d">' + esc(s.detail) + '</div>' : '')
          + (s.where ? '<div class="d" style="color:#7dd3fc">▸ ' + esc(s.where) + '</div>' : '') + pr + '</div><span class="s">' + stepTime(s) + '</span></div>';
      }).join('') + '</div>'
      + (lastLog ? '<div class="note" style="font-family:ui-monospace,monospace;font-size:11px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">' + esc(lastLog) + '</div>' : '')
      + '<button class="go" style="background:#232834">Cancel</button>';
    if (!ov || !ov.querySelector('.steps')) overlay(html); else ov.querySelector('.card').innerHTML = html;
    ov.classList.toggle('ask', !!(steps.media && steps.media.state === 'doing'));   // room for EsaSim's camera card at the top
    ov.querySelector('.go').onclick = function () { send('patient_control', { end: true }); toast('Stopping the session…'); };
  }
  setInterval(function () { if (phase === 'getting-ready') readyView(); if (phase === 'call') { var s = Math.floor((Date.now() - callStart) / 1000); $('.clk').textContent = ('0' + Math.floor(s / 60)).slice(-2) + ':' + ('0' + s % 60).slice(-2); } }, 1000);
  function goLive() {
    if (phase === 'call') return;
    phase = 'call'; callStart = Date.now(); closeOverlay(); updateBar(); setPState('listening');
    toast((remote.name || 'The patient') + ' joined. Say hello.', 3500);
  }
  function ended(reason) {
    if (phase === 'ended' || phase === 'lobby') return;
    phase = 'ended'; stopRec(); stopCamera(); VAD.speaking = false; VAD.cur = []; VAD.curN = 0; trainee.talking = false; pip.classList.remove('talk'); clearTimeout(VAD.cutT); if (replyId) cancelled[replyId] = true; cap.style.display = 'none'; updateBar(); setPState('ended');
    var o = overlay('<h2>Session ended</h2><div class="sub">' + esc(reason || '') + '</div><div class="note">The transcript is in the Transcript dialog and in the run\'s results (session.md, turns.jsonl).</div><button class="go">New session</button>');
    o.querySelector('.go').onclick = function () { lobby(); };
  }

  // ------------------------------------------------------------------ live data from the session
  var seen = {}, pstate = 'waiting';
  function setPState(s) {
    pstate = s;
    var i = $('.tag i'); i.style.background = s === 'speaking' ? '#22c55e' : s === 'thinking' ? '#f59e0b' : s === 'listening' ? '#60a5fa' : '#64748b';
    $('.tst').textContent = s === 'thinking' ? (choice.thinking ? 'thinking…' : 'writing a reply…') : s === 'ended' ? 'left the call' : '';
  }
  function onItem(it) {
    var d = it.data || {}; if (typeof d !== 'object') return;
    if (it.channel === 'camera_request' && d.picture) { var f = frameData(768); if (f) send('camera', { image: f, request: d.id, kind: 'request' }); return; }
    if (it.channel === 'log') { lastLog = d.text || ''; return; }
    if (it.channel === 'transcript') { addLine(d); return; }
    if (d.type === 'hello') { remote.name = d.name; $('.nm').textContent = d.name; $('.ttl').textContent = 'Session with ' + d.name; }
    else if (d.type === 'idle') addIdle(d);
    else if (d.type === 'face') { photo.size = d.size; photo.region = d.region; photo.box = d.box || null; photo.driven = !!d.driven; photo.idle = []; photo.idleN = 0; photo.idleI = 0; loadPhoto(ctx.assets.find([d.photo, 'avatar/photo/' + d.name, d.name].filter(Boolean))); }
    else if (d.type === 'checklist') {
      sessionSteps = d.steps || []; steps.worker = { state: 'done', detail: '' };
      var fs = sessionSteps.filter(function (s) { return s.id === 'face' && s.state === 'done'; })[0];
      if (fs && /^3D/.test(fs.detail || '')) setPhotoMode(false);
      if (phase === 'getting-ready') readyView();
      if (sessionSteps.some(function (s) { return s.id === 'ready' && s.state === 'done'; }) && phase === 'getting-ready') goLive();
    }
    else if (d.type === 'state') { if (d.affect) setAffect(d.affect); if (phase === 'call' && d.state !== 'speaking') setPState(d.state); }
    else if (d.type === 'affect') setAffect(d.affect || d);
    else if (d.type === 'silent') { rtStop(false); if (phase === 'call') setPState('listening'); toast($('.nm').textContent + ' stays silent', 2500); }
    else if (d.type === 'audio') { setAffect(d.affect); if (phase === 'call') playChunk(d); }
    else if (d.type === 'heard') { if (settings.captions && d.text) { you.textContent = 'You: ' + d.text; you.style.display = 'block'; clearTimeout(you._t); you._t = setTimeout(function () { you.style.display = 'none'; }, 6000); } }
    else if (d.type === 'latency') { RT.server = +d.seconds; rtDraw(); }
    else if (d.type === 'memory') showMem(d);
    else if (d.type === 'worker_memory') showWorkerMem(d);
    else if (d.type === 'error') toast(d.text, 6000);
    else if (d.type === 'ended') ended(d.reason === 'ended by the trainee' ? 'You ended the session.' : d.reason === 'error' ? 'The session stopped with an error: see the Log.' : 'The session reached its time limit.');
  }
  function update() {
    var x = ctx.input('live'); if (!x || !x.stream) return;
    var now = Date.now() / 1000;
    x.stream.forEach(function (it) {
      var k = it.id != null ? it.id : it.t + '|' + it.channel; if (seen[k]) return; seen[k] = 1;
      if (it.t && it.t < now - 20 && it.data && (it.data.type === 'audio' || it.channel === 'camera_request')) return;   // old sound after a reload
      onItem(it);
    });
  }
  ctx.on('update', update);
  ctx.on('run', function () {
    var r = ctx.run;
    if (phase === 'getting-ready' && r.status === 'running') markLocal('worker', steps.worker && steps.worker.state === 'done' ? 'done' : 'doing', 'the session block is starting on a worker');
    if ((phase === 'getting-ready' || phase === 'call') && r && !r.active && r.status && r.status !== 'queued') ended(r.status === 'failed' ? 'The session stopped with an error: see the Log.' : r.status === 'canceled' ? 'The run was stopped.' : 'The session is over.');
  });

  // ------------------------------------------------------------------ chat and transcript
  var lines = {}, typedEcho = [];
  function callT() { return callStart ? (Date.now() - callStart) / 1000 : null; }
  function addLine(d) {
    if (d.who === 'trainee' && d.via === 'typed') {   // what you typed is shown when you send it: not again from the session
      if (d.local) typedEcho.push(d.text);
      else { var k = typedEcho.indexOf(d.text); if (k >= 0) { typedEcho.splice(k, 1); return; } }
    }
    var box = $('.msgs'), id = d.rid ? 'p' + d.rid : 't' + Object.keys(lines).length;
    var el = lines[id] && d.update ? lines[id] : document.createElement('div');
    el.className = 'msg' + (d.who === 'trainee' ? ' me' : '') + (d.via === 'typed' ? ' typed' : '');
    var tm = d.t != null ? ('0' + Math.floor(d.t / 60)).slice(-2) + ':' + ('0' + Math.floor(d.t % 60)).slice(-2) : '';
    el.innerHTML = '<div class="w">' + esc(d.who === 'trainee' ? 'You' : d.name) + ' · ' + tm + (d.affect ? ' · ' + esc(d.affect.emotion) : '') + (d.picture ? ' · picture' : '') + (d.via === 'typed' ? ' · typed' : '') + '</div>'
      + esc(d.interrupted ? (d.heard || '') : d.text) + (d.interrupted ? ' <span class="cut">(you cut in)</span>' : '');
    if (!lines[id] || !d.update) { box.appendChild(el); lines[id] = el; }
    box.scrollTop = box.scrollHeight;
  }
  function sendTyped() {
    var inp = $('.compose input'), t = inp.value.trim(); if (!t || phase !== 'call') return;
    inp.value = ''; interrupt('typed'); rtStart(performance.now(), 0); send('patient_control', { text: t });
    addLine({ who: 'trainee', text: t, via: 'typed', t: callT(), local: true });   // in the chat at once
  }
  $('.compose .snd').onclick = sendTyped;
  $('.compose input').onkeydown = function (e) { e.stopPropagation(); if (e.key === 'Enter') sendTyped(); };
  $('.side .x').onclick = function () { toggleSide(false); };
  function toggleSide(on) { var s = $('.side'); on = on == null ? s.style.display !== 'flex' : on; s.style.display = on ? 'flex' : 'none'; $('.b-chat').classList.toggle('on', on); }

  // ------------------------------------------------------------------ sharing a picture
  function sharePicture(dataUrl, text) {
    if (phase !== 'call') { toast('Start the session first.'); return; }
    interrupt('picture'); send('patient_control', { picture: dataUrl, text: text || '' });
    toast('Picture shared with ' + (remote.name || 'the patient'));
  }
  $('.file').onchange = function () {
    var f = this.files && this.files[0]; this.value = ''; if (!f) return;
    createImageBitmap(f).then(function (bmp) {
      var s = Math.min(1, 1024 / Math.max(bmp.width, bmp.height)), c = document.createElement('canvas'); c.width = Math.round(bmp.width * s); c.height = Math.round(bmp.height * s);
      c.getContext('2d').drawImage(bmp, 0, 0, c.width, c.height); sharePicture(c.toDataURL('image/jpeg', .85), $('.compose input').value.trim()); $('.compose input').value = '';
    }).catch(function () { toast('That file is not a picture this browser can open.'); });
  };
  $('.compose .att').onclick = function () { $('.file').click(); };

  // ------------------------------------------------------------------ the control bar
  function menu(cls, html) {
    var m = $('.' + cls), open = m.style.display === 'block';
    ctx.el.querySelectorAll('.menu').forEach(function (x) { x.style.display = 'none'; });
    if (open) return null;
    m.innerHTML = html; m.style.display = 'block';
    var b = $('.b-' + cls.slice(2) + 'm') || $('.b-' + cls.slice(2)), r = b.getBoundingClientRect(), rr = root.getBoundingClientRect();
    m.style.left = Math.max(6, Math.min(rr.width - m.offsetWidth - 6, r.left - rr.left + r.width / 2 - m.offsetWidth / 2)) + 'px';
    return m;
  }
  document.addEventListener('pointerdown', function (e) { if (!e.target.closest('.menu') && !e.target.closest('.cb')) ctx.el.querySelectorAll('.menu').forEach(function (x) { x.style.display = 'none'; }); });
  var meterT = null;
  function deviceMenu(kind) {
    var isMic = kind === 'mic', list = isMic ? devices.audioDevices : devices.devices, cur = isMic ? settings.micId : settings.camId;
    var on = isMic ? micOn : camOn;
    var items = list.length ? list.map(function (d, i) { return '<button class="mi dev' + (d.id === cur || (!cur && i === 0) ? ' sel' : '') + '" data-id="' + esc(d.id) + '">' + esc(d.label || (isMic ? 'Microphone ' : 'Camera ') + (i + 1)) + '</button>'; }).join('')
      : '<div class="hint">' + (NO_VOICE ? 'This EsaSim gives views no microphone yet.' : 'Allow the camera and the microphone (the camera button at the top of the call) to choose a device.') + '</div>';
    var html = isMic
      ? '<h4>Microphone</h4>' + items + '<div class="sep"></div><h4>Input level</h4><div class="meter"><b></b></div>'
        + '<label>Sensitivity <input type="range" min="4" max="30" step="1" class="sen" value="' + settings.sensitivity + '"></label>'
        + '<div class="sep"></div><button class="mi tog">' + (on ? 'Mute the microphone' : 'Unmute the microphone') + '</button>'
      : '<h4>Camera</h4>' + items + '<div class="sep"></div>'
        + '<label class="sw">Show me in the corner <input type="checkbox" class="sv"' + (settings.selfView ? ' checked' : '') + '></label>'
        + '<label class="sw">Mirror my picture <input type="checkbox" class="mir"' + (settings.mirror !== false ? ' checked' : '') + '></label>'
        + '<div class="sep"></div><button class="mi tog">' + (on ? 'Turn the camera off' : 'Turn the camera on') + '</button>';
    var m = menu('m-' + kind, html);
    clearInterval(meterT);
    if (!m) return;
    if (!list.length && ctx.camera && typeof ctx.camera.devices === 'function') {     // the names, without opening anything
      ctx.camera.devices().then(function (dv) {
        if (!dv || !((dv.devices || []).length + (dv.audioDevices || []).length)) return;
        devices = { devices: dv.devices || [], audioDevices: dv.audioDevices || [], speakers: dv.speakers || devices.speakers };
        if (m.style.display === 'block') { m.style.display = 'none'; deviceMenu(kind); }
      }).catch(function () {});
    }
    m.querySelectorAll('[data-id]').forEach(function (b) { b.onclick = function () {
      if (isMic) settings.micId = b.getAttribute('data-id'); else settings.camId = b.getAttribute('data-id');
      save(); m.style.display = 'none'; clearInterval(meterT);
      startCamera(camOn || !isMic).then(function () { toast((isMic ? 'Microphone: ' : 'Camera: ') + b.textContent); }).catch(function () {});
    }; });
    m.querySelector('.tog').onclick = function () { m.style.display = 'none'; clearInterval(meterT); if (isMic) toggleMic(); else toggleCam(); };
    if (isMic) {
      m.querySelector('.sen').oninput = function () { settings.sensitivity = +this.value; save(); };
      var bar = m.querySelector('.meter b');
      meterT = setInterval(function () { if (m.style.display !== 'block') { clearInterval(meterT); return; } bar.style.width = (micOn ? Math.max(0, Math.min(1, (VAD.level + 60) / 45)) * 100 : 0) + '%'; bar.style.background = VAD.speaking ? '#22c55e' : '#64748b'; }, 80);
    } else {
      m.querySelector('.sv').onchange = function () { settings.selfView = this.checked; pip.style.display = this.checked ? '' : 'none'; save(); };
      m.querySelector('.mir').onchange = function () { settings.mirror = this.checked; save(); };
    }
  }
  function toggleMic() { micOn = !micOn; if (!micOn && VAD.speaking) endUtt(); updateBar(); toast(micOn ? 'Microphone on' : 'Microphone muted'); }
  function toggleCam() { if (camOn) { startCamera(false).then(function () { camOn = false; pg.clearRect(0, 0, pipCanvas.width, pipCanvas.height); pip.querySelector('.off').style.display = 'flex'; updateBar(); }); } else startCamera(true); }
  $('.b-mic').onclick = function () { toggleMic(); };
  $('.b-cam').onclick = function () { toggleCam(); };
  $('.b-micm').onclick = function () { deviceMenu('mic'); };
  $('.b-camm').onclick = function () { deviceMenu('cam'); };
  $('.b-pic').onclick = function () {
    var m = menu('m-pic', '<h4>Share a picture</h4><button class="mi snap">A snapshot of your camera</button><button class="mi pick">Choose an image…</button>'); if (!m) return;
    m.querySelector('.snap').onclick = function () { m.style.display = 'none'; var f = frameData(1024); if (f) sharePicture(f); else toast('Your camera is off.'); };
    m.querySelector('.pick').onclick = function () { m.style.display = 'none'; $('.file').click(); };
  };
  $('.b-rec').onclick = function () { if (rec) stopRec(); else startRec(); };
  $('.b-cc').onclick = function () { settings.captions = !settings.captions; save(); if (!settings.captions) { cap.style.display = 'none'; you.style.display = 'none'; } updateBar(); };
  $('.b-chat').onclick = function () { toggleSide(); };
  $('.b-set').onclick = function () {
    var m = menu('m-set', '<h4>Audio</h4><label>Patient\'s volume <input type="range" min="0" max="1.5" step="0.05" class="vol" value="' + settings.volume + '"></label>'
      + '<label>Voice sensitivity <input type="range" min="4" max="30" step="1" class="sen" value="' + settings.sensitivity + '"></label>'
      + '<label>Pause that ends your turn <input type="range" min="300" max="2000" step="50" class="end" value="' + settings.endMs + '"></label>'
      + '<h4>Video</h4><label>Show my camera <input type="checkbox" class="sv"' + (settings.selfView ? ' checked' : '') + '></label>'
      + '<h4>Devices</h4><button class="mi dm">Microphone…</button><button class="mi dc">Camera…</button>'
      + '<div class="mi" style="color:#8b93a7;white-space:normal;font-size:11px">Speaker: the browser\'s output (' + (devices.speakers.length || '?') + ' found)</div>');
    if (!m) return;
    m.querySelector('.vol').oninput = function () { settings.volume = +this.value; if (gainNode) gainNode.gain.value = settings.volume; save(); };
    m.querySelector('.sen').oninput = function () { settings.sensitivity = +this.value; save(); };
    m.querySelector('.end').oninput = function () { settings.endMs = +this.value; save(); };
    m.querySelector('.sv').onchange = function () { settings.selfView = this.checked; pip.style.display = this.checked ? '' : 'none'; save(); };
    m.querySelector('.dm').onclick = function () { m.style.display = 'none'; deviceMenu('mic'); };
    m.querySelector('.dc').onclick = function () { m.style.display = 'none'; deviceMenu('cam'); };
  };
  $('.b-end').onclick = function () {
    if (phase === 'call' || phase === 'getting-ready') { send('patient_control', { end: true }); toast('Ending the session…'); }
  };
  ctx.el.addEventListener('keydown', function (e) { if (e.target.tagName === 'INPUT') return; if (e.key === 'm' || e.key === 'M') toggleMic(); if (e.key === 'v' || e.key === 'V') toggleCam(); });
  function updateBar() {
    var inCall = phase === 'call', bm = $('.b-mic'), bc = $('.b-cam');
    bm.innerHTML = svg(micOn ? 'mic' : 'micoff'); bm.classList.toggle('bad', !micOn); $('.b-micm').classList.toggle('bad', !micOn);
    bc.innerHTML = svg(camOn ? 'cam' : 'camoff'); bc.classList.toggle('bad', !camOn && phase !== 'lobby'); $('.b-camm').classList.toggle('bad', !camOn && phase !== 'lobby');
    $('.b-pic').disabled = !inCall; $('.b-rec').disabled = !inCall; $('.b-rec').classList.toggle('bad', !!rec);
    $('.b-cc').classList.toggle('on', settings.captions); $('.b-end').disabled = !(inCall || phase === 'getting-ready');
    pip.style.display = settings.selfView ? '' : 'none';
  }
  // the picture-in-picture can be dragged to any corner
  (function drag() {
    var sx, sy, ox, oy, on = false;
    pip.addEventListener('pointerdown', function (e) { on = true; sx = e.clientX; sy = e.clientY; var r = pip.getBoundingClientRect(), s = stage.getBoundingClientRect(); ox = r.left - s.left; oy = r.top - s.top; pip.setPointerCapture(e.pointerId); pip.style.cursor = 'grabbing'; });
    pip.addEventListener('pointermove', function (e) { if (!on) return; var s = stage.getBoundingClientRect(); pip.style.left = Math.max(6, Math.min(s.width - pip.offsetWidth - 6, ox + e.clientX - sx)) + 'px'; pip.style.top = Math.max(6, Math.min(s.height - pip.offsetHeight - 6, oy + e.clientY - sy)) + 'px'; pip.style.right = 'auto'; pip.style.bottom = 'auto'; });
    pip.addEventListener('pointerup', function () { on = false; pip.style.cursor = 'grab'; });
  })();

  // ------------------------------------------------------------------ animation
  var clock = new THREE.Clock(), cur = {}, mouth = {}, blink = { next: 1.5, ph: -1 }, gaze = { x: 0, y: 0, tx: 0, ty: 0, next: 1 }, nod = 0, headE = { x: 0, y: 0, z: 0 };
  var qTmp = new THREE.Quaternion(), eTmp = new THREE.Euler();
  function setMorph(name, v) {
    AV.faces.forEach(function (m) { var i = m.morphTargetDictionary[name]; if (i != null) m.morphTargetInfluences[i] = v; });
  }
  function ease(a, b, k) { return a + (b - a) * k; }
  function tick() {
    var dt = Math.min(0.05, clock.getDelta()), t = clock.elapsedTime, dtMs = dt * 1000;
    if (avatar && AV.faces) {
      var A = AFFECT[affect.name] || {}, k = affect.k, W = {};
      // lip sync: the viseme segments of the sound playing now
      var weights = {}, speaking = false;
      if (ac) {
        var now = ac.currentTime - (ac.outputLatency || 0);
        for (var c = chunks.length - 1; c >= 0; c--) { var ch = chunks[c]; if (!cancelled[ch.reply] && now >= ch.from && now < ch.to) { if (ch.segs) weights = V.mouthAt(ch.segs, (now - ch.from) * 1000); speaking = true; break; } }
      }
      if (speaking && pstate !== 'speaking' && phase === 'call') setPState('speaking');
      if (!speaking && pstate === 'speaking' && ac && ac.currentTime > replyEnd + 0.3) setPState('listening');
      VIS.forEach(function (v) { W['viseme_' + v] = (weights[v] || 0) * (VGAIN[v] || 1); });
      Object.keys(ROUND).forEach(function (n) { var s = 0; Object.keys(ROUND[n]).forEach(function (v) { s += ROUND[n][v] * (weights[v] || 0); }); W[n] = Math.min(1, s); });
      W.mouthPressLeft = W.mouthPressRight = Math.min(1, .35 * (weights.PP || 0));
      var vo = Math.max(weights.aa || 0, weights.E || 0, weights.I || 0, weights.O || 0, weights.U || 0); W.jawOpen = .1 * vo * (1 - (weights.PP || 0));
      Object.keys(W).forEach(function (n) { var step = dtMs / (CLOSURE[n] ? 80 : 160), v = mouth[n] || 0; mouth[n] = v + Math.max(-step, Math.min(step, W[n] - v)); });
      // affect, eased; blinks; gaze
      var E = {};
      Object.keys(A).forEach(function (n) { if (n[0] !== '_') E[arkit(n)] = A[n] * k; });
      Object.keys(Object.assign({}, cur, E)).forEach(function (n) { cur[n] = ease(cur[n] || 0, E[n] || 0, 0.06); });
      blink.next -= dt * (A._blink || 1);
      if (blink.next <= 0 && blink.ph < 0) { blink.ph = 0; blink.next = 2 + Math.random() * 4; }
      var bv = 0; if (blink.ph >= 0) { blink.ph += dt / 0.2; bv = blink.ph < .35 ? blink.ph / .35 : 1 - (blink.ph - .35) / .65; if (blink.ph >= 1) blink.ph = -1; }
      gaze.next -= dt * (A._saccade || 1);
      if (gaze.next <= 0) {
        gaze.next = .6 + Math.random() * 2.2;
        var base = A._gaze || [0, 0], away = pstate === 'thinking' ? [.35 * (Math.random() < .5 ? -1 : 1), .2] : [0, 0], spread = pstate === 'thinking' ? .1 : speaking ? .12 : .06;
        gaze.tx = base[0] * k + away[0] + (Math.random() - .5) * spread * 2; gaze.ty = base[1] * k + away[1] + (Math.random() - .5) * spread;
      }
      gaze.x = ease(gaze.x, gaze.tx, .35); gaze.y = ease(gaze.y, gaze.ty, .35);
      var G = { eyeLookUpLeft: Math.max(0, gaze.y), eyeLookUpRight: Math.max(0, gaze.y), eyeLookDownLeft: Math.max(0, -gaze.y), eyeLookDownRight: Math.max(0, -gaze.y),
        eyeLookOutLeft: Math.max(0, gaze.x), eyeLookInRight: Math.max(0, gaze.x), eyeLookInLeft: Math.max(0, -gaze.x), eyeLookOutRight: Math.max(0, -gaze.x) };
      var listenBrow = pstate === 'listening' ? .05 : pstate === 'thinking' ? .15 : 0;
      // apply: everything at once (the strongest of mouth and affect for the mouth shapes)
      var all = {};
      Object.keys(cur).forEach(function (n) { all[n] = cur[n]; });
      Object.keys(mouth).forEach(function (n) { all[n] = Math.max(all[n] || 0, mouth[n]); });
      Object.keys(G).forEach(function (n) { all[n] = Math.min(1, G[n] * 1.6); });
      all.eyeBlinkLeft = Math.max(all.eyeBlinkLeft || 0, bv); all.eyeBlinkRight = Math.max(all.eyeBlinkRight || 0, bv);
      all.browInnerUp = Math.max(all.browInnerUp || 0, listenBrow);
      AV.faces.forEach(function (m) { for (var i = 0; i < m.morphTargetInfluences.length; i++) m.morphTargetInfluences[i] = 0; });
      Object.keys(all).forEach(function (n) { if (all[n] > 0.001) setMorph(n, Math.min(1, all[n])); });
      // head and neck: posture of the affect, sway, nods while you talk, a little movement with speech; breathing
      var H = A._head || [0, 0, 0];
      nod = trainee.talking ? ease(nod, Math.max(0, Math.sin((performance.now() - trainee.since) / 1000 * 2.4)) * .05, .1) : ease(nod, 0, .05);
      headE.x = ease(headE.x, H[0] * k + nod + Math.sin(t * .9) * .01 + (speaking ? Math.sin(t * 3.1) * .02 : 0) - gaze.y * .08, .08);
      headE.y = ease(headE.y, H[1] * k + Math.sin(t * .37) * .03 + gaze.x * .2, .05);
      headE.z = ease(headE.z, H[2] * k + Math.sin(t * .23) * .015, .05);
      turn('Head', headE.x * .6, headE.y * .6, headE.z * .6); turn('Bip01_Neck', headE.x * .4, headE.y * .4, headE.z * .4);
      turn('Bip01_Spine2', Math.sin(t * 1.5) * .012, 0, 0);
    }
    if (photo.on) drawPhoto(clock.elapsedTime); else renderer.render(scene, camera);
    drawRec();
    var lv = Math.max(0, Math.min(1, (VAD.level + 60) / 45)); pip.querySelector('.lvl b').style.height = (micOn ? lv * 100 : 0) + '%';
    requestAnimationFrame(tick);
  }
  function turn(name, x, y, z) {            // a rotation in the camera's frame (x nods, y turns, z tilts), on top of the rest pose
    var b = AV.bones[name], r = AV.rest[name]; if (!b || !r) return;
    var pw = new THREE.Quaternion(); b.parent.getWorldQuaternion(pw);
    eTmp.set(x, y, z); qTmp.setFromEuler(eTmp);
    var local = pw.clone().invert().multiply(qTmp).multiply(pw);
    b.quaternion.copy(local.multiply(r));
  }
  requestAnimationFrame(tick);
  resize();
  updateBar();
  // where we are: a run going on (the page was reloaded) or the lobby
  if (ctx.run && ctx.run.active) { phase = 'getting-ready'; startedAt = Date.now(); markLocal('run', 'done', 'run #' + ctx.run.id); markLocal('worker', 'doing', ''); markLocal('media', 'todo', 'press the camera to allow it'); loadAvatar(patientOf(choice.patient).avatar).catch(function () {}); startSpeech(); readyView(); update(); startCamera(true).catch(function () {}); }
  else lobby();
  ctx.status('');
}
