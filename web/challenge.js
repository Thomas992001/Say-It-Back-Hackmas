"use strict";

// This short call has its own id and never becomes the family's next night.
(() => {
  const dialog = $("challenge-call"), micButton = $("challenge-mic"), input = $("challenge-input");
  const get = name => $("challenge-" + name);
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const reply = turn => turn.reply.join(" ");
  const quote = text => "“" + text + "”";
  const normalized = text => text.toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
  let active, microphone;

  get("joan").innerHTML = JOAN;
  micButton.prepend($("challenge").querySelector("svg").cloneNode(true));

  function state(name, title, message = "") {
    dialog.dataset.state = name;
    get("title").textContent = title;
    get("message").textContent = message;
    get("controls").hidden = name !== "ready";
    get("again").hidden = !["verified", "failed", "missed", "manual", "error"].includes(name);
    const canPause = ["ready", "verified", "failed", "missed", "manual", "error"].includes(name);
    pausePanel(get("pauses"), canPause ? active?.view : null, pauseHere);
  }

  async function pauseHere(view, choice) {
    const c = active;
    if (!c || c.view !== view) return;
    microphone?.abort();
    const alert = view.turns.at(-1)?.woke;
    if (!alert) { run++; hush(); }
    state("pausing", "Pausing the selected reply…");
    try {
      const after = await pauseReply(view, choice);
      if (active !== c) return;
      c.view = after;
      get("first").hidden = true;
      get("result").hidden = !alert;
      state("manual", "Paused by button.", "The phone confirmed your choice without replaying the answer.");
      get("title").focus();
    } catch (e) { failure(c, e); }
  }

  function stop() {
    active = null;
    microphone?.abort();
    microphone = null;
    run++;
    hush();
  }

  // The mic can interrupt the reply immediately. Never wait on audio to enable input.
  async function read(view) {
    const mine = ++run;
    hush();
    if (quiet() || !voice && !view.sounds?.length) return;
    for (const [i, line] of view.say.entries()) {
      if (mine !== run) return;
      const url = view.sounds?.[i];
      await speak(line, url ? new Audio(url) : null, mine);
    }
  }

  async function ask(c, text, audio = false) {
    const view = audio ? await post("/api/hear/" + c.id, text) : await post("/api/say", {id:c.id, said:text});
    if (c !== active) return;
    if (view.id !== c.id || !Array.isArray(view.turns)) throw new Error("The call changed.");
    if (audio && view.turns.length === c.count) return;
    const turn = view.turns.at(-1);
    if (view.turns.length !== c.count + 1 || !turn?.said || (!audio && turn.said !== text)
      || !Array.isArray(turn.reply) || !reply(turn).trim() || view.say?.join(" ") !== reply(turn)) {
      throw new Error("The phone didn’t confirm that turn.");
    }
    c.count++;
    c.view = view;
    if (turn.listener === "rules") c.usedRules = true;
    get("mode").textContent = c.usedRules ? "Fictional call · Word rules used" : "Fictional call · 3:10 a.m.";
    return {turn, view};
  }

  function failure(c, error) {
    if (active !== c) return;
    state("error", "Call interrupted.", "Couldn’t verify the result. " + (error.message || "Please try again."));
  }

  async function start() {
    stop();
    const c = active = {count:0};
    get("first").hidden = get("result").hidden = true;
    for (const node of ["question","answer","said","reply","replay","other"]) {
      get(node).replaceChildren();
      delete get(node).dataset.pass;
    }
    input.value = "";
    get("mode").textContent = "Fictional call · 3:10 a.m.";
    get("checks").hidden = true;
    state("starting", "Calling Joan’s phone…");
    if (!dialog.open) dialog.showModal();
    dialog.scrollTop = 0;
    get("title").focus({preventScroll:true});
    try {
      const initial = await post("/api/challenge", {});
      if (active !== c) return;
      c.id = initial.id;
      c.plan = initial.challenge;
      if (!c.id || !c.plan?.question || !c.plan.other || !c.plan.expected || !c.plan.otherAnswer) {
        throw new Error("The phone didn’t return both questions and answers.");
      }
      get("first").hidden = false;
      get("question").textContent = "Joan · " + quote(c.plan.question);
      state("asking", "You’re Joan.", "Waiting for the phone…");
      const answer = await ask(c, c.plan.question);
      if (active !== c) return;
      const {turn, view} = answer;
      get("answer").textContent = quote(reply(turn));
      if (turn.woke || turn.by?.asked !== c.plan.question || reply(turn) !== c.plan.expected) {
        return state("failed", "The first reply didn’t match.", "The phone didn’t give the expected family answer. Try a fresh call.");
      }
      state("ready", "You’re Joan.");
      get("data").textContent = dataNote(true);
      if (view.recorded) get("mode").textContent += " · Recorded voice";
      microphone = servicesKnown ? makeMic(c) : null;
      micButton.hidden = !microphone;
      input.placeholder = microphone ? "Or type in English" : "Type in English";
      listen(false);
      if (!microphone) fallback("Speech recognition is unavailable here.");
      read(view);
    } catch (e) { failure(c, e); }
  }

  function listen(is) {
    micButton.setAttribute("aria-pressed", String(is));
    off(micButton, false);
    get("mic-label").textContent = is ? "Listening · Tap to finish" : "Tap to speak";
    get("status").textContent = is ? "Speak now in English." :
      "Speak in English. " + (active?.deepgram ? "Audio goes to Deepgram." : "Your browser transcribes the audio.");
  }

  function fallback(why) {
    microphone?.abort();
    microphone = null;
    micButton.hidden = true;
    input.placeholder = "Type in English";
    get("status").textContent = why + " Type below or use the example.";
  }

  function makeMic(c) {
    const fail = reason => {
      if (c !== active) return;
      listen(false);
      if (reason === "no-speech") {
        get("status").textContent = "No words heard. Tap again, type below or use the example.";
      } else {
        fallback(reason === "not-allowed" ? "Microphone access was denied." : "Speech recognition failed.");
      }
    };
    c.deepgram = !!(on.voice && navigator.mediaDevices?.getUserMedia && window.MediaRecorder && window.AudioContext);
    if (c.deepgram) return clipMic({
      current: () => c === active && c.id, listening: listen,
      send: clip => object(c, clip, "Deepgram"), fail,
    });
    if (!Recognition) return null;
    let ear;
    return {
      start() {
        if (ear) { ear.stop(); return; }
        const attempt = ear = new Recognition();
        attempt.lang = "en-GB";
        attempt.interimResults = false;
        let words = "";
        attempt.onstart = () => { if (attempt === ear) listen(true); };
        attempt.onresult = e => { words = Array.from(e.results, r => r[0].transcript).join(" ").trim(); };
        attempt.onerror = e => { if (attempt === ear) { ear = null; fail(e.error); } };
        attempt.onend = () => {
          if (attempt !== ear || c !== active) return;
          ear = null;
          listen(false);
          if (words) object(c, words, "Browser transcript");
          else fail("no-speech");
        };
        attempt.start();
      },
      abort() { const attempt = ear; ear = null; attempt?.abort(); },
    };
  }

  async function object(c, words, source) {
    if (active !== c || dialog.dataset.state !== "ready" || !words) return;
    microphone?.abort();
    run++;
    hush();
    const audio = words instanceof Blob;
    state("waiting", "Did the phone listen?", audio ? "Transcribing your words…" : "Checking your words…");
    dialog.scrollTop = 0;
    try {
      const response = await ask(c, words, audio);
      if (c !== active) return;
      if (!response) {
        state("ready", "You’re Joan.");
        listen(false);
        get("status").textContent = "No words heard. Tap again, type below or use the example.";
        return;
      }
      const {turn, view} = response;
      get("first").hidden = true;
      get("result").hidden = false;
      get("said").textContent = source + " · " + quote(turn.said);
      get("reply").textContent = quote(reply(turn));
      read(view);
      if (turn.woke) return state("missed", "Family alert took priority.", "This is a rehearsal. Nobody was contacted.");
      if (turn.disputed !== c.plan.question) {
        return state("missed", "The reply wasn’t paused.", "You can pause it below without saying it again.");
      }
      state("checking", "Joan spoke up.", "Asking both questions again…");
      get("checks").hidden = false;
      const {variant, question, other, expected, otherAnswer} = c.plan;
      const repeated = variant || question;
      const row = (where, title, q) => {
        const section = get(where);
        section.replaceChildren(el("h3","",title), el("p","",quote(q)));
        return (turn, ok, label) => {
          section.dataset.pass = String(ok);
          section.firstChild.textContent = label;
          section.append(el("p","",quote(reply(turn))));
        };
      };
      const replay = row("replay", "Same question…", repeated);
      const control = row("other", "Other question…", other);
      const first = await ask(c, repeated);
      if (c !== active) return;
      const paused = !first.turn.by && !first.turn.woke && first.turn.unknown === true
        && !normalized(reply(first.turn)).includes(normalized(expected))
        && !first.view.answers?.some(a => a.asked.includes(question));
      replay(first.turn, paused, paused ? "Old reply withheld" : "Pause unverified");
      const second = await ask(c, other);
      if (c !== active) return;
      const kept = !second.turn.woke && second.turn.by?.asked === other && reply(second.turn) === otherAnswer;
      control(second.turn, kept, kept ? "Still answered" : "Reply didn’t match");
      if (paused && kept) state("verified", "Joan stopped one reply.", "The pause stays in this rehearsal. Nobody was contacted.");
      else state("failed", "The checks didn’t pass.", "These are the replies the phone gave on this call.");
    } catch (e) {
      if (audio && c === active && dialog.dataset.state === "waiting" && /Deepgram/.test(e.message)) {
        state("ready", "You’re Joan.");
        fallback("Voice transcription failed.");
      } else failure(c, e);
    }
  }

  $("challenge").onclick = start;
  get("again").onclick = start;
  get("close").onclick = () => dialog.close();
  dialog.onclose = () => { if (!dialog.open) stop(); };
  micButton.onclick = () => {
    if (!microphone || isOff(micButton) || dialog.dataset.state !== "ready") return;
    if (!allowMic(active?.id, !!active?.deepgram, true)) {
      get("status").textContent = "Microphone off. Type or use the example.";
      input.focus();
      return;
    }
    run++;
    hush();
    if (micButton.getAttribute("aria-pressed") !== "true") {
      off(micButton, true);
      get("status").textContent = "Allow the microphone when prompted. You can also type below.";
    }
    try { microphone.start(); } catch { fallback("Couldn’t start speech recognition."); }
  };
  get("form").onsubmit = e => { e.preventDefault(); object(active, input.value.trim(), "You typed"); };
  get("sample").onclick = () => object(active, "That's wrong.", "Example");
})();
