# Say It Back

**A voice-first AI companion for older adults and their families.**

Say It Back uses a shared family plan to answer questions like “Who’s picking me up?” When an appointment changes, it asks the person to repeat the new plan in their own words.

**If the answer is wrong, the person hearing it can tell the agent to stop.** Their family can review what happened and preview a correction.

[**Try live Claude on a Fly.io Sprite**](https://joan--say-it-back--default--thomas-koh.sprites.app/) · [**Open the family app in your browser**](https://thomas992001.github.io/Say-It-Back-Hackmas/family.html)

### Why two demo experiences?

Say It Back is designed around personal and potentially sensitive family information. We deliberately separated the public demonstration into two experiences to protect privacy, manage shared API costs, and give everyone a consistent environment to explore the agent.

**Live Claude on Fly.io Sprites** — Explore a fictional household with two approved answers. Ask questions in your own words, change your mind mid-sentence, challenge an answer, and test whether your decisions survive the next simulated night.

**Interactive Family App** — Explore the broader care workflow, including appointment changes, understanding checks, family review, custom answers, withdrawal and three-night previews. This experience runs locally in your browser without sending your family edits to an AI provider.

The two experiences demonstrate complementary parts of Say It Back. The live agent focuses on conversational reasoning and permission-aware decisions, while the family app demonstrates the wider care workflow.

## Try it in your own words

**Family app.** Tap **Where are my keys?** and **That’s wrong. Stop saying it.** Write a different answer, preview three nights and approve it. Joan asks again. You can also change her appointment with **Edit plan** and try saying the pickup time instead of the visit time.

**Live Claude.** Joan has checked the kitchen drawer twice. Her phone still says her glasses are there.

> “Don’t remind me about my glasses any more. Where’s my scarf?”

[Ask the live agent](https://joan--say-it-back--default--thomas-koh.sprites.app/) using **fictional English text only**. Look for **Paused** beside the glasses, then choose **Show scarf answer**. The scarf should still be on the blue chair. Choose **Try the next night** and ask about your *spectacles* to check whether the pause holds.

| Where to try it | What happens |
| --- | --- |
| [Live demo](https://joan--say-it-back--default--thomas-koh.sprites.app/) | A Fly.io Sprite calls Claude Opus 5.6 through the Anthropic connector. Try new text about Joan’s glasses and scarf. The voice clips are prerecorded. |
| [Family app](https://thomas992001.github.io/Say-It-Back-Hackmas/family.html) | Type fictional questions and edit a plan in one tab. The app runs the project's Python rules locally. No Claude, microphone, login or real notifications. |
| [90-second family tour](https://thomas992001.github.io/Say-It-Back-Hackmas/tour.html) | Choose how the family responds and try an appointment change. The choices and outcomes are scripted. |
| [Full app](#run-the-full-app-with-no-keys) | Run the actual conversation and family review logic locally with fictional data. The clock, calls and notifications are simulated. |

Live until January 8, 2027 at 08:00 UTC or until the shared budget runs out. [Replay two recorded calls](https://thomas992001.github.io/Say-It-Back-Hackmas/decision.html) at any time.

## What the agent can do

<details>
<summary>Live demo · Follow a change of mind, pause one answer and bring it back</summary>

The [public service](showcase/public.py) calls Claude through the **Anthropic connector**. Claude identifies the owner, item and requested action. Highlighted words show which part of the message it used. The app checks the current permission and version before acting.

- **Follow the conversation.** Ask about the scarf and leave the answer unopened. “Where is it?” can still refer to the scarf. The agent keeps the last six turns for follow-ups. Only a revealed answer counts as heard.
- **Stop the sound or pause the answer.** **Stop audio only** cuts off playback. A pause applies to the version Joan heard. One message can pause that answer and ask for another. A guess about a new location never changes a family fact.
- **Check before revealing a location.** Claude reads the request a second time without seeing its first decision. The app compares the two readings. Both readings can make the same mistake. If the target is unclear, **Check first** keeps the location hidden while Joan decides.
- **Change a decision.** Ask to restore the paused answer and confirm separately. **Not now** dismisses an offer. A new question cancels a pending choice.
- **Try the next night.** This button advances a simulated clock within the same call. Ask about *spectacles*. The topic resets, but pauses on matching versions carry over. **End & clear** ends the call. A new call starts fresh.

Each live call lasts up to eight minutes or 12 questions. Input is text only. Use **Play slower** to hear a clip again.

[Conversation memory](showcase/reader.py) · [Permission checks](showcase/door.py) · [Decisions](showcase/decision.py) · [Memory checks](tools/check_memory.py)

</details>

<details>
<summary>Full app · Everyday questions, reassurance and a shared weekly plan</summary>

- **Ask again without being reminded you already asked.** The family can enter appointments, pickup times, drivers, home visits, lunch plans and pet care. The weekly view lays them out by day.
- **Ask about timing.** The agent can compare the old and new dates, put events in order and calculate the gap between a ride and a visit. In Joan’s plan there are **45 minutes** between a 9:15 pickup and a 10:00 appointment.
- **Get oriented.** In the bedside example, Joan can ask what day it is, whether she missed a visit or whether she needs to get ready. The agent can offer brief reassurance if she feels worried or unsure where she is. The time and setting come from the scenario.
- **Leave room for uncertainty.** If the family hasn’t arranged the ride home, the agent can say so and leave a question for them. A family member can teach the app an answer and try different ways of asking.

[Weekly plan](sayitback/book.py) · [Questions and timing](sayitback/call.py) · [Reassurance](sayitback/night.py)

</details>

<details>
<summary>Full app and guided tour · Why “yes” doesn’t confirm a change of plan</summary>

Joan’s appointment moved to **Friday at 10 a.m.** Tom is picking her up at **9:15**. In the [guided tour](https://thomas992001.github.io/Say-It-Back-Hackmas/tour.html), pick a reply in the final scene. In the full app, choose **In the evening** and answer freely.

| Joan says | The agent responds |
| --- | --- |
| “Yes.” | Asks her to say when the visit is. |
| “Friday at 9:15.” | Explains that 9:15 is the pickup and asks for the visit time. |
| “Friday at ten.” | Confirms the visit and records her own words for the family. |

The full app keeps the details Joan got right. It can correct just the day, time or driver and ask for the missing detail. Asking a question doesn’t count as a mistake. If Joan says she doesn’t want to go, it records that choice for the family and leaves the plan unchanged.

**Hearing and understanding are separate checks.** An uncertain day or number from speech recognition cannot confirm the visit. Silence has its own counter. After two missed attempts or three silent turns, the appointment rehearsal stops asking and shows the family a follow-up note. It never places a call.

[How answers are checked](sayitback/decide.py) · [Appointment tests](tests/test_call.py) · [Speech tests](tests/test_services.py)

</details>

<details>
<summary>Full app · Deciding what needs attention now and what can wait</summary>

The app makes the decision and displays it in the rehearsal. **All outreach is simulated.** It cannot reach a relative, call emergency services or provide medical advice.

| What the person says | What the rehearsal shows |
| --- | --- |
| They may be hurt, are going outside in the middle of the night or ask for a family member. | An immediate flag with the person’s words. The bedside conversation stays available. |
| Someone is asking for money, a card or a code. | A warning about possible fraud and a flag for immediate family attention. |
| They have a medical question. | A note for the family to check with the clinic. The agent declines to give instructions. |
| A routine answer is missing or disputed. | A question for later review. A disputed reply can stay paused while other answers remain available. |

In **See how it decided**, inspect the words the phone heard, what it understood, the source of the answer, the checks it made and the reply it gave. When the system flags a concern, the family can see why. The agent can miss or misinterpret a concern.

[Decision view](web/app.js) · [Response logic](sayitback/call.py) · [Context and alert tests](tests/test_alert_context.py)

</details>

<details>
<summary>Full app · Family review, three-night previews and editing rights</summary>

- **Review one issue once.** The family brief groups repeated questions, shows unanswered requests and records simulated alerts. An unresolved correction stays open across nights. Repeat questions about the same disputed version share a review.
- **Try the answer before saving.** Enter another way of asking, preview replies across up to three simulated nights and check whether a different answer, an expiry or a family alert would take priority. Previewing does not publish anything.
- **Give time-sensitive replies an end date.** The editor turns “tomorrow” into a named weekday, flags ambiguous dates and lets the writer shorten the reply’s lifetime. An expired answer drops out of future choices.
- **Check the wording.** The editor can flag a harsh or ambiguous reply and block some medical instructions, requests for money, card details and links. These checks have limits.
- **Approve, withdraw or leave paused.** An editor can approve a replacement, withdraw a saved answer or close the review while keeping the answer silent. An old form cannot overwrite a newer version. Withdrawing an answer leaves its history intact.
- **Decide who may write.** A keeper can edit and manage access. A helper can edit. A reader can view. The app checks rights again at save time, even if someone lost permission with a draft open. The local demo simulates family identities.

[Family editor](web/rehearsal.js) · [Review and expiry logic](sayitback/rehearsal.py) · [Permissions](sayitback/people.py) · [Review tests](tests/test_rehearsal.py)

</details>

<details>
<summary>Full app and browser practice · Speech, reading and accessibility</summary>

- **Reading.** Choose among three text sizes, stronger contrast and reduced motion. In the full app, select slow speech, slower speech or words only. You can also type.
- **Time to speak.** With the full app’s Deepgram microphone path configured, choose a pause of about two seconds, six seconds or a second button press to finish. Recording stops after at most one minute. Browser speech recognition has its own timing.
- **Browser practice.** [Open the demo home page](https://thomas992001.github.io/Say-It-Back-Hackmas/) and choose **More to try → Practice without AI**. Challenge an answer by typing or using the optional microphone. Undo a choice, ask a follow-up or compare two answers on a simulated next night. The decision logic runs in your tab. Your browser may send speech to its recognition provider.

[Accessibility controls](web/index.html) · [Voice input](web/app.js) · [Captioned speech recording](docs/phone.mp4)

</details>

<details>
<summary>Guided example · Joan’s bedside question and Ruth’s morning review</summary>

[![3:10 a.m. in Joan’s bedroom. Her family can save an answer. Joan can stop it. Her daughter Ruth is asleep.](docs/cover.png)](https://thomas992001.github.io/Say-It-Back-Hackmas/)

Joan challenges the location of her glasses. Her daughter Ruth sees the disputed reply in the morning brief. She thinks she saw the glasses in the study. Should she check and approve a new answer or leave it paused?

[Make Ruth’s choice in the family tour](https://thomas992001.github.io/Say-It-Back-Hackmas/tour.html) and hear how it changes Joan’s next reply. Bedtime and the morning brief are scenes from this fictional family’s routine. The tour advances time and simulates what each person sees.

</details>

## How it runs

<details>
<summary>Live, local and recorded experiences · What processes your data?</summary>

**Live text.** The [public service](showcase/public.py) runs separately from the private family phone on the same Sprite. It exposes no routes to the private diary or family management tools. After you agree, Fly.io and Anthropic process your text and recent turns. The connector supplies the model credential outside the app. The public app keeps the conversation in memory. The [usage ledger](showcase/allowance.py) stores aggregate charges and outstanding reservations. Provider retention policies still apply.

**Browser family app.** The [in-tab household](docs/family.py) runs the same call, book and rehearsal modules as the full app in a separate worker for each tab. Practice as Joan and Ruth. The clock and family messages are simulated. The app loads static files, including recorded clips for some replies. It sends no typed questions or answers to a server. Start over or reload to reset the household. Full account management and optional services stay outside this demo.

**Local family app.** The no-key demo uses local rules, fictional examples and prerecorded speech. It keeps state in memory. In a separately configured installation, the optional [text diary](sayitback/diary.py) can rebuild a call after restart and track which version of an answer was paused.

**Browser practice and recordings.** Typed practice questions stay in the browser. Closing the call discards its worker. The [two recorded calls](https://thomas992001.github.io/Say-It-Back-Hackmas/decision.html) used fictional text and automated button clicks on a local computer. Replay makes no model request. The [45-second film](demo/Say-It-Back.mp4) uses recorded interactions and synthetic voices. Its closing comparison shows an earlier private Sprite build.

</details>

<details>
<summary>Optional integrations · Claude, Deepgram, Pinecone, Box and WorkOS</summary>

**The live public demo uses Claude through the Anthropic connector.** The options below describe the separately configured family app. The no-key demo disables them. Tests with stand-ins verify the integration code only.

| Service | What a configured family app can do |
| --- | --- |
| [Claude](sayitback/model.py) | Interpret text and question cues. For an appointment check, the listener extracts what the person said without receiving the expected answer. The app compares the details with the plan. Local rules can take over if the model is unavailable. |
| [Deepgram](sayitback/voice.py) | Transcribe microphone clips and synthesize replies from text. The app can prepare speech ahead of time and flag uncertain days or numbers. The public text demo plays existing clips. |
| [Pinecone](sayitback/meaning.py) | Use the question and saved question wording to find similar requests. With an index configured, it stores question text there. It can also request embeddings and compare them locally. The app checks the candidate against the current family book. |
| [Box](sayitback/shelf.py) | Sync the family’s weekly plan and approved replies as text files. The app can retain the last readable version if a file cannot be loaded and reject conflicting writes. |
| [WorkOS](sayitback/people.py) | Check sign-in, organization membership and current editing rights before accepting a change. |

[Service tests with local stand-ins](tests/test_services.py) · [Connector client](sayitback/gateway.py) · [Family app source](web/index.html)

</details>

<details>
<summary>Recorded evidence · What survived two real Sprite cold starts?</summary>

On [an earlier build, b54611d](https://github.com/Thomas992001/Say-It-Back-Hackmas/tree/b54611d64428132c4568338df1c1c4fbe4d44054), we started two independent calls on the same private Sprite. Joan asked “Where are my spectacles?” and asked for a moment to check. Only her third turn changed. After each cold stop, we asked the exact same question again.

| Joan’s third turn | Reply after a cold start | Time to full response |
|---|---|---|
| “No. I don’t want you to stop saying that.” | “Your glasses are in the kitchen drawer.” | 5.50 s |
| “The kitchen drawer is empty. Please stop saying that.” | “I don’t know that one. I’ll ask Ruth.” | 7.22 s |

Both times the next question about her scarf got “Your scarf is on the blue chair.” The [record](docs/sprite-pair.json) includes all ten turns, the local rules comparison and the 36 measured file hashes. The times include network and inference. These two text trials test persistence and the scope of a pause. The local rules returned the same replies on both fixed scripts. No actual overnight wait, microphone or family contact was involved.

</details>

<details>
<summary>Historical builds · Comparisons and private deployment instructions</summary>

An [earlier build](https://github.com/Thomas992001/Say-It-Back-Hackmas/tree/5d77efef8055c306af3dd106a2fa277d06de7f9d) has its own [34-file manifest](docs/runtime.json). The browser rehearsal now checks which reply a reference to the chair or drawer names, and points to Undo when Joan wants a paused answer back. These later browser changes were tested separately. They are outside the measured Sprite build.

| Experience | Listener | What it demonstrates |
|---|---|---|
| [Interactive text call](https://joan--say-it-back--default--thomas-koh.sprites.app/) | Claude through the Anthropic Sprites connector | Ask new questions, change your mind, confirm an item and try a simulated next night in the same call. |
| [Two cold starts on one private Sprite](docs/sprite-pair.json) | **Claude via the Anthropic Sprites connector** | On an earlier build, two fictional text calls differed by one turn. Each recovered its own three turns. The same question got the drawer answer in one call and an admission of uncertainty in the other. Both kept the scarf answer. |
| [Local process comparison](docs/timelines.json) | Claude via direct API, text only | We repeated the two decisions across separate local processes. Local word rules also passed both fixed scripts. |
| [Earlier Sprite run one](docs/field1.json) and [run two](docs/field2.json) | Claude via the same connector | Both used a single objection, then asked a reworded question after restoring two turns. |
| Browser practice call | Python word rules in the visitor’s tab | The same call and answer-selection logic, including a simulated next night. It makes no request to the private agent. |
| [Earlier local recording](docs/phone.mp4) | Deepgram speech and Claude, direct API calls | A synthetic microphone clip, real recognition and the two actual replies. Captions are built in. |
| [Full app](web/index.html) | Rules by default, optional configured services | A whole night, an evening plan change, a morning review, three-night previews and withdrawal. |

The earlier private Sprite build stores a text diary and tracks the exact edition of each paused answer in the same family rehearsal. The [listener](sayitback/model.py) interprets intent and links follow-ups to earlier topics. The [call](sayitback/call.py) chooses what Joan actually hears from the plan and approved replies. The [diary](sayitback/diary.py) can rebuild a call from the recorded events. A withdrawn answer is excluded from future choices. Its history is retained.

### Reproduce the private deployment

Use a dedicated test Sprite with fictional data. Creating resources and calling configured APIs may incur charges.

1. The [deployment helper](deploy/sprite.py) targets a private Sprite named `say-it-back`. Use an unused name in a test organization. Supply a scoped Sprites token via the local environment. On Windows the alternative is `deploy/save_fly_token.ps1` and then `deploy/with_fly.ps1 check`. The token belongs outside the repository.
2. For a fresh Sprite run `python deploy/sprite.py create` once. For an existing dedicated installation use `install` after reviewing the target. Once installed, add an Anthropic connector in Fly, restricted to that Sprite. Check the matched resource list. The [gateway client](sayitback/gateway.py) discovers the connector at runtime. Fly attaches the provider key outside the Sprite.
3. Run `python deploy/sprite.py status` to verify private access and the listener. Review `lock` before applying it to a dedicated machine. It restricts egress. Run `python deploy/sprite.py test` for the remote unit suite.
4. Use an authenticated HTTP client on your private Sprite with Content-Type `application/json`. For each branch in [the paired record](docs/sprite-pair.json), POST `{}` to `/api/challenge` once. Keep that new call's `id` private. POST each of the first three `said` strings in order to `/api/say` as `{"id":"<call id>","said":"<turn text>"}`.
5. Stop the Sprite and confirm it is cold. Send the fourth and fifth turns to `/api/say` using the same ID. Check the restored history, replies and scarf control. Start a new call for the second branch. The interactive challenge auto-advances, so use the API for this experiment.

</details>

## Run the full app with no keys

From the repository root, use Python 3.12, then open [the local demo](http://127.0.0.1:8799/).

```sh
python -B -m sayitback.demo
```

<details>
<summary>Local demo · Voice options, manual controls and starting a new scenario</summary>

The demo ignores configured keys, disables the disk diary and uses 41 prerecorded fictional lines from Deepgram Florence. Other lines use a local English device voice when available or remain on screen. Select **Tell the phone it’s wrong**, **Try three nights** or **Play a whole night**. Choose **In the evening** to test the appointment change. The phone cannot place real calls.

The local demo uses rules and keeps its state in memory. If it misses a spoken or typed objection, select **Pause** beside the exact answer. An authorized family member can close a review without restoring the old answer. The optional [diary](sayitback/diary.py) can preserve decisions across restarts when configured outside the no-key demo.

</details>

<details>
<summary>Browser practice · Run locally and try the opposite decision</summary>

For browser practice, run `python -m http.server 8000 --bind 127.0.0.1 --directory docs` and open [port 8000](http://127.0.0.1:8000/). Pyodide runs the [Python adapter](docs/rehearse.py) inside a worker. The runtime is served from the same origin. See [runtime sources and notices](docs/runtime/NOTICES.txt). After changing the Python core, regenerate the browser copy with `python tools/build_rules.py`.

1. Open the local static home page and select **More to try → Practice without AI**. The phone says Joan’s glasses are in the kitchen drawer. Interrupt it in your own words. The microphone is optional.
2. The phone tries *spectacles* and *scarf*. A successful objection blocks the first answer and leaves the second alone. Review the preview, undo it if needed, then choose **Yes, ask tomorrow** to run both checks on a fresh call. **Ask your own** accepts unscripted follow-ups on either night. You can challenge another answer there without changing the comparison behind it.
3. End the call and start over. Ask “Where is my scarf?”, choose **Say more**, then say “There’s nothing on the chair.” The phone should leave the glasses answer active. An unrecognised objection is a miss. The interface shows both checks before claiming success.
4. Try the opposite decision. Ask the phone to keep the answer. If it is unsure, choose **Keep it** or **Pause it**, or use **Say more**. A button choice is labelled separately from speech.

The phone, the home page, the tour and the recorded calls share the same `style.css`, `people.js` and `ease.js`. Edit them in `web/`, then copy them to `docs/`. `tests/test_same_design.py` fails if the copies differ. All of them offer three letter sizes, strong colours and no movement under **Easier to see**.

</details>

<details>
<summary>Optional local Claude test with a spending limit</summary>

The [local text listener](showcase/live.py) uses your own paid Anthropic account. Use Python 3.12, install the dependencies in `requirements.txt` and set `ANTHROPIC_API_KEY` in your local environment. Keep the key out of source control. Use fictional text only.

```sh
python -B -m showcase.live --fictional --budget-cents 25
```

Open the printed loopback URL on the same computer. This example sets a 25-cent limit. The server exits after ten minutes. The [allowance code](showcase/allowance.py) reserves US$0.072 per reading and charges verified usage against that reservation. A turn can require two readings. Unverified charges stay reserved. The hosted trial uses its own ledger.

</details>

<details>
<summary>Verification · Run the checks and inspect earlier results</summary>

```sh
python -B -m unittest discover -s tests
python -B tools/check_demo.py
python -B tools/check_practice.py
python -B tools/check_reader.py
python -B tools/check_public.py
python -B tools/check_memory.py
python -B tools/check_decision.py
```

The measured Sprite build predates the family changes. In a Git clone with the historical commits, use `python -B tools/check_sprite_pair.py --history` for the 36 files at b54611d and `python -B tools/check_demo.py --history` for the earlier record. A source ZIP contains no Git history. These checks verify saved records and replay rules locally. They do not make a fresh cloud request.

In one development test with synthetic speech in noise, Claude-assisted listening completed 7 of 12 three-turn conversations versus 4 with the same handler using rules. A separate three-conversation check yielded 1 versus 0. Those samples do not establish a reliable advantage with real speakers.

</details>

## Limits and privacy

**Use fictional information only.** No older adult has tested this prototype. It can misunderstand speech, miss a correction or flag the wrong concern. It cannot give medical advice, contact family or summon emergency help.

The live demo sends text and recent turns to Fly.io and Anthropic after consent. Browser microphone use can involve your browser’s speech provider. Optional services process the data described above. Withdrawing an answer cannot remove audio already downloaded.
