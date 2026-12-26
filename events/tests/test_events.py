"""Recording events: published to NATS, kept in one stream, never in the
application's way."""

import datetime
import json
import os
import sqlite3
import subprocess
import sys

import pytest

from oldaq.music.events import Events, from_database, import_database, read
from oldaq.music.events.testing import Broker, free_port

WINTER = datetime.timezone(datetime.timedelta(hours=1))


def friday_night():
    return datetime.datetime(2026, 12, 25, 22, 30, tzinfo=WINTER)


def events(tmp_path, broker, **environ):
    return Events("dj", environ={**broker.environ, "DJ_STATE": str(tmp_path / "dj"), **environ}, clock=friday_night)


def away(tmp_path):
    """Where NATS isn't."""
    return {"ROTATION_FM_MQTT": f"mqtt://127.0.0.1:{free_port()}", "DJ_STATE": str(tmp_path / "dj")}


def test_an_event_keeps_utc_and_the_local_offset(tmp_path, broker):
    events(tmp_path, broker).record("skipped", album={"artist": "Metronomy", "album": "Love Letters"})

    [event] = broker.read()
    assert (event["time"], event["utc_offset"]) == ("2026-12-25T21:30:00.000Z", 60)
    assert (event["app"], event["kind"], event["result"]) == ("dj", "skipped", "done")
    assert event["details"] == {"album": {"artist": "Metronomy", "album": "Love Letters"}}


def test_events_are_published_by_application_and_kind(tmp_path, broker):
    log = events(tmp_path, broker)
    log.record("played", playlist="Top 10")
    log.record("set volume", "MPD has no volume control")

    assert [(e["kind"], e["result"]) for e in broker.read()] == [
        ("played", "done"), ("set volume", "MPD has no volume control")]
    assert broker.read(app="dj") == broker.read() and broker.read(app="curator") == []


def test_the_topic_is_the_application_and_the_kind():
    from oldaq.music.events import topic

    assert topic({"app": "dj", "kind": "set volume"}) == "rotation-fm/dj/set-volume"
    assert topic({"app": "listening-tracker", "kind": "lost MPD"}) == "rotation-fm/listening-tracker/lost-mpd"


def test_without_being_told_it_is_the_user_at_the_terminal(tmp_path, broker):
    events(tmp_path, broker).record("skipped")

    [event] = broker.read()
    assert event["who"].startswith("user:") and event["via"] == "terminal" and event["who_name"] is None


def test_an_application_running_it_says_who_is_acting(tmp_path, broker):
    events(tmp_path, broker, DJ_WHO="telegram:222", DJ_WHO_NAME="Ana (@ana)", DJ_VIA="telegram").record("skipped")

    [event] = broker.read()
    assert (event["who"], event["who_name"], event["via"]) == ("telegram:222", "Ana (@ana)", "telegram")


def test_an_application_acting_for_many_says_who_with_each_event(tmp_path, broker):
    log = Events("telegram-bot", environ={**broker.environ, "TELEGRAM_STATE": str(tmp_path / "bot")},
                 clock=friday_night, prefix="TELEGRAM")

    log.record("highlighted", actor=("telegram:222", "Ana (@ana)", "telegram"), track="Track 3")

    [event] = broker.read()
    assert (event["app"], event["who"], event["who_name"]) == ("telegram-bot", "telegram:222", "Ana (@ana)")
    assert event["details"] == {"track": "Track 3"}


def test_when_it_happened_can_be_given(tmp_path, broker):
    events(tmp_path, broker).record("finish", at=datetime.datetime(2026, 12, 1, 8, 0, 0, 250000, tzinfo=WINTER))

    assert broker.read()[0]["time"] == "2026-12-01T07:00:00.250Z"


def test_switched_off_it_records_nothing(tmp_path, broker):
    events(tmp_path, broker, DJ_EVENTS="off").record("skipped")
    Events("telegram-bot", environ={**broker.environ, "TELEGRAM_EVENTS": "off"}, prefix="TELEGRAM").record("x")

    assert broker.read() == []


