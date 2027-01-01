"use strict";
(() => {
  const el = id => document.getElementById(id);
  const live = location.protocol === "http:" && location.hostname === "127.0.0.1" && location.hash === "#live";
  const items = ["glasses","scarf"];
  const actions = {
    ask:"Location request", pause:"Pause", keep:"Keep current setting", wait:"Wait",
    unknown:"No saved answer", clarify:"Clarification", restore:"Request to restore",
    confirm:"Restore confirmed", night:"Next night", start:"Opening reply",
    review: live ? "Check the item" : "Item check before the recorded selection"
  };
  let scenes, index = 0, current, busy = false, active, source = "", request, playbackId = 0;
  const verdict = text => { el("status").textContent = text; };
  const stage = name => { el("phone").dataset.stage = name; };

  // A new turn immediately revokes the previous playback controls. We never
  // queue an audio request while a reply or a filename is still in flight.
  function stop() {
    if (active) {
      const old = active;
      active = null;
      old.pause();
      old.removeAttribute("src");
      old.load();
    }
    el("stop").hidden = true;
    el("play").hidden = el("slow").hidden = false;
  }

  function mute() {
    playbackId++;
    stop();
    source = "";
    el("audio").hidden = true;
    el("confirm").hidden = el("reveal").hidden = true;
  }

  const clips = fetch("./voice/lines.json").then(r => r.ok ? r.json() : null).catch(() => null);
  function play(rate) {
    if (busy || !source || el("audio").hidden || el("words").value) return;
    stop();
    const voice = active = new Audio(source);
    voice.playbackRate = rate;
    el("play").hidden = el("slow").hidden = true;
    el("stop").hidden = false;
    voice.onended = () => { if (active === voice) stop(); };
    const failed = () => {
      if (active !== voice) return;
      stop();
      verdict("Audio unavailable. You can still read the reply.");
    };
    voice.onerror = failed;
    voice.play().catch(failed);
  }
  el("play").onclick = () => play(1);
  el("slow").onclick = () => play(0.8);
  el("stop").onclick = stop;
  el("words").oninput = mute;
  document.addEventListener("visibilitychange", () => { if (document.hidden) stop(); });

  function clear() {
    mute();
    current = null;
    el("words").value = "";
    el("conversation").hidden = el("end").hidden = true;
    for (const name of ["said","reply","decision","glasses","scarf","confirm","reveal","turn"]) {
      el(name).textContent = "";
    }
    verdict("");
  }

  function show(row) {
    if (!row || typeof row.said !== "string" || typeof row.reply !== "string" ||
        !Array.isArray(row.paused) || !row.paused.every(k => items.includes(k)) ||
        (live && (typeof row.token !== "string" || !row.token))) throw Error();
    if (row.delivered && (!row.checked || !items.includes(row.target) ||
        row.paused.includes(row.target))) throw Error();

    clear();
    current = row;
    el("conversation").hidden = false;
    const night = row.action === "night" || (row.action === "wait" && row.said === "[Next night]");
    el("speaker").textContent = row.action === "confirm" ? "Button pressed" :
      night ? "Simulated next night" : "Joan";
    const said = el("said");
    const quote = row.evidence;
    if (row.checked === true && typeof quote === "string" && quote.trim() && row.said.endsWith(quote)) {
      const mark = document.createElement("mark");
      mark.textContent = quote;
      said.append(row.said.slice(0,-quote.length), mark);
    } else {
      said.textContent = row.said;
    }
    const item = items.includes(row.target) ? " · " + row.target : "";
    el("decision").textContent = night ? "Checking both saved answers" :
      (Object.hasOwn(actions,row.action) ? actions[row.action] : "Phone decision") + item;
    el("reply").textContent = row.reply;
    for (const name of items) {
      const paused = row.paused.includes(name);
      const missing = Array.isArray(row.next_active) && !row.next_active.includes(name);
      el(name).textContent = paused ? "Paused" : missing ? "Unavailable" : "Active";
      el(name).classList.toggle("paused",paused || missing);
    }
    if (row.delivered === true) {
      const id = playbackId;
      clips.then(table => {
        if (busy || id !== playbackId || row !== current || el("words").value) return;
        const file = table?.[row.reply];
        if (/^[0-9a-f]{64}\.mp3$/.test(file)) {
          source = "./voice/" + file;
          el("audio").hidden = false;
        } else {
          verdict("There is no recording for this reply.");
        }
      });
    }
    if (live) {
      el("end").hidden = el("ask").hidden = false;
      if (row.action === "review" && row.checked === true && !row.delivered &&
          items.includes(row.target) && !row.paused.includes(row.target) && said.querySelector("mark")) {
        el("reveal").textContent = "Show " + row.target + " answer";
        el("reveal").hidden = false;
      }
      if (row.action === "restore" && items.includes(row.pending) && row.paused.includes(row.pending)) {
        el("confirm").textContent = "Confirm restore · " + row.pending;
        el("confirm").hidden = false;
      }
    }
    stage("ready");
  }

  function replay(n) {
    try {
      const {turns} = scenes[el("scene").selectedIndex];
      index = n;
      show(turns[index]);
      el("turn").textContent = "Turn " + (index + 1) + " of " + turns.length;
      el("steps").hidden = false;
      el("next").hidden = index === turns.length - 1;
      if (el("next").hidden) {
        el("restart").focus({preventScroll:true});
        verdict("End of this recording.");
      }
    } catch {
      clear();
      stage("error");
      verdict("Recording unavailable. Choose another conversation.");
    }
  }

  async function load() {
    try {
      const response = await fetch("./decision.json");
      if (!response.ok) throw Error();
      scenes = (await response.json()).scenes;
      for (const scene of scenes) el("scene").add(new Option(scene.label));
      el("choose").hidden = false;
      el("scene").onchange = () => replay(0);
      el("next").onclick = () => replay(index + 1);
      el("restart").onclick = () => replay(0);
      replay(0);
    } catch {
      stage("error");
      verdict("The recording could not be loaded. Refresh the page to try again.");
    }
  }

  async function submit(op) {
    if (!live || busy || (op !== "start" && !current)) return;
    const data = {op};
    if (op !== "start") data.token = current.token;
    if ((op === "reveal" || op === "confirm") && (el(op).hidden || el("words").value)) return;
    if (op === "reveal") data.item = current.target;
    if (op === "ask") {
      data.text = el("words").value.trim();
      if (!data.text) return;
    }
    busy = true;
    stage("waiting");
    mute();
    el("consent").hidden = true;
    el("conversation").hidden = el("end").hidden = true;
    verdict(op === "ask" ? "Checking Joan’s message…" : "One moment…");
    request = new AbortController();
    const timer = setTimeout(() => request.abort(),30000);
    try {
      const response = await fetch("/turn", {
        method:"POST", mode:"same-origin", redirect:"error", cache:"no-store",
        headers:{"Content-Type":"application/json"}, body:JSON.stringify(data), signal:request.signal
      });
      if (!response.ok) throw Error();
      if (op === "end") {
        clear();
        stage("idle");
        el("consent").hidden = false;
        verdict("Call closed.");
      } else {
        const row = await response.json();
        if (row.delivered && op !== "start" && (op !== "reveal" || row.target !== data.item)) throw Error();
        show(row);
      }
    } catch {
      clear();
      stage("error");
      el("consent").hidden = false;
      verdict("The phone could not verify this turn. Start a fresh call before continuing.");
    } finally {
      clearTimeout(timer);
      request = null;
      busy = false;
    }
  }

  window.addEventListener("pagehide", () => {
    if (request) request.abort();
    clear();
    if (live) el("consent").hidden = false;
  });
  window.addEventListener("pageshow", e => { if (e.persisted) location.reload(); });

  if (live) {
    for (const link of document.querySelectorAll('a[href="./"]')) {
      link.href = "https://thomas992001.github.io/Say-It-Back-Hackmas/";
    }
    el("mode").textContent = "Live Claude";
    el("intro").textContent = "Give Joan the chance to correct the phone. See which words it uses to choose an answer.";
    el("origin").textContent = "Local demonstration · Claude interprets the text. Saved replies use prerecorded synthetic voices.";
    el("consent").hidden = false;
    for (const name of ["start","end","confirm","night","reveal"]) el(name).onclick = () => submit(name);
    el("ask").onsubmit = e => { e.preventDefault(); submit("ask"); };
    stage("idle");
  } else {
    verdict("Loading the recording…");
    load();
  }
})();
