"use strict";
(() => {
  const el = id => document.getElementById(id);
  const sprite = location.protocol === "https:" &&
    document.querySelector('meta[name="sprite-demo"]')?.content === "live";
  const local = location.protocol === "http:" && location.hostname === "127.0.0.1" && location.hash === "#live";
  const live = local || sprite;
  const items = ["glasses","scarf"];
  const actions = {
    ask:"Location request", pause:"Pause", keep:"Keep current setting", wait:"Wait",
    busy:"Question held · no AI request",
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

  let clips;
  function voices() {
    return clips ??= fetch("./voice/lines.json", {mode:"same-origin",redirect:"error"})
      .then(r => r.ok ? r.json() : null).catch(() => null);
  }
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
    el("words").disabled = el("send").disabled = false;
    el("fallback").hidden = el("leave").hidden = el("remaining").hidden = true;
    el("remaining").textContent = "";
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
    if (typeof row.delivered !== "boolean" || (row.delivered && (row.checked !== true ||
        row.action !== "ask" || !items.includes(row.target) ||
        row.paused.includes(row.target)))) throw Error();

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
      voices().then(table => {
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
      if (Number.isSafeInteger(row.remaining) && row.remaining >= 0) {
        el("remaining").hidden = false;
        el("remaining").textContent = row.remaining === 0
          ? "No more questions in this call. You can end and clear it."
          : row.remaining + (row.remaining === 1 ? " question left" : " questions left") + " in this call";
        el("words").disabled = el("send").disabled = row.remaining === 0;
      }
      if (row.action === "review" && row.checked === true && !row.delivered &&
          items.includes(row.target) && !row.paused.includes(row.target) && said.querySelector("mark")) {
        el("reveal").textContent = "Show " + row.target + " answer";
        el("reveal").hidden = false;
      }
      if (row.action === "restore" && row.checked === true && row.target === row.pending &&
          items.includes(row.pending) && row.paused.includes(row.pending) && said.querySelector("mark")) {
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
      const response = await fetch("./decision.json", {mode:"same-origin",redirect:"error"});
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

  function leave() {
    const pending = request;
    request = null;
    busy = false;
    pending?.abort();
    clear();
    stage("idle");
    el("consent").hidden = false;
    verdict("Closed on this device. A message already sent may still be processed.");
  }
  el("leave").onclick = leave;

  const errors = {
    429: "The demo has reached a request limit. Please try again later.",
    410: "This call has ended. The recording is still available.",
    503: "The live phone is temporarily unavailable."
  };
  async function submit(op) {
    if (!live || busy || (op !== "start" && !current)) return;
    const data = {op};
    if (op !== "start") data.token = current.token;
    if ((op === "reveal" || op === "confirm") && (el(op).hidden || el("words").value)) return;
    if (op === "reveal") data.item = current.target;
    if (op === "ask") {
      data.text = el("words").value.trim();
      if (!data.text || el("words").disabled) return;
    }
    busy = true;
    stage("waiting");
    const selected = current;
    clear();
    el("consent").hidden = true;
    el("leave").hidden = op === "end";
    verdict(op === "ask" ? "Checking Joan’s message…" :
      sprite && op === "start" ? "Connecting to the Sprite…" : "One moment…");
    const job = request = new AbortController();
    const slow = setTimeout(() => {
      if (request === job) verdict(op === "start" && sprite
        ? "Still connecting. The Sprite may be waking up."
        : "Still waiting for this turn. You don’t need to send it again.");
    },4000);
    const timer = setTimeout(() => job.abort(),45000);
    let code;
    try {
      const response = await fetch("/turn", {
        method:"POST", mode:"same-origin", redirect:"error", cache:"no-store",
        headers:{"Content-Type":"application/json"}, body:JSON.stringify(data), signal:job.signal
      });
      if (job !== request) return;
      code = response.status;
      if (code === 429 && op === "ask") {
        const row = await response.json().catch(() => null);
        if (job !== request) return;
        if (row?.action === "busy" && row.said === data.text && row.token !== selected.token &&
            row.delivered === false && row.pending === "none" &&
            Number.isInteger(row.retry) && row.retry >= 1 && row.retry <= 60) {
          show(row);
          el("words").value = data.text;
          verdict("Your question is still here. Send it again in about " +
                  row.retry + (row.retry === 1 ? " second." : " seconds."));
          el("words").focus({preventScroll:true});
          return;
        }
      }
      if (!response.ok) throw Error();
      if (op === "end") {
        clear();
        stage("idle");
        el("consent").hidden = false;
        verdict("Call closed.");
      } else {
        const row = await response.json();
        if (job !== request) return;
        if (op === "ask" && row.said !== data.text) throw Error();
        if (row.delivered && !(op === "start" && row.target === "glasses") &&
            !(op === "reveal" && row.target === data.item &&
              selected.action === "review" && row.said === selected.said &&
              row.evidence === selected.evidence)) throw Error();
        show(row);
      }
    } catch {
      if (job !== request) return;
      clear();
      stage("error");
      el("consent").hidden = false;
      el("fallback").hidden = false;
      verdict(errors[code] || (job.signal.aborted
        ? "The call timed out. The phone has cleared this screen."
        : "The phone could not verify this turn. Start a fresh call before continuing."));
    } finally {
      clearTimeout(slow);
      clearTimeout(timer);
      if (job === request) {
        request = null;
        busy = false;
      }
    }
  }

  window.addEventListener("pagehide", () => {
    if (live) leave();
    else clear();
  });
  window.addEventListener("pageshow", e => { if (e.persisted) location.reload(); });

  if (live) {
    for (const link of document.querySelectorAll('a[href="./"]')) {
      link.href = "https://thomas992001.github.io/Say-It-Back-Hackmas/";
    }
    el("mode").textContent = sprite ? "Claude · Live on Fly" : "Live Claude";
    el("intro").textContent = "Change your mind mid-sentence. Can you stop one answer and still hear the other tomorrow?";
    el("origin").textContent = (sprite ? "A Fly.io Sprite sends your text to Claude." :
      "Local demonstration · Claude interprets your text.") +
      " Tomorrow is simulated. The voice clips are synthetic.";
    if (sprite) {
      el("local-terms").hidden = true;
      el("terms").hidden = false;
      el("start").textContent = "I agree · Start with Claude →";
    }
    el("consent").hidden = false;
    for (const name of ["start","end","confirm","night","reveal"]) el(name).onclick = () => submit(name);
    el("ask").onsubmit = e => { e.preventDefault(); submit("ask"); };
    stage("idle");
  } else {
    el("mode").textContent = "Claude replay";
    el("intro").textContent = "Follow a recorded text conversation with Claude. Watch which words the phone uses when Joan changes her mind.";
    el("origin").textContent = "Recorded on a local computer with fictional text. Playback makes no live AI requests. The voice clips are synthetic.";
    verdict("Loading the recording…");
    load();
  }
})();