# --- Never in the way ------------------------------------------------------------


def test_while_nats_is_away_events_wait_with_one_warning(tmp_path, capsys):
    log = Events("dj", environ=away(tmp_path), clock=friday_night)

    log.record("skipped")
    log.record("played")

    out, err = capsys.readouterr()
    assert out == ""
    assert err.count("dj: warning: could not record what happened") == 1
    waiting = [json.loads(line) for line in (tmp_path / "dj" / "unsent.jsonl").read_text().splitlines()]
    assert [e["kind"] for e in waiting] == ["skipped", "played"]


def test_what_waited_is_sent_first_once_nats_is_back(tmp_path, broker):
    Events("dj", environ=away(tmp_path), clock=friday_night).record("skipped")
    later = lambda: friday_night() + datetime.timedelta(minutes=5)  # noqa: E731

    Events("dj", environ={**broker.environ, "DJ_STATE": str(tmp_path / "dj")}, clock=later).record("played")

    assert [(e["kind"], e["time"]) for e in broker.read()] == [
        ("skipped", "2026-12-25T21:30:00.000Z"), ("played", "2026-12-25T21:35:00.000Z")]
    assert (tmp_path / "dj" / "unsent.jsonl").read_text() == ""


def test_waiting_events_are_private(tmp_path):
    Events("dj", environ=away(tmp_path)).record("skipped")

    assert (tmp_path / "dj").stat().st_mode & 0o777 == 0o700
    assert (tmp_path / "dj" / "unsent.jsonl").stat().st_mode & 0o777 == 0o600


def test_with_nowhere_to_wait_it_still_only_warns(tmp_path, capsys):
    (tmp_path / "dj").write_text("a file where the folder should be")

    Events("dj", environ=away(tmp_path)).record("skipped")

    assert capsys.readouterr().err.count("dj: warning: could not record what happened") == 1


def test_sending_keeps_nothing_when_nats_is_there(tmp_path, broker):
    events(tmp_path, broker).record("skipped")

    assert not (tmp_path / "dj").exists()


# --- Signing in --------------------------------------------------------------------


def test_with_a_user_and_password_file(tmp_path):
    import bcrypt

    hashed = bcrypt.hashpw(b"s3cret", bcrypt.gensalt(4)).decode()  # NATS keeps the hash
    (tmp_path / "password").write_text("s3cret\n")
    with Broker(tmp_path / "nats", users=[{"user": "rotation-fm", "password": hashed}]) as broker:
        signed_in = {**broker.environ, "ROTATION_FM_EVENTS_USER": "rotation-fm",
                     "ROTATION_FM_EVENTS_PASSWORD_FILE": str(tmp_path / "password")}
        broker.setup(signed_in)

        Events("dj", environ={**signed_in, "DJ_STATE": str(tmp_path / "dj")}).record("skipped")
        Events("dj", environ={**broker.environ, "DJ_STATE": str(tmp_path / "anonymous")}).record("played")

        assert [e["kind"] for e in read(environ=signed_in)] == ["skipped"]
        assert (tmp_path / "anonymous" / "unsent.jsonl").exists()  # refused: it waits


# --- The stream, and moving from the databases ------------------------------------


def test_setup_makes_the_stream_once(broker):
    assert broker.setup() is False  # the fixture made it


def test_reading_without_nats_raises(tmp_path):
    with pytest.raises(Exception):
        read(environ={"ROTATION_FM_NATS": f"nats://127.0.0.1:{free_port()}"})


def application_database(path):
    database = sqlite3.connect(path)
    database.executescript("""create table events (id integer primary key, time text not null,
        utc_offset integer not null, kind text not null, result text not null, who text not null,
        who_name text, via text not null, details text not null);
        insert into events (time, utc_offset, kind, result, who, via, details) values
        ('2026-12-20T20:00:00Z', 60, 'skipped', 'done', 'telegram:222', 'telegram', '{"album": "Love Letters"}');""")
    database.commit()
    database.close()


