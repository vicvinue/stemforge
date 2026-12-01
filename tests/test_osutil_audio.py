"""Vigilancia de los dispositivos de audio (el mezclador rehace su audio cuando cambian)."""
import sys
import threading

import pytest

from stemforge import osutil


@pytest.mark.skipif(sys.platform != "darwin", reason="CoreAudio solo existe en macOS")
def test_audio_devices_state_reads_coreaudio():
    state = osutil.audio_devices_state()
    assert state is not None
    ids, default_out = state
    assert isinstance(ids, tuple) and all(isinstance(i, int) for i in ids)
    assert default_out == 0 or default_out in ids


def test_audio_devices_state_is_none_elsewhere(monkeypatch):
    monkeypatch.setattr(osutil.sys, "platform", "win32")
    assert osutil.audio_devices_state() is None


def test_watch_audio_devices_reports_changes(monkeypatch):
    states = iter([((1, 2), 2), ((1, 2), 2), ((1, 2, 3), 2), None, ((1, 3), 3)])
    calls, done = [], threading.Event()

    def fake_state():
        try:
            return next(states)
        except StopIteration:
            done.set()
            raise SystemExit  # termina el bucle del hilo

    monkeypatch.setattr(osutil, "audio_devices_state", fake_state)
    monkeypatch.setattr("time.sleep", lambda s: None)
    t = threading.Thread(target=lambda: _run(calls), daemon=True)
    t.start(); t.join(2)
    assert calls == [False, True]   # apareció un micrófono (misma salida) y luego cambió la salida


def _run(calls):
    try:
        osutil.watch_audio_devices(calls.append)
    except SystemExit:
        pass


def test_watch_audio_devices_without_coreaudio_returns(monkeypatch):
    monkeypatch.setattr(osutil, "audio_devices_state", lambda: None)
    osutil.watch_audio_devices(lambda changed: None)   # no hay nada que vigilar: vuelve enseguida
