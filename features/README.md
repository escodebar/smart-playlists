# Features

How the whole system behaves, as scenarios in Gherkin. Each scenario starts
a fresh Rotation FM: MPD (with silent output), NATS (with JetStream and
MQTT), the listening tracker, beets, `curator`, `dj`, and the Telegram bot
against a stand-in Telegram server. Albums are tiny FLAC files of silence
that really play, so the tracker counts real listening time. Only listening
from past days ("heard ... 10 days ago") is published straight to the event
stream, as the tracker would have.

| Feature                                    | About                          |
|--------------------------------------------|--------------------------------|
| [listening](listening.feature)             | what counts as played          |
| [playlists](playlists.feature)             | what each playlist holds       |
| [queue](queue.feature)                     | playing an album next          |
| [skip](skip.feature)                       | moving on to the next album    |
| [telegram](telegram.feature)               | the bot, and who it answers    |
| [player](player.feature)                   | the player in Telegram         |

Run them in the dev shell (about three minutes):

```bash
pytest features
```

`nix flake check` runs them too.

Scenarios tagged `@monthly` are left out of these runs: they play music
like the others, but what they check is also covered by faster unit tests, or
matters less. They are meant to run now and then, eventually on the real
setup:

```bash
pytest features -m monthly   # only those
pytest features -m ""        # all of them
```

The sentences are implemented in [`conftest.py`](conftest.py);
[`system.py`](system.py) starts the system.
