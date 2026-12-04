# The Request desk

First set up the app and the VM: see [setup.md](setup.md).

The Request desk is a Crew Bot that other people can talk to on Slack (or in a shared crew). They
ask for a short Windows 98 GIF and get one back. The request fills one of four fixed templates, so
nobody but you writes the code that runs on the VM. Requests wait their turn in the VM queue,
behind your own renders.

Crew 0.14.0 lets an app ship a bot only as a file, so `bots/art98-desk.kirobot` is that file. It
carries no skill, no schedule and no tool grant. The agent `art98-desk` (from the app) gives the
bot its four tools, in the `art98:requests` server.

## The four templates

| Template | Fields | What happens |
| --- | --- | --- |
| `notepad-says` | `text` (1 to 120 characters), `backdrop` (teal, navy, grey, maroon, olive, black) | Notepad opens on that colour and types the text |
| `message-box` | `title` (1 to 40), `message` (1 to 120), `icon` (info, warning, error, question), `buttons` (ok, yes-no) | A Windows 98 message box appears and a button is pressed |
| `calculator` | `expression`: whole numbers of up to 6 digits joined by `+ - * /`, at most 3 operators, at most 24 characters | Calculator works out the sum |
| `paint-doodle` | `shape` (smiley, heart, house, star), `colour` (red, blue, green, black, yellow, purple) | Paint draws the shape in that colour |

Text is printable ASCII only (no accents, tabs or line breaks, no space at either end). Each GIF
is at most 20 seconds of video, made at half size, 10 frames a second and 64 colours, and the app
refuses to hand back one over 8 MB.

## The seven clicks

Do them in this order. Each says what you should see.

1. **Settings** (Artware98 page, Settings tab). Set `art98_dir` and the VM token, or choose a
   render server, and tick **Allow requests** (`allow_requests`). Leave `allow_render` off if only
   the desk needs the VM: a request needs neither `allow_render` nor your approval of a script,
   because it runs only the app's own templates.
   - You see: "Saved."
2. **Import from file** (Crew, Bots). Choose `art98-desk.kirobot`. Read the card and confirm it.
   - You see: a card named `art98-desk` with the goal, Approval Normal, no schedules and "Skills it
     brings: (none)".
3. **Add abilities** (open the bot, the pencil **Edit bot**, **Abilities**). Pick **art98-desk**,
   read the preview, press **Add**.
   - You see: the preview lists only the `art98:requests` server.
4. **Workers at once** (the bot's **Profile**, **Settings**): set it to 1. Leave permissions on
   Normal and Heartbeat off.
   - You see: the value saved.
5. **Slack**: invite the Crew's Slack app to a channel, then, as yourself, send
   `!channel bot art98-desk` in it. Open the bot on the Bots page, so its chat is open.
   - You see: the bot answers in that channel.
6. **Share Slack access** (Settings, Messaging Channels, Slack; off by default): add the people who
   may ask. Read the warning below first.
   - You see: the people listed.
7. **Test**: send "notepad says: ship it".
   - You see: within about a minute a GIF, and a line with the position and the wait.

## Who can reach it

| Surface | Works? | Details |
| --- | --- | --- |
| Slack channel | Yes | `!channel bot art98-desk`, sent by you in the channel. Only an open Bot chat answers. People you allowed or shared Slack access with are heard. One thread at a time: while the bot works, a message from another thread is told to send it again when this one is done |
| Slack thread | Yes | `!bot art98-desk` joins one thread to the bot's open chat |
| Discord | No | `!bot` and `/bot` are owner-only. You can talk to the bot in your own DM |
| Telegram | No | Telegram has no bot routing. A Telegram chat can still reach the `art98-director` agent |
| Shared crew | Yes, not tried here | Teammates open Bots as you do. It needs IAM Identity Center and a Crew machine. They act with your access and see one VM |

**Share Slack access lets people use the bot as you.** Crew runs what they say with your
permissions. Add only people you would give your computer to, and keep the bot in Normal mode.

## The limits

| Code | When | What the requester sees |
| --- | --- | --- |
| `disabled` | `allow_requests` is off | Requests are off; ask the owner |
| `bad_fields` | A field does not fit its template | Which field and which limit |
| `queue_full` | `request_queue_max` requests are already waiting or running | Try again later |
| `requester_busy` | The same requester already has a request waiting or running | Wait for it |
| `rate_limited` | `request_per_hour` or `request_per_requester_hour` is used up | Try again later |
| `too_large` | The GIF is over 8 MB | No GIF |
| `timeout` | The render ran past `request_timeout_s` | No GIF |

The queue lives in the app's data folder, so it also orders requests against your own renders: an
owner render goes ahead of a waiting request, and never waits behind one that has not started.
The Artware98 status strip shows a waiting or running request in its job item.

## What the app guarantees, and what it does not

- The only code that runs on the VM for a request is one of the four app-owned files in
  `templates/`. A request's text is data: it is written to `fields.json` beside a private copy of
  the template, and the template reads it as JSON. It is never formatted into code or used as a
  path. With a render server the one file is sent with the fields as a string literal.
- The `requests` server has four tools and nothing else: no tool writes or runs a scene, drives
  the desktop or reads your files.
- **The app does not control what the bot's own worker does with Crew's default tools** (a shell
  and file tools). That is Crew's, and the card you approve in Normal mode is the control. Keep
  the bot in Normal mode and **Workers at once** at 1.
- People who reach the bot through Share Slack access or a shared crew act with your permissions.
