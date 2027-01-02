// Each rehearsal uses a private copy of this family's real book on the server.
const DEMO_Q = "When is the coffee morning?";
const DEMO_A = "The coffee morning is tomorrow at eleven.";

async function quickTrial() {
  if (busy || playingNight) return;
  $("fast").disabled = true;
  try {
    await tell(DEMO_Q);
    if (!call || !call.turns.at(-1)?.unknown || call.turns.at(-1).said !== DEMO_Q) return;
    morning();
    const form = $("teach-list").lastElementChild;
    if (form?.rehearse) {
      await form.rehearse();
      form.querySelector("textarea").focus({preventScroll:true});
      form.scrollIntoView({block:"start"});
    }
  } finally { $("fast").disabled = false; }
}

function controls(check, n, box, save, listen, said) {
  const panel = el("div", "preview"), trial = el("input"), date = el("select");
  const options = el("details"), summary = el("summary", "", "Try different words or limit the date");
  const dateLabel = el("label", "", "Last day to say this"), queryLabel = el("label", "", "What else might Joan ask?");
  dateLabel.htmlFor = date.id = "life-" + n;
  queryLabel.htmlFor = trial.id = "variant-" + n;
  trial.maxLength = 600; trial.placeholder = "Type another question";
  const opt = el("option", "", "Use the day in my reply"); opt.value = ""; date.append(opt);
  for (let i = nights; i < DAYS.length; i++) {
    const option = el("option", "", DAYS[i] + ", " + (6+i) + " January");
    option.value = "2027-01-0" + (6+i); date.append(option);
  }
  options.append(summary, queryLabel, trial, dateLabel, date);
  const result = el("div", "proof");
  result.setAttribute("aria-live", "polite");
  panel.append(options, result);
  let version = 0, confirmed, stamp = "", edit = "";
  const identity = () => JSON.stringify([box.value, date.value, trial.value, writer(), call?.id]);
  const payload = () => ({...(edit ? {edit} : {turn:check.turn, review:check.review}),
    say:box.value, through:date.value, try:trial.value, approved:confirmed});
  const current = () => Boolean(confirmed) && stamp === identity();
  function reset() {
    version++; confirmed = null; result.replaceChildren(); said.textContent = "";
    save.textContent = "Rehearse before saving";
    save.disabled = false; listen.hidden = true;
  }
  async function refresh() {
    reset();
    const mine = version, subject = identity();
    save.disabled = true;
    result.textContent = "Checking the nights…";
    try {
      const r = await post("/api/preview", {...payload(), as:writer(), id:call.id});
      if (mine !== version || subject !== identity()) return;
      confirmed = [r.lines, r.until]; stamp = subject;
      const days = el("ol", "three-nights");
      const title = el("p","",r.trial === r.question ? "If she asks again" : "If she asks “" + r.trial + "”");
      const names = {speaks:"Your words", expired:"Expired", withheld:"No match", other:"Another reply", wake:"Wake family"};
      for (const item of r.nights) {
        const li = el("li", "state-" + item.state);
        li.append(el("b", "", item.day.slice(0, 3) + " " + Number(item.date.slice(-2)) + " Jan"), el("span", "", names[item.state]));
        const reply = el("p", "", item.reply.join(" "));
        li.append(reply); days.append(li);
      }
      result.replaceChildren(el("small", "", "Local rehearsal · no call placed"), title, days,
        el("p", "exact", "Save these words · “" + r.lines.join(" ") + "”"),
        el("small", "", r.until ? "Last valid day · " + r.until : "Until withdrawn or challenged."));
      save.textContent = "Approve this reply";
    } catch (err) {
      if (mine === version) result.textContent = err.message;
    } finally { if (mine === version) save.disabled = false; }
  }
  function saved(edition) {
    edit = edition;
    save.disabled = true;
    const again = el("button", "other", nights < 2 ? "Ask again next night" : "Ask again tonight");
    again.type = "button";
    again.onclick = async () => {
      if (!current() || busy) return;
      const q = trial.value.trim() || check.question;
      nextNight();
      await tell(q);
      if (!$("live-answer").hidden) $("live-answer").scrollIntoView({block:"center"});
    };
    result.append(again);
  }
  trial.oninput = date.onchange = reset;
  reset();
  return {panel, reset, refresh, payload, current, saved};
}