def history_database(path):
    database = sqlite3.connect(path)
    database.executescript("""CREATE TABLE events (id INTEGER PRIMARY KEY, time TEXT NOT NULL, type TEXT NOT NULL,
        file TEXT NOT NULL, musicbrainz_trackid TEXT, listened REAL, duration REAL, utc_offset INTEGER, details TEXT);
        INSERT INTO events (time, type, file, listened, duration) VALUES
          ('2026-12-01T20:00:00.123456+00:00', 'start', 'A/1.flac', 0.0, 180.0);
        INSERT INTO events (time, type, file, listened, duration, utc_offset, details) VALUES
          ('2026-12-01T20:00:30+00:00', 'interrupt', 'A/1.flac', 30.0, 180.0, 60, '{"reason": "stopped"}');""")
    database.commit()
    database.close()


def test_an_applications_database_is_imported_once(tmp_path, broker):
    application_database(tmp_path / "events.sqlite")

    assert import_database("telegram-bot", tmp_path / "events.sqlite", broker.environ) == (1, 0)
    assert import_database("telegram-bot", tmp_path / "events.sqlite", broker.environ) == (0, 1)

    [event] = broker.read()
    assert (event["app"], event["time"], event["utc_offset"], event["who"]) == (
        "telegram-bot", "2026-12-20T20:00:00.000Z", 60, "telegram:222")
    assert event["details"] == {"album": "Love Letters"}


def test_the_listening_history_becomes_the_trackers_events(tmp_path):
    history_database(tmp_path / "history.db")

    start, interrupt = from_database("listening-tracker", tmp_path / "history.db")

    assert (start["kind"], start["time"], start["utc_offset"], start["who"], start["via"]) == (
        "start", "2026-12-01T20:00:00.123Z", None, "mpd", "mpd")
    assert start["details"] == {"file": "A/1.flac", "musicbrainz_trackid": None, "listened": 0.0, "duration": 180.0}
    assert (interrupt["utc_offset"], interrupt["details"]["reason"]) == (60, "stopped")


def test_the_command_sets_up_and_imports(tmp_path, broker):
    history_database(tmp_path / "history.db")
    env = {**os.environ, **broker.environ}

    def run(*args):
        return subprocess.run([sys.executable, "-m", "oldaq.music.events", *args], env=env,
                              capture_output=True, text=True)

    assert run("setup").stdout == "the stream is there\n"
    assert run("import", "listening-tracker", str(tmp_path / "history.db")).stdout == (
        "listening-tracker: imported 2 events\n")
    assert [e["kind"] for e in broker.read("listening-tracker")] == ["start", "interrupt"]


def test_setup_waits_for_nats_to_answer(tmp_path):
    """The stream must be there before anything publishes: an event published
    to NATS without it is acknowledged and lost. On a first boot, NATS may
    still be starting when the setup runs."""
    import threading
    import time

    late = Broker(tmp_path / "nats")
    threading.Thread(target=lambda: (time.sleep(3), late.start()), daemon=True).start()
    try:
        made = subprocess.run([sys.executable, "-m", "oldaq.music.events", "setup", "--wait", "30"],
                              env={**os.environ, **late.environ}, capture_output=True, text=True, timeout=60)
        assert (made.returncode, made.stdout) == (0, "made the stream\n"), made.stderr
    finally:
        deadline = time.monotonic() + 10
        while not hasattr(late, "process") and time.monotonic() < deadline:
            time.sleep(0.1)
        late.stop()


def test_setup_gives_up_after_waiting(tmp_path):
    from oldaq.music.events.testing import free_port

    started = __import__("time").monotonic()
    failed = subprocess.run([sys.executable, "-m", "oldaq.music.events", "setup", "--wait", "2"],
                            env={**os.environ, "ROTATION_FM_NATS": f"nats://127.0.0.1:{free_port()}"},
                            capture_output=True, text=True, timeout=60)

    assert failed.returncode == 1 and "can't reach NATS" in failed.stderr
    assert __import__("time").monotonic() - started < 15
