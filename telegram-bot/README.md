# Telegram Bot

Control the music from your phone: the same as [dj](../dj/README.md) and the
[librarian](../librarian/README.md), through Telegram. Every action runs
`dj` or `librarian`, so it behaves exactly the same.

## Admins and guests

**Admins** are the user ids in `TELEGRAM_ALLOWED_USERS` (and its file). They
can do everything: play, import, check and remove albums, and let guests in.

**Guests** are friends who come over. They can use the player: see what's
playing, skip, browse the albums and playlists, play something, change the
volume. They can't import, check albums, or let others in, and the bot doesn't
show them those buttons.

Anyone else who writes to the bot is asked to wait, and every admin gets:

```
User 999 (@ana) would like to use the bot.
[ ✅ Tonight ]  [ ✅ For good ]  [ ❌ No ]
```

The first admin to answer decides; the question then says who decided, for
every admin. **Tonight** lets them in until 6:00 the next morning, the
computer's local time; **For good** until an admin removes them. Someone
refused isn't asked about again. `/guests` lists the guests and the refused,
with a button to remove each guest or to forget a refusal.

The bot keeps its guests in `guests.json` in its state folder
(`TELEGRAM_STATE`), readable only by the user running it.

## The player

`/start` shows the player: one message with the album's cover, what's
playing, and buttons to control it.

```
[ the cover of Love Letters ]
▶ Metronomy - Love Letters
Next: Metronomy - Summer 08

[ ⏭ Skip ]  [ ⭐ ]  [ 💿 Albums ]  [ 📋 Playlists ]
[🟩][🟩][🟩][🟩][⬜][⬜][⬜][⬜]
```

