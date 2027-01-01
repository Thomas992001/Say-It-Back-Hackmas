# Say It Back

**Her family can save an answer. Joan can stop it.**

[Take Joan’s place](https://thomas992001.github.io/Say-It-Back-Hackmas/) · [Watch the 23-second call](https://thomas992001.github.io/Say-It-Back-Hackmas/#film) · [Inspect the Sprite test](https://thomas992001.github.io/Say-It-Back-Hackmas/#test)

[![In a bedroom at 3:10 a.m., Joan checks an empty drawer next to her phone.](docs/cover.png)](https://thomas992001.github.io/Say-It-Back-Hackmas/)

Joan can ask the same question a dozen times at night. Her daughter Ruth is asleep. The bedside agent can patiently repeat a family answer. That becomes a problem when the answer is wrong.

## Try to break it

1. Open the [rehearsal](https://thomas992001.github.io/Say-It-Back-Hackmas/). The phone says Joan’s glasses are in the kitchen drawer. Interrupt it in your own words. The microphone is optional.
2. The phone tries *spectacles* and *scarf*. A successful objection blocks the first answer and leaves the second alone. Review the preview, undo it if needed, then choose **Yes, ask tomorrow** to run both checks on a fresh call. **Ask your own** accepts unscripted follow-ups on either night. You can challenge another answer there without changing the comparison behind it.
3. End the call and start over. Ask “Where is my scarf?”, choose **Say more**, then say “There’s nothing on the chair.” The phone should leave the glasses answer active. An unrecognised objection is a miss. The interface shows both checks before claiming success.

4. Try the opposite decision. Ask the phone to keep the answer. If it is unsure, choose **Keep it** or **Pause it**, or use **Say more**. A button choice is labelled separately from speech.

## What ran where

| Experience | Listener | What it demonstrates |
|---|---|---|
| [Private Sprite, run one](docs/field1.json) and [run two](docs/field2.json) | **Anthropic (Claude) via a Sprites connector** | A real cold stop between objection and follow-up. Both text runs restored two turns, withheld the drawer reply and answered the scarf question. |
| [Current local comparison](docs/timelines.json) | Claude via direct API, text only | Two separate fictional calls, one pause and one keep. After process exit a fresh local process restored three turns per call. We used the exact same spectacles question before and after, then checked the scarf. Rules also passed this pair. |
| [Public practice call](https://thomas992001.github.io/Say-It-Back-Hackmas/) | Python word rules in the visitor’s tab | The same call and answer-selection logic, including a simulated next night. It makes no request to the private agent. |
| [Earlier local recording](docs/phone.mp4) | Deepgram speech and Claude, direct API calls | A synthetic microphone clip, real recognition and the two actual replies. Captions are built in. |
| [Full app](web/index.html) | Rules by default, optional configured services | A whole night, an evening plan change, a morning review, three-night previews and withdrawal. |

The Sprite stores a text diary and tracks the exact edition of each paused answer in the same family rehearsal. The [listener](sayitback/model.py) interprets intent and links follow-ups to earlier topics. The [call](sayitback/call.py) chooses what Joan actually hears from the plan and approved replies. The [diary](sayitback/diary.py) can rebuild a call from the recorded events. A withdrawn answer is excluded from future choices. Its history is retained.

The [tested runtime](https://github.com/Thomas992001/Say-It-Back-Hackmas/tree/5d77efef8055c306af3dd106a2fa277d06de7f9d) is preserved in the first commit. [File hashes](docs/runtime.json) identify all 34 runtime files. The two rephrased questions after cold stops took 6.97 and 6.74 seconds including the client network. These are two observations. The current source adds follow-up handling, clearer practice and microphone notices, prerecorded lines and the browser experience. Those changes were checked locally. The public page runs independently of the private Sprite. Its recording and cold-start results are historical evidence. The current two-branch experiment was run locally.

## Run the full app with no keys

Use Python 3.12 in the repository root.

```sh
python -B -m sayitback.demo
```

Open [localhost on port 8799](http://127.0.0.1:8799/). The demo ignores configured keys, disables the disk diary and uses 40 prerecorded fictional lines from Deepgram Florence. Other lines use a local English device voice when available or remain on screen. Try **Tell the phone it’s wrong**, **Try three nights** or **Play a whole night**. The phone does not make real calls.

For the public version, run `python -m http.server 8000 --bind 127.0.0.1 --directory docs` and open [port 8000](http://127.0.0.1:8000/). Pyodide runs the [Python adapter](docs/rehearse.py) inside a worker. The runtime is served from the same origin. See [runtime sources and notices](docs/runtime/NOTICES.txt). After changing the Python core, regenerate the browser copy with `python tools/build_rules.py`.

## Check the evidence

```sh
python -B -m unittest discover -s tests
python -B tools/check_demo.py
```

A full Git clone can also run `python -B tools/check_demo.py --history` to compare the earlier commit against the measured file hashes. This checks internal consistency and replays the rules locally. It does not make a fresh cloud request.

## Reproduce the private deployment

Use a dedicated test Sprite with fictional data. Creating resources and calling configured APIs may incur charges.

1. The [deployment helper](deploy/sprite.py) targets a private Sprite named `say-it-back`. Use an unused name in a test organization. Supply a scoped Sprites token via the local environment. On Windows the alternative is `deploy/save_fly_token.ps1` and then `deploy/with_fly.ps1 check`. The token belongs outside the repository.
2. For a fresh Sprite run `python deploy/sprite.py create` once. For an existing dedicated installation use `install` after reviewing the target. Once installed, add an Anthropic connector in Fly, restricted to that Sprite. Check the matched resource list. The [gateway client](sayitback/gateway.py) discovers the connector at runtime. Fly attaches the provider key outside the Sprite.
3. Run `python deploy/sprite.py status` to verify private access and the listener. Review `lock` before applying it to a dedicated machine. It restricts egress. Run `python deploy/sprite.py test` for the remote unit suite.
4. In the authenticated phone, start the objection challenge. Keep the call identifier private. Stop the test machine after the objection, wait for confirmed cold state, then use the same call to re-ask the question and the control. A page refresh alone does not demonstrate persistence.

## Limits and privacy

Only use fictional details. The public rehearsal sends no typed words to our servers. Your browser may send audio to its recognition provider if you choose the mic. Ending the call discards its worker. GitHub Pages receives ordinary file requests. The local app is separate. With services configured, Claude can receive text and question cues, Deepgram can receive microphone clips and reply text, and the optional diary keeps text across restarts. Revoking an answer cannot remove previously downloaded audio.

Speech and intent can be misheard. In one development comparison with synthetic speech in noise, Claude-assisted listening completed 7 of 12 three-turn conversations versus 4 with the same handler using rules. A separate three-conversation check yielded 1 versus 0. Those samples do not establish a reliable advantage with real speakers. No older adult has tried this prototype. This fictional rehearsal cannot provide medical advice or summon help.