async function withdrawAnswer(asked, live, edition) {
  if (busy || !call) return;
  stopNight(); run++; hush();
  const id = call.id;
  hold(true);
  try {
    const after = await post("/api/forget", {id, as:writer(), asked, edition});
    if (!call || call.id !== id) return;
    call = after;
    taught = taught.filter(q => q !== asked);
    $("can").hidden = true; $("can-say").replaceChildren();
    $("words").replaceChildren();
    const message = "Withdrawn now. Earlier conversations stay in the history.";
    if (!live) {
      morning();
      $("people-said").textContent = message;
      $("book-title").focus(); return;
    }
    const box = $("live-answer"), retest = el("button", "other", "Ask the same question again");
    showLiveAnswer();
    retest.type = "button";
    retest.onclick = () => tell(call.turns.at(-1).said);
    box.replaceChildren(el("p", "", message), retest); box.hidden = false;
    ready("Answer withdrawn");
  } finally { hold(false); }
}

// Use only the editions the phone actually answered on this call. A tap never
// submits a sentence, plays a reply or asks another question to test the pause.
function pausePanel(panel, view, choose) {
  panel.replaceChildren();
  const choices = view?.pausable || [];
  const paused = view?.reviews.filter(r => r.review) || [];
  panel.hidden = !choices.length && !paused.length;
  if (panel.hidden) return;
  const status = el("p");
  status.setAttribute("role", "status");
  status.tabIndex = -1;
  status.textContent = paused.map(r => "Paused · " + r.question).join("\n");
  panel.append(status);
  if (choices.length) panel.append(el("p", "", "The phone can miss spoken or typed objections. Tap an active reply to pause it."));
  for (const choice of choices) {
    const button = el("button", "other", "Pause · " + choice.asked);
    button.type = "button";
    button.onclick = async () => {
      if (!button.isConnected || isOff(button)) return;
      try { await choose(view, choice); }
      catch (err) {
        status.setAttribute("role", "alert");
        status.textContent = "Pause not confirmed. " + err.message;
      }
    };
    panel.append(button);
  }
  panel.append(el("p", "", "This rehearsal can’t call or alert anyone."));
}

async function pauseReply(view, choice) {
  const receipt = await post("/api/pause", {id:view.id, ...choice});
  if (receipt.id !== view.id || receipt.paused?.turn !== choice.turn ||
      receipt.paused.edition !== choice.edition || receipt.paused.asked !== choice.asked ||
      !receipt.reviews?.some(r => r.manual && r.review === choice.edition && r.question === choice.asked) ||
      !Array.isArray(receipt.pausable) || receipt.pausable.some(r => r.edition === choice.edition)) {
    throw new Error("The phone didn’t confirm the selected reply.");
  }
  return {...view, ...receipt, say:[], sounds:[], recorded:false,
    answers:view.answers.filter(a => a.edition !== choice.edition)};
}

async function pauseAtNight(view, choice) {
  if (busy || call !== view || document.body.dataset.kind !== "night") return;
  stopNight(); hold(true); mic?.abort();
  const current = view.turns.at(-1)?.by?.edition === choice.edition;
  if (current) { run++; hush(); $("aloud").textContent = ""; }
  try {
    const after = await pauseReply(view, choice);
    if (call !== view) return;
    call = after;
    taught = taught.filter(q => q !== choice.asked);
    $("can").hidden = true; $("can-say").replaceChildren();
    if (current) $("words").replaceChildren();
    if (call.turns.at(chosen)?.by?.edition === choice.edition) {
      $("why").hidden = true;
      chosen = -1;
    }
    showLiveAnswer();
    ready("Reply paused. Nobody was contacted.");
    $("answer-pauses").querySelector('[role="status"]').focus();
  } finally { if (call?.id === view.id) hold(false); }
}

function showLiveAnswer() {
  pausePanel($("answer-pauses"), call, pauseAtNight);
  const lastTurn = call.turns.at(-1);
  const panel = $("live-answer");
  panel.hidden = true; panel.replaceChildren();
  if (lastTurn?.disputed) {
    $("can").hidden = true; $("can-say").replaceChildren();
    const again = el("button", "other", "Ask about it again");
    again.type = "button";
    again.onclick = () => tell(lastTurn.disputed);
    panel.append(el("p", "", "Joan paused this answer. Ruth can check it in the morning."), again);
    panel.hidden = false;
  }
  const answer = lastTurn?.by && call.answers.find(a => a.edition === lastTurn.by.edition);
  if (!answer) return;
  const withdraw = el("button", "other", "Withdraw this answer");
  withdraw.type = "button";
  withdraw.onclick = () => withdrawAnswer(lastTurn.by.asked, true, answer.edition).catch(e => { panel.append(el("p", "", e.message)); });
  panel.append(el("p", "", "From " + lastTurn.by.who + " · “" + lastTurn.reply.join(" ") + "”"), withdraw);
  panel.hidden = false;
}
