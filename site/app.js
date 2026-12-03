/* Onboarding Inbox: draws data/demo.json. Every word comes from the data files; this script decides nothing. */
(function () {
  "use strict";
  // ?film=1 is for rendering the demo video frame by frame: it lets a script set the page's state and loads
  // film.js when one is present beside the page (it is not published). The page itself behaves the same.
  var FILM = /[?&]film=1\b/.test(location.search);
  var PHONE = window.matchMedia ? window.matchMedia("(max-width: 999px)") : { matches: false };
  var D = null, C = null, S = null;
  var state = { step: 1, reached: 1, approved: false, view: "message", stage: 1, focus: null, sheet: false, peek: null, focusLines: null, pinFid: null };
  var pinXY = null;   // where the pointer was when a stage row was clicked: hover is ignored until it moves
  var ticking = null;
  var app = document.getElementById("app");

  var ICON = {
    tick: '<svg viewBox="0 0 12 12" aria-hidden="true"><path d="M2.5 6.3l2.3 2.3 4.7-5" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    clock: '<svg viewBox="0 0 12 12" aria-hidden="true"><circle cx="6" cy="6" r="4.6" fill="none" stroke="currentColor" stroke-width="1.3"/><path d="M6 3.4V6l1.8 1.1" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/></svg>',
    arrow: '<svg viewBox="0 0 12 12" aria-hidden="true"><path d="M2.5 6h6.5M6.5 3.2L9.3 6 6.5 8.8" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>'
  };

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function icon(kind) {
    if (kind === "done") return '<span class="ic done">' + ICON.tick + "</span>";
    if (kind === "open") return '<span class="ic open">' + ICON.clock + "</span>";
    if (kind === "broker") return '<span class="ic broker">' + ICON.arrow + "</span>";
    if (kind === "muted") return '<span class="ic muted"></span>';
    return '<span class="ic ring"></span>';
  }
  function each(list, fn) { for (var i = 0; i < list.length; i++) fn(list[i]); }
  function stepData() { return D.steps[state.step - 1]; }
  function phase() { var s = stepData(); return state.approved ? s.after : s.before; }

  function header() {
    var tested = S ? '<button type="button" id="tested" aria-expanded="' + (state.sheet ? "true" : "false") + '">' + esc(C.tested) + "</button>" : "";
    return '<a class="skip" href="#approve">' + esc(C.skip) + '</a><header class="top"><div class="name">' + esc(C.title) + '<a class="tag" href="' + esc(C.sample_url) + '" target="_blank" rel="noopener" title="' +
      esc(D.note) + '">' + esc(C.sample) + "</a></div><nav>" + tested + '<a href="' + esc(C.code_url) + '" target="_blank" rel="noopener">' + esc(C.code) +
      "</a></nav></header>" + (D.standin ? '<div class="banner">' + esc(C.standin) + "</div>" : "");
  }

  // the tested result as the headline, filled from the scored table, and one plain sentence under it
  function hero() {
    var t = S && S.tables && S.tables[0], h = "";
    if (t && C.headline) h = C.headline.replace("{found}", t.rows[0][1]).replace("{wrong}", t.rows[1][1]);
    return '<section class="hero">' + (h ? '<h1 class="result">' + esc(h) + "</h1>" : "") + '<p class="lead">' + esc(C.intro) + "</p></section>";
  }

  function tracker() {
    var p = phase(), s = stepData();
    // the clock marks the stage being worked on now (the first one not done); later stages show an empty ring
    var current = 0;
    p.tracker.forEach(function (t, i) { if (!current && t.status !== "done") current = i + 1; });
    var rows = D.stages.map(function (st, i) {
      var t = p.tracker[i];
      var status = t.status === "done" ? "done" : (t.status === "open" && current === i + 1 ? "open" : "ring");
      var fed = (s.feeds || []).indexOf(st.n) >= 0 ? " fed" : "";
      var sel = state.view === "stage" && state.stage === st.n ? " sel" : "";
      return '<button type="button" class="stage' + fed + sel + '" data-stage="' + st.n + '" aria-pressed="' + (sel ? "true" : "false") + '"><span class="sname">' +
        esc(st.name) + '</span><span class="dtag">' + esc(st.tag) + "</span>" + icon(status) + "</button>";
    }).join("");
    var pct = (p.progress / 4) * 100;
    var m = D.messages[state.step - 1];
    var asof = state.step < state.reached ? '<div class="asof">' + esc(C.as_of.replace("{n}", m.day).replace("{kind}", m.kind)) +
      ' <button type="button" id="latest">' + esc(C.latest) + "</button></div>" : "";
    return '<section class="tracker"><div class="client">' + esc(D.client.name) + '</div><div class="kick">' + esc(D.client.kickoff) +
      "</div>" + asof + rows + '<p class="sr">' + esc(D.words.progress.replace("{n}", p.progress)) + "</p></section>";
  }

  // what the three marks mean, under the progress bar (readability pass)
  function iconKey() {
    if (!C.key) return "";
    var k = ["open", "broker", "done"];
    return '<div class="ikey">' + C.key.map(function (w, i) { return '<span>' + icon(k[i]) + esc(w) + "</span>"; }).join("") + "</div>";
  }

  function mlist() {
    var items = D.messages.map(function (m) {
      var cls = m.step === state.step ? "cur" : (m.step <= state.reached ? "reached" : "future");
      var done = m.step < state.reached || (m.step === state.step && state.approved);
      return '<li><button type="button" class="mrow ' + cls + '" data-step="' + m.step + '"' + (cls === "future" ? " disabled" : "") +
        (cls === "cur" ? ' aria-current="step"' : "") + '><span class="day">' + esc(C.day.replace("{n}", m.day)) + "</span><span>" + esc(m.kind) + "</span>" +
        (done ? '<span class="tick">' + ICON.tick + "</span>" : "") + "</button></li>";
    }).join("");
    var m = D.messages[state.step - 1];
    var canNext = state.approved && state.step < D.messages.length;
    var stepper = '<div class="stepper"><button type="button" data-go="-1" aria-label="' + esc(C.prev_label) + '"' + (state.step > 1 ? "" : " disabled") +
      '>‹</button><span>' + esc(C.day.replace("{n}", m.day)) + " · " + esc(m.kind) + " · " + state.step + " / " + D.messages.length +
      '</span><button type="button" data-go="1" aria-label="' + esc(C.next_label) + '"' + (canNext ? "" : " disabled") + ">›</button></div>";
    return stepper;
  }

  function source() {
    var s = stepData(), src = s.source;
    var lines = src.lines.map(function (l, i) {
      var n = i + 1, cls = "ln";
      if (l.tint) cls += " " + l.tint;
      if (l.muted) cls += " muted";
      return '<span class="' + cls + '" data-line="' + n + '">' + (esc(l.text) || "&nbsp;") + "</span>";
    }).join("");
    var att = src.attachments && src.attachments.length ? '<div class="att">' + esc(src.attachments.join(", ")) + "</div>" : "";
    return '<section class="source"><div class="shead"><div class="caps">' + esc(src.head) + '</div><div class="from">' + esc(src.from) +
      '</div><div class="sub">' + esc(src.sub) + '</div><div class="subject">' + esc(src.subject) + '</div></div><div class="body">' + lines + "</div>" + att +
      '<div class="fade" aria-hidden="true"></div></section>';
  }

  function rowKey(r, i) { return (r.fid || r.kind) + ":" + i; }
  function currentRows() {
    if (state.view === "stage") return phase().stage_views[state.stage - 1].rows;
    return phase().rows || [];
  }
  // The lines a row points at in the message on screen. A stage row from another message points at nothing here:
  // clicking it opens that message.
  function linesFor(key) {
    if (!key) return null;
    var r = currentRows().filter(function (x, i) { return rowKey(x, i) === key; })[0];
    if (!r || !r.lines || !r.lines.length) return null;
    if (state.view === "stage" && r.msg !== stepData().msg) return null;
    return r.lines;
  }

  function rowStatus(r) {
    if (r.kind === "question") return r.to === "broker" ? "broker" : "open";
    if (r.status === "done") return "done";
    if (r.status === "open") return "open";
    if (r.status === "muted") return "muted";
    return "ring";
  }

  // a found value still to be confirmed reads "To confirm"; a fact not given yet reads "Waiting"
  function word(st, r) { if (st === "open" && r && r.kind !== "question" && r.chip) st = "confirm"; var w = C.status_words && C.status_words[st]; return '<span class="sw ' + st + '">' + esc(w || "") + "</span>"; }
  function rowHtml(r, i, tickUpTo) {
    var key = rowKey(r, i);
    var st = rowStatus(r);
    if (ticking !== null && st === "done" && i >= tickUpTo) st = "ring";
    var away = state.view === "stage" && r.msg && r.msg !== stepData().msg;
    var lead = r.closing ? '<div class="finishes">' + esc(C.finishes) + "</div>" : "";
    var attrs = ' data-key="' + esc(key) + '"' + (r.fid ? ' data-fid="' + esc(r.fid) + '"' : "") +
      (r.msg ? ' data-msg="' + esc(r.msg) + '"' : "") + (away ? ' data-away="1"' : "");
    if (r.kind === "question") {
      return '<button type="button" class="row q' + (r.muted ? " muted" : "") + '"' + attrs + '><span class="lab">' + esc(r.label) +
        "</span>" + word(st, r) + '<span class="qtext">' + (r.muted && !r.note ? esc(r.value) : "&ldquo;" + esc(r.value) + "&rdquo;") +
        (r.note ? '<span class="note">' + esc(r.note) + "</span>" : "") + "</span></button>";
    }
    var val = r.chip ? '<span class="chip">' + esc(r.value) + "</span>" : esc(r.value);
    if (r.was) val += '<span class="was">' + esc(r.was) + "</span>";
    if (r.note) val += '<span class="note">' + esc(r.note) + "</span>";
    if (r.under) val += '<span class="under">' + esc(r.under) + "</span>";
    var peek = "";
    if (state.peek === key && r.lines && r.lines.length && state.view === "message") {
      peek = '<span class="peek">' + esc(r.lines.map(function (n) { return stepData().source.lines[n - 1].text; }).join("\n")) + "</span>";
    }
    return lead + '<button type="button" class="row' + (r.muted ? " muted" : "") + (away ? " away" : "") + (r.closing ? " closing" : "") + '"' + attrs + '><span class="lab">' +
      esc(r.label) + '</span><span class="val">' + val + "</span>" + word(st, r) + peek + "</button>";
  }

  function facts() {
    if (state.sheet && S) { lastFoot = ""; return sheetHtml(); }
    var s = stepData(), head, rows, foot = "";
    var list = currentRows();
    var tickUpTo = ticking === null ? 1e9 : ticking;
    if (state.view === "stage") {
      var sv = phase().stage_views[state.stage - 1], st = D.stages[state.stage - 1];
      head = '<div class="head"><div class="label" id="panel-label" tabindex="-1">' + esc(st.name + " · " + st.tag) + '</div><div class="problem">' + esc(sv.line) + "</div></div>";
      rows = list.map(function (r, i) { return rowHtml(r, i, tickUpTo); }).join("");
      foot = '<div class="foot"><button type="button" class="btn next" id="back">' + esc(C.back) + "</button></div>";
    } else {
      head = '<div class="head"><div class="label">' + esc(s.panel) + '</div><div class="problem">' + esc(s.problem.join(" ")) + "</div></div>";
      rows = list.map(function (r, i) { return rowHtml(r, i, tickUpTo); }).join("");
      var last = state.step === D.steps.length;
      if (!state.approved) {
        foot = '<div class="foot"><span class="wait">' + esc(s.type === "followup" ? C.waiting_followup : C.waiting) +
          '</span><div class="btns"><button type="button" class="btn approve" id="approve">' +
          esc(C.approve) + "</button></div></div>";
      } else {
        // Next appears only once the ticks have run, so a double click on Approve cannot skip a step
        foot = '<div class="foot">' + (last && C.end ? '<span class="wait end">' + esc(C.end) + "</span>" : "") + '<div class="btns"><span class="btn approved" id="approved" tabindex="-1">' + ICON.tick + esc(C.approved) + "</span>" +
          (ticking === null ? '<button type="button" class="btn next" id="next">' + esc(last ? C.again : C.next) + "</button>" : "") + "</div></div>";
      }
    }
    lastFoot = foot;   // the controls (Approve, Next, Back) sit in the row with the stepper, above the facts
    return '<div class="facts-wrap"><div class="facts">' + head + '<div class="rows">' + rows + "</div></div></div>";
  }

  var lastFoot = "";
  function sheetHtml() {
    var html = '<div class="facts-wrap sheet-wrap"><div class="sheet" role="region" aria-labelledby="sheet-title">';
    S.tables.forEach(function (t, i) {
      html += '<div class="caps"' + (i === 0 ? ' id="sheet-title" tabindex="-1"' : "") + ">" + esc(t.title) + "</div><table><tr>" +
        t.head.map(function (h) { return "<th>" + esc(h) + "</th>"; }).join("") + "</tr>" +
        t.rows.map(function (r) { return "<tr>" + r.map(function (c) { return "<td>" + esc(c) + "</td>"; }).join("") + "</tr>"; }).join("") +
        "</table>" + (t.line ? '<div class="line">' + esc(t.line) + "</div>" : "");
    });
    if (S.note) html += '<div class="line note">' + esc(S.note) + "</div>";
    html += '<div class="sheet-foot"><a href="' + esc(C.readme_url) + '" target="_blank" rel="noopener">' + esc(C.sheet_more) +
      '</a><button type="button" class="close" id="sheetclose">' + esc(C.close) + "</button></div></div></div>";
    return html;
  }

  // Hover and keyboard focus change classes in place: no redraw, so scroll positions stay where the visitor left them.
  function paintFocus() {
    var srcEl = app.querySelector(".source");
    if (!srcEl) return;
    var pinned = !!pinXY && state.focusLines;
    var lines = (pinned || (!state.focus && state.focusLines)) ? state.focusLines : linesFor(state.focus);
    srcEl.classList.toggle("dim", !!lines);
    each(srcEl.querySelectorAll(".ln"), function (el) {
      el.classList.toggle("focus", !!lines && lines.indexOf(Number(el.dataset.line)) >= 0);
    });
    each(app.querySelectorAll(".row"), function (el) {
      el.classList.toggle("hot", pinned ? (!!state.pinFid && el.dataset.fid === state.pinFid) : el.dataset.key === state.focus);
    });
    // on the phone the page scrolls to a line only once, when a stage row opens its message (in go())
    if (lines && !PHONE.matches) showLine(lines[0]);
  }
  // Bring a line into view inside the message panel only (never scrolls the page itself on desktop).
  function showLine(n) {
    var srcEl = app.querySelector(".source"), el = srcEl && srcEl.querySelector('.ln[data-line="' + n + '"]');
    if (!el) return;
    if (PHONE.matches) { if (state.pinFid) el.scrollIntoView({ block: "center" }); return; }
    var head = srcEl.querySelector(".shead"), hh = head ? head.offsetHeight : 0;
    var top = el.offsetTop - srcEl.offsetTop, bottom = top + el.offsetHeight;
    if (top - hh < srcEl.scrollTop + 8) srcEl.scrollTop = Math.max(0, top - hh - 24);
    else if (bottom > srcEl.scrollTop + srcEl.clientHeight - 8) srcEl.scrollTop = bottom - srcEl.clientHeight + 24;
  }
  function paintFade() {
    var srcEl = app.querySelector(".source");
    if (srcEl) srcEl.classList.toggle("more", srcEl.scrollHeight - srcEl.scrollTop - srcEl.clientHeight > 4);
  }
  // On opening a message, its flagged line (the orange one) is brought into view; the head stays pinned above it.
  function showProblemLine() {
    var srcEl = app.querySelector(".source");
    if (!srcEl || state.view !== "message" || PHONE.matches) return;
    var el = srcEl.querySelector(".ln.blank, .ln.question");
    if (el) showLine(Number(el.dataset.line));
  }

  function render(keep) {
    if (!D) return;
    var active = document.activeElement, focusId = null, focusKey = null;
    if (active && app.contains(active)) { focusId = active.id || null; focusKey = active.dataset ? active.dataset.key || active.dataset.stage || null : null; }
    var srcEl = app.querySelector(".source"), rowsEl = app.querySelector(".rows");
    var scroll = keep ? { src: srcEl ? srcEl.scrollTop : 0, rows: rowsEl ? rowsEl.scrollTop : 0 } : null;
    var fx = facts();
    app.innerHTML = header() + hero() + '<main class="one' + (D.standin ? " has-banner" : "") + '"><div class="card">' + tracker() + '<div class="ctl">' + mlist() + (fx, lastFoot) + "</div>" + fx +
      '</div><section class="msg" aria-label="' + esc(C.message_head) + '"><div class="msg-head">' + esc(C.message_head) + "</div>" + source() + "</section></main>";
    if (scroll) {
      var s2 = app.querySelector(".source"), r2 = app.querySelector(".rows");
      if (s2) s2.scrollTop = scroll.src;
      if (r2) r2.scrollTop = scroll.rows;
    }
    if (focusId && document.getElementById(focusId)) document.getElementById(focusId).focus({ preventScroll: true });
    else if (focusKey) {
      var el = app.querySelector('[data-key="' + focusKey + '"], [data-stage="' + focusKey + '"]');
      if (el) el.focus({ preventScroll: true });
    }
    paintFocus();
    paintFade();
  }

  function setHash(push) {
    if (FILM) return;
    var h = "#step-" + state.step;
    if (location.hash === h) return;
    if (push) history.pushState({ step: state.step }, "", h); else history.replaceState({ step: state.step }, "", h);
  }

  function approve() {
    if (state.approved) return;
    state.approved = true;
    if (state.step === state.reached) state.reachedApproved = true;
    if (FILM) { render(true); return; }
    var n = currentRows().length, before = stepData().before.progress;
    ticking = 0;
    render(true);
    var badge = document.getElementById("approved");
    if (badge) badge.focus({ preventScroll: true });
    var timer = setInterval(function () {
      ticking += 1;
      if (ticking > n) { clearInterval(timer); ticking = null; }
      render(true);
      var nx = document.getElementById("next");
      if (ticking === null && nx) nx.focus({ preventScroll: true });
      if (ticking === null && PHONE.matches && stepData().after.progress > before) {
        var tr = app.querySelector(".tracker");
        if (tr) tr.scrollIntoView({ block: "start", behavior: "smooth" });
      }
    }, 90);
  }
  function go(step, opts) {
    opts = opts || {};
    if (step < 1 || step > D.steps.length) return;
    state.step = step; state.approved = step < state.reached || (step === state.reached && !!state.reachedApproved); state.view = "message"; state.focus = null; state.peek = null;
    state.focusLines = opts.lines || null;
    state.pinFid = opts.fid || null;
    if (!opts.lines) pinXY = null;
    render();
    setHash(opts.push !== false);
    if (opts.lines) showLine(opts.lines[0]); else showProblemLine();
    paintFade();
    if (opts.focus !== false) {
      var target = document.getElementById(state.approved ? "next" : "approve");
      if (target) target.focus({ preventScroll: true });
    }
    if (PHONE.matches && opts.scroll !== false && !opts.lines) {
      var fw = app.querySelector(".facts-col");
      if (fw) fw.scrollIntoView({ block: "start" });
    }
  }
  function next() {
    if (!state.approved || ticking !== null) return;
    if (state.step === D.steps.length) { state.reached = 1; state.reachedApproved = false; go(1); return; }
    if (state.step + 1 > state.reached) state.reachedApproved = false;
    state.reached = Math.max(state.reached, state.step + 1);
    go(state.step + 1);
  }
  function openStage(n) {
    state.view = "stage"; state.stage = n; state.focus = null; state.focusLines = null; state.sheet = false;
    render();
    var lab = document.getElementById("panel-label");
    if (lab) lab.focus({ preventScroll: true });
    if (PHONE.matches) { var fc = app.querySelector(".facts-col"); if (fc) fc.scrollIntoView({ block: "start" }); }
  }
  function closeStage() {
    state.view = "message"; state.focus = null;
    render();
    var st = app.querySelector('.stage[data-stage="' + state.stage + '"]');
    if (st) st.focus({ preventScroll: true });
  }
  function toggleSheet(open) {
    state.sheet = open;
    render();
    var el = document.getElementById(open ? "sheet-title" : "tested");
    if (el) el.focus({ preventScroll: true });
  }

  app.addEventListener("click", function (e) {
    var skip = e.target.closest("a.skip, a.to-approve");
    if (skip) {
      e.preventDefault();
      var target = document.getElementById(state.approved ? "next" : "approve") || document.getElementById("back");
      if (target) { target.focus({ preventScroll: true }); target.scrollIntoView({ block: "center" }); }
      return;
    }
    var t = e.target.closest("button, a");
    if (!t) {
      if (state.focusLines || state.focus) { state.focusLines = null; state.focus = null; state.pinFid = null; pinXY = null; paintFocus(); }
      return;
    }
    if (t.disabled) return;
    if (t.id === "approve") return approve();
    if (t.id === "next") return next();
    if (t.id === "back") return closeStage();
    if (t.id === "latest") return go(state.reached);
    if (t.id === "tested") return toggleSheet(!state.sheet);
    if (t.id === "sheetclose") return toggleSheet(false);
    if (t.dataset.go) {
      var dir = Number(t.dataset.go);
      if (dir > 0) return next();
      return go(state.step - 1);
    }
    if (t.dataset.stage) return openStage(Number(t.dataset.stage));
    if (t.dataset.step) { var s = Number(t.dataset.step); if (s <= state.reached && s !== state.step) go(s); return; }
    if (t.dataset.key) {
      if (state.view === "stage" && t.dataset.msg) {
        // a stage row opens the message it came from, with its lines marked
        var target = D.steps.filter(function (x) { return x.msg === t.dataset.msg; })[0];
        if (!target || target.step > state.reached) return;
        var key = t.dataset.key;
        var r = currentRows().filter(function (x, i) { return rowKey(x, i) === key; })[0];
        pinXY = [e.clientX, e.clientY];
        go(target.step, { lines: r && r.lines && r.lines.length ? r.lines : null, fid: r ? r.fid : null });
        return;
      }
      state.peek = state.peek === t.dataset.key ? null : t.dataset.key;
      if (PHONE.matches) return render(true);
      // on desktop a click pins the row's lines until the next click elsewhere
      state.focusLines = linesFor(t.dataset.key);
      state.focus = t.dataset.key;
      state.pinFid = null; pinXY = null;
      return render(true);
    }
  });
  app.addEventListener("scroll", function (e) { if (e.target.classList && e.target.classList.contains("source")) paintFade(); }, true);
  app.addEventListener("mousemove", function (e) {
    if (pinXY && (Math.abs(e.clientX - pinXY[0]) > 4 || Math.abs(e.clientY - pinXY[1]) > 4)) { pinXY = null; }
  });
  app.addEventListener("mouseover", function (e) {
    if (PHONE.matches || pinXY) return;
    var t = e.target.closest(".row");
    var key = t ? t.dataset.key : null;
    if (key !== state.focus) { state.focus = key; paintFocus(); }
  });
  app.addEventListener("focusin", function (e) {
    var t = e.target.closest(".row");
    if (t && t.dataset.key !== state.focus) { state.focus = t.dataset.key; paintFocus(); }
  });
  document.addEventListener("keydown", function (e) {
    if (!D || e.altKey || e.metaKey || e.ctrlKey) return;
    if (e.key === "ArrowRight") { if (state.approved) next(); }
    else if (e.key === "ArrowLeft") { if (state.step > 1) go(state.step - 1); }
    else if (e.key === "Escape") {
      if (state.sheet) return toggleSheet(false);
      if (state.view === "stage") return closeStage();
    }
  });
  function fromHash(push) {
    var m = /#step-(\d+)/.exec(location.hash);
    var n = m ? Number(m[1]) : 1;
    var clamped = Math.min(Math.max(1, n), D.steps.length);
    if (clamped > state.reached) state.reached = clamped;
    if (clamped !== state.step) go(clamped, { push: false, focus: false, scroll: false });
    else if (!m || n !== clamped) setHash(false);
  }
  window.addEventListener("popstate", function () { if (D) fromHash(false); });
  window.addEventListener("hashchange", function () { if (D) fromHash(false); });

  function load(url) { return fetch(url).then(function (r) { if (!r.ok) throw new Error(url); return r.json(); }); }
  Promise.all([load("data/demo.json"), load("data/chrome.json"), load("data/scores.json").catch(function () { return null; })]).then(function (res) {
    D = res[0]; C = res[1]; S = res[2];
    var m = /#step-(\d+)/.exec(location.hash);
    if (m) { state.step = Math.min(Math.max(1, Number(m[1])), D.steps.length); state.reached = state.step; }
    render();
    setHash(false);
    showProblemLine();
    paintFade();
    if (FILM) {
      document.documentElement.classList.add("film");
      window.__app = { apply: function (s) { Object.assign(state, s); if (!s.reached) state.reached = Math.max(state.reached, state.step); ticking = null; render(); }, data: D };
      var sc = document.createElement("script"); sc.src = "film.js"; sc.onerror = function () {}; document.body.appendChild(sc);
    }
  });
})();
