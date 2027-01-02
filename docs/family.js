"use strict";
(() => {
  const $ = id => document.getElementById(id);
  const content = $("content"), modes = [...document.querySelectorAll("[data-mode]")];
  let state, mode = "ask", busy = false, job, selected = 0, sound, historyNote = "";
  const examples = {
    keys: "Where are my keys?",
    ride: "Who’s driving?",
    cat: "Who feeds the cat?",
    coffee: "When is the coffee morning?"
  };
  const drafts = new Map([
    [examples.keys, "Your keys are on the hall table."],
    [examples.coffee, "The coffee morning is tomorrow at eleven."],
    ["Where are my glasses?", "Your glasses are in the study."],
    ["Where is my scarf?", "Your scarf is on the coat hook."]
  ]);
  const voices = fetch("voice/lines.json").then(r => r.json()).catch(() => ({}));
  const make = (tag, text = "", cls = "") => {
    const e = document.createElement(tag);
    e.className = cls;
    e.textContent = text;
    return e;
  };
  function button(text, fn, cls = "text") {
    const el = make("button", text, cls);
    el.type = "button";
    el.onclick = () => { if (!busy) fn(); };
    return el;
  }
  function detail(title, parent = content) {
    const d = make("details");
    d.append(make("summary", title));
    parent.append(d);
    return d;
  }
  function hush() {
    if (sound) {
      sound.audio.pause();
      sound.button.textContent = "Hear reply";
      sound = null;
    }
  }
  async function offerVoice(lines, row) {
    const clips = await voices;
    if (!lines.length || !lines.every(line => Object.hasOwn(clips, line))) return;
    const play = button("Hear reply", () => {
      if (sound) return hush();
      const track = new Audio();
      sound = {audio:track, button:play};
      play.textContent = "Stop audio";
      let i = 0;
      function next() {
        if (track !== sound?.audio) return;
        if (i === lines.length) return hush();
        track.src = "voice/" + clips[lines[i++]];
        track.play().catch(() => {
          if (track === sound?.audio) {
            hush();
            $("error").textContent = "Audio unavailable. You can still read the reply.";
          }
        });
      }
      track.onended = next;
      next();
    });
    row.prepend(play);
  }
  function setBusy(value) {
    busy = value;
    $("panel").setAttribute("aria-busy", String(value));
    $("edit").disabled = value;
    for (const b of modes) b.disabled = value;
    for (const e of content.querySelectorAll("input, textarea, select, button")) e.disabled = value;
  }
  function send(op, data = {}) {
    if (!state || busy) return;
    hush();
    $("notice").textContent = $("error").textContent = "";
    job = op;
    setBusy(true);
    worker.postMessage({op, rev:state.rev, ...data});
  }
  function show(view, message = "") {
    hush();
    mode = view;
    $("notice").textContent = message;
    $("error").textContent = "";
    content.replaceChildren();
    for (const b of modes) b.setAttribute("aria-pressed", String(b.dataset.mode === mode));
    $("count").textContent = state.reviews.length || "";
    const v = state.visit;
    $("agenda").textContent = v.day + " morning";
    $("agenda").append(make("span", "Pickup " + v.pickup + " · Visit " + v.time));
    $("week").replaceChildren(...[v.where, ...state.week].map(line => make("li", line)));
    // Both pictures are fixed local SVG art. All household text uses textContent.
    const family = mode === "review";
    $("portrait").innerHTML = family
      ? '<svg viewBox="30 55 340 390" aria-hidden="true">' + RUTH_UP + '</svg>'
      : '<svg viewBox="302 18 455 445" aria-hidden="true">' + JOAN + '</svg>';
    if (family) review();
    else conversation();
  }
  function choose(view, index = 0) {
    selected = index;
    show(view);
    if ($("panel").getBoundingClientRect().top < 0) $("panel").scrollIntoView({block:"start"});
  }
  function shortcuts(items, run) {
    const bar = make("div", "", "samples");
    for (const [label, text] of items) bar.append(button(label, () => run(text), "sample"));
    content.append(bar);
  }
  function field(label, placeholder, submit, onSend) {
    const form = make("form"), l = make("label", label), input = make("input");
    l.htmlFor = input.id = "utterance";
    input.type = "text";
    input.required = true;
    input.autocomplete = "off";
    input.spellcheck = false;
    input.maxLength = 200;
    input.placeholder = placeholder;
    const row = make("div", "", "send");
    row.append(input, make("button", submit, "main"));
    form.append(l, row);
    form.onsubmit = e => {
      e.preventDefault();
      if (!busy && input.value.trim()) onSend(input.value.trim());
    };
    content.append(form);
  }
  function conversation() {
    const visit = mode === "change", v = state.visit;
    const last = (visit ? state.changes : state.turns)[0];
    content.append(make("p", visit ? "Appointment check" : state.day + " · Practice call", "label"));
    if (visit) {
      content.append(make("h2", "When is the visit?"),
        make("p", v.day + " morning. Tom picks Joan up at " + v.pickup + ". The visit is at " + v.time + ".", "small"));
    } else {
      content.append(make("h2", last ? "Joan’s question" : "Ask as Joan"),
        make("p", last ? "“" + last.said + "”" : "Ask where the keys are. The saved answer is wrong, so tell the phone to stop.", "small"));
    }
    if (last) {
      if (visit) content.append(make("p", "“" + last.said + "”", "small"));
      const held = last.by && !state.answers.some(x => x.edition === last.by.edition);
      const msg = held ? "This answer is off. The phone won’t repeat it." : last.reply.join(" ");
      content.append(make("p", msg, "result"));
      if (!visit && !held && last.by && /red bowl/.test(msg)) content.append(make("p", "You’re Joan. You look, and the bowl is empty.", "prompt"));
      if (last.woke) content.append(make("p", "Flagged for the family now. This is a simulation. Nobody was contacted.", "warning"));
      const actions = make("div", "", "actions");
      if (!held) offerVoice(last.reply, actions);
      const canPause = last.by && state.pauses.find(x => x.edition === last.by.edition);
      if (canPause) actions.append(button("That’s wrong. Stop saying it.", () => send("pause", {edition:canPause.edition}), "main"));
      const pending = state.reviews.findIndex(x => x.review ? x.review === (last.review || last.by?.edition) : x.question === last.said);
      if (!visit && pending >= 0) actions.append(button("Review as Ruth →", () => choose("review", pending), "other"));
      if (visit && state.ended) {
        content.append(make("p", state.outcome === "said_back" ? "Confirmed in Joan’s own words." : "Not confirmed. Left for the family.", "label"));
        actions.append(button("Try again", () => send("retry"), "main"), button("See family note", () => choose("review")));
      }
      content.append(actions);
    }
    if (visit && state.ended) return;
    const answer = words => send(mode, {words});
    if (visit) {
      shortcuts(["Yes.", v.day + " at " + v.pickup + ".", v.day + " at " + v.time + "."].map(x => [x, x]), answer);
      field("Say the plan back", "In your own words", "Reply", answer);
    } else {
      shortcuts([examples.keys, examples.ride, examples.cat].map(x => [x,x]), answer);
      field("Ask in English", "When is my visit?", "Ask", answer);
    }
    if (last) {
      const why = detail("How it decided");
      const source = last.by ? "Reply saved by " + last.by.who :
        last.disputed ? "Joan challenged a saved answer" :
        last.unknown ? "No approved reply was found" :
        visit ? "Compared with the family plan" : "Checked the plan and local rules";
      why.append(make("p", source + ". " + (last.woke ? "Marked for immediate attention." :
        visit ? "Result: " + last.verdict + "." : "No immediate alert on this turn."), "small"));
    }
  }
  function review() {
    const items = state.reviews;
    content.append(make("p", "Ruth · Family review", "label"));
    if (!items.length) {
      content.append(make("h2", "Family notes"));
      if (!state.changes.length && !state.answers.some(a => a.question === examples.coffee)) {
        content.append(make("p", "Try an unanswered question. Write a reply and see what Joan would hear.", "small"),
          button("Ask about coffee morning", () => send("ask", {words:examples.coffee}), "main"));
      }
    } else {
      selected = Math.min(selected, items.length - 1);
      const row = items[selected];
      if (items.length > 1) {
        const menu = make("select");
        menu.setAttribute("aria-label", "Question to review");
        items.forEach((q, i) => menu.add(new Option(q.question, i)));
        menu.value = selected;
        menu.onchange = () => choose("review", Number(menu.value));
        content.append(menu);
      }
      content.append(make("h2", row.question),
        make("p", row.review ? "Answer paused. Check the new location or fact before approving." : "The phone didn’t know. Try a reply for Joan.", "small"));
      const label = make("label", "Ruth’s draft"), draft = make("textarea");
      label.htmlFor = draft.id = "draft";
      draft.rows = 2;
      draft.autocomplete = "off";
      draft.spellcheck = false;
      draft.maxLength = 200;
      draft.placeholder = "Type a fictional answer";
      draft.value = drafts.get(row.question) || "";
      const range = 3 - state.night;
      const preview = button(range > 1 ? "Preview " + range + " nights" : "Preview tonight", () => {
        send("preview", {index:selected, say:draft.value});
      }, "main");
      const actions = make("div", "", "actions");
      actions.append(preview);
      if (row.review && state.night < 2) actions.append(button("Leave paused overnight", () => send("next")));
      draft.oninput = () => {
        $("trial").replaceChildren();
        $("error").textContent = "";
        actions.hidden = false;
      };
      actions.id = "draft-actions";
      const trial = make("div"); trial.id = "trial";
      content.append(label, draft, actions, trial);
    }
    const brief = detail("Family summary");
    brief.open = !items.length && Boolean(state.notes || state.family.length || historyNote);
    brief.append(make("p", state.notes || "No everyday questions yet.", "small"));
    if (historyNote) brief.append(make("p", "Previous call · " + historyNote, "small"));
    for (const msg of state.family) brief.append(make("p", (msg.when === "now" ? "Now · " : "Later · ") + msg.text, "small"));
    const saved = detail("Saved answers (" + state.answers.length + ")");
    for (const a of state.answers) {
      const entry = make("div", "", "entry");
      entry.append(make("strong", a.question), make("p", a.reply.join(" ")));
      if (a.until) entry.append(make("p", "Through " + a.until, "small"));
      entry.append(button("Ask again", () => send("ask", {words:a.question})),
        button("Withdraw", () => send("withdraw", {edition:a.edition})));
      saved.append(entry);
    }
    if (state.night < 2 && !items.length) content.append(button("Try the next night", () => send("next")));
  }
  function displayTrial(t) {
    const trial = $("trial"), list = make("ul", "", "preview");
    for (const day of t.nights) {
      const li = make("li");
      li.append(make("b", day.day.slice(0,3)), make("span", (day.state === "expired" ? "Expired · " : "") + day.reply.join(" ")));
      list.append(li);
    }
    trial.replaceChildren(list);
    if (t.care) trial.append(make("p", t.care, "warning"));
    trial.append(button("Approve & ask again", () => send("approve", {say:$("draft").value}), "main"));
    $("draft-actions").hidden = true;
  }
  function fail() {
    hush();
    worker?.terminate();
    worker = null;
    setBusy(true);
    content.replaceChildren(make("h2", "Couldn’t open the family book"),
      make("p", "Reload to try again, or use the guided tour."));
    const tour = make("a", "Open the tour", "main");
    tour.href = "tour.html";
    content.append(tour);
  }
  $("reset").onclick = () => {
    if (!state || !worker) return location.reload();
    send("reset");
  };
  $("edit").onclick = () => {
    hush();
    for (const name of ["day","pickup","time"]) $(name).value = state.visit[name];
    $("editor").showModal();
  };
  $("cancel").onclick = () => $("editor").close();
  $("schedule").onsubmit = event => {
    event.preventDefault();
    $("editor").close();
    send("plan", {day:$("day").value, pickup:$("pickup").value, time:$("time").value});
  };
  for (const b of modes) b.onclick = () => { if (!busy) choose(b.dataset.mode); };
  let worker;
  try {
    worker = new Worker("family-worker.js");
    worker.onerror = fail;
    worker.onmessage = e => {
      const result = e.data;
      if (result.failed) return fail();
      setBusy(false);
      if (result.error) { $("error").textContent = result.error; return; }
      if (result.preview) { displayTrial(result.preview); return; }
      const before = state;
      if (job === "approve" || job === "next") historyNote = before.notes;
      state = result;
      if (job === "reset") {
        mode = "ask";
        selected = 0;
        historyNote = "";
        $("more").open = false;
        $("schedule").reset();
      }
      if (job === "plan") mode = "change";
      if (job === "pause") {
        mode = "review";
        selected = Math.max(0, state.reviews.findIndex(x => x.review === before.turns[0].by.edition));
      }
      if (job === "approve" || job === "next" || job === "ask") mode = "ask";
      const notes = {
        pause:"Answer paused. Ruth can review it.",
        approve:before?.night === state.night ? "Approved and checked again." : "Approved. The same question was asked the next night.",
        withdraw:"Reply withdrawn.", next:"Next night. Approved answers and pauses carry over."
      };
      show(mode, notes[job]);
      if (job && $("panel").getBoundingClientRect().top < 0) $("panel").scrollIntoView({block:"start"});
    };
  } catch { fail(); }
})();