⭐ marks the track playing as a highlight: the player says which one
("⭐ Night Thoughts: 3. Track 3"). Nothing changes in the music; the bot
records who liked which track, and when (see [what it records](#what-it-records)).

The last row is the volume: eight levels, the quietest on the left, the
loudest on the right. Tapping one sets it (`dj volume`); the levels up to the
current one are green. The row only appears when MPD can change the volume:
with `mixer_type "none"` in MPD's output, the volume is the amplifier's.

The levels are spaced evenly in MPD's volume, 0% to 100%. When MPD turns the
sound card's own control (its ALSA mixer, the default for ALSA outputs), set
`TELEGRAM_VOLUME_RANGE` to that control's range in dB (`amixer -c <card> sget
<control>` at 0% shows it, e.g. `-42.00dB`: 42). The levels are then spaced
evenly in dB, which sounds like even steps, and land exactly on the control's
own steps when it has eight of them.

The player updates itself when the album changes, or when the music is
paused, resumed or stopped (not on every track). The cover comes from MPD
(`dj cover`): a cover image in the album's folder, or one embedded in its
files. When there is none, or nothing plays, the player shows a plain square.
beets' `fetchart` plugin puts a `cover.jpg` in each album's folder as it
imports; `beet fetchart` does it for albums imported before. Everyone has their
own player; `/start` again moves it to the bottom of the chat. After the bot
restarts, `/start` brings it back.

Tapping through the player edits that same message instead of sending new
ones, so the chat stays clean; the cover stays while you browse. "◀ Back" leads back up, to the player in the end.

- **💿 Albums:** the artists, ten per page with "◀ Previous" and "Next ▶".
  Tapping an artist shows their albums; tapping an album shows what to do
  with it:

  ```
  Metronomy - Love Letters
  [ ▶ Play now ]  [ ⏭ Play next ]
  [ 🩺 Check ]  [ ◀ Back ]
  ```

  "Play now" is `dj queue --now`, "Play next" is `dj queue`. "🩺 Check"
  (admins only; guests don't see it) is `librarian check`: for when something didn't play right. An album that
  doesn't play to the end is removed from the library, and the player says why.
- **📋 Playlists:** a button per playlist. Tapping one regenerates it (`dj
  show`) and lists its albums, the first ten of a long one:

  ```
  Top 10: 3 albums
  1. Metronomy - Love Letters
  2. Metronomy - Summer 08
  3. Metronomy - The English Riviera
  [ ▶ Play ]  [ 🔀 Shuffle ]  [ ◀ Back ]
  ```

## Commands

The commands do the same without the player, for when you know what you want.

| Message              | Does                                                     |
|----------------------|----------------------------------------------------------|
| `/play <playlist>`   | `dj play <playlist>`                                     |
| `/shuffle <playlist>`| `dj play <playlist> --shuffle`                           |
| `/play`, `/shuffle`  | shows a button per playlist                              |
| `/skip`              | `dj skip`                                                |
| `/queue <album>`     | `dj queue <album>`                                       |
| `/import`            | `librarian import` (admins)                              |
| `/guests`            | lists the guests, to remove them (admins)                |
| `/start`             | shows the player                                         |

The bot replies with what dj printed. When it runs dj or the librarian, it
tells them who's acting (`DJ_WHO=telegram:<id>`, their name, `DJ_VIA=telegram`;
the same with `LIBRARIAN_`), so their [events](../events/README.md) say who
played, skipped or imported what.

## What it records

The bot publishes what people do with it (see
[events](../events/README.md)). Each event
says who (their Telegram id and name) and their role: `admin`, `guest`, or
`stranger` for someone not let in.

| Event              | Details                                                    |
|--------------------|------------------------------------------------------------|
| `pressed`          | a button or command that runs dj (skip, play, shuffle, queue, play now, play next, volume), and what was asked |
| `opened player`    | `/start`                                                   |
| `browsed`          | the albums, an artist, an album's card, the playlists, a playlist's card |
| `highlighted`      | the track playing, and its album                           |
| `asked to join`    | someone the bot doesn't know wrote to it                   |
| `let in`           | the guest, `tonight` or `for good`                         |
| `turned away`      | someone an admin refused                                   |
| `removed guest`, `forgot refusal` | from `/guests`                              |
| `not allowed`      | a guest tried something only admins may do                 |
| `imported`         | `/import`, and the librarian's report                      |
| `answered`         | an import question: the album and the decision             |
| `checked`          | an album, and what the librarian found                     |

The result is `done`, or what went wrong in the bot itself (`nothing is
playing` for a highlight). A press is recorded as pressed; whether dj then did
is in dj's events. `TELEGRAM_EVENTS=off` records nothing.

## Albums it can't place

When an import skips albums (no confident match), the bot asks about each one.
It asks only whoever sent `/import`; nobody else is bothered with it. When the
import was started from the terminal, it can't tell who that was, so it asks
every admin. The question lists beets'
suggestions as buttons (five at a time, with "More suggestions"), plus "Import
as tagged" and "Skip". Tapping a suggestion imports the album as exactly that
release.

The librarian checks every album it imports; the import report, or the
answered question, says which ones it removed because a track doesn't play to
the end or is missing.

## Setup

1. In Telegram, talk to [@BotFather](https://t.me/BotFather): `/newbot`,
   choose a name. It gives you a token.
2. Start the bot with the token (see below) and send it any message. It
   answers with your user id: you're not an admin yet.
3. Restart it with your id in `TELEGRAM_ALLOWED_USERS`.

```bash
TELEGRAM_BOT_TOKEN_FILE=~/.config/rotation-fm/telegram-token TELEGRAM_ALLOWED_USERS=123456789 telegram-bot
```

Run it on the computer that runs MPD, with the same environment as dj and the
librarian (`MPD_HOST`, `PLAYLISTS_DIR`, `LIBRARIAN_INCOMING`, `ROTATION_FM_MQTT`, ...). It asks Telegram for new messages (long
polling), so it needs no open port or public address.

Keep the token secret: anyone with it can impersonate the bot. Only admins,
and the guests they let in, can make it do anything.

## Configuration

| Environment variable     | Default                                       |
|--------------------------|-----------------------------------------------|
| `TELEGRAM_BOT_TOKEN_FILE`| file holding the token (or `TELEGRAM_BOT_TOKEN`) |
| `TELEGRAM_ALLOWED_USERS` | none: the admins' user ids, separated by commas or spaces |
| `TELEGRAM_ALLOWED_USERS_FILE` | file with more admins, to keep them out of your configuration |
| `TELEGRAM_STATE`         | `~/.local/share/rotation-fm/telegram-bot`: where it keeps the guests and unsent events |
| `TELEGRAM_EVENTS`        | on; `off` records nothing                     |
| `ROTATION_FM_MQTT`, ...  | where NATS is: see [events](../events/README.md#configuration) |
| `TELEGRAM_VOLUME_RANGE`  | none: the range of the sound card's volume control in dB (see [the player](#the-player)) |
| `TELEGRAM_API_URL`       | `https://api.telegram.org`                    |
