"""Pedalboard daemon: wires GPIO, backend poller, state machine, MIDI, and display.

Run with: katana-pedalboard --backend http://192.168.1.100:8000

Requires the pedalboard extras: pip install -e ".[pedalboard]"
On Raspberry Pi also: pip install RPi.GPIO
"""

from __future__ import annotations

import argparse
import logging
import queue
import sys
import threading
import time
from pathlib import Path
from typing import Optional

from katana_bass.midi import KatanaError, open_katana, send_messages
from katana_bass.builder import build_preset_messages
from katana_bass.pedalboard.backend import BackendPoller, SongResponse
from katana_bass.pedalboard.state import (
    ActionType, ButtonEvent, PedalboardState, on_amp_status,
    on_backend_status, on_button, on_song_changed,
)
from katana_bass.pedalboard.storage import PresetEntry, PresetStore

logger = logging.getLogger(__name__)

BACKEND_POLL_INTERVAL = 5.0   # seconds between backend polls
AMP_RETRY_INTERVAL = 10.0     # seconds between Katana reconnect attempts


def _apply_slot(midi_out, store: PresetStore, state: PedalboardState) -> None:
    """Send SysEx for the current slot to the amp, if the slot is occupied."""
    entry = store.get(state.current_slot)
    if entry is None:
        logger.debug("Slot %s is empty — skipping amp update", state.current_slot.to_key())
        return
    try:
        msgs = build_preset_messages(entry.preset)
        send_messages(midi_out, msgs)
    except Exception:
        logger.warning("Failed to send preset to amp", exc_info=True)


def _backend_poll_loop(
    poller: BackendPoller,
    event_queue: queue.Queue,
    stop_event: threading.Event,
) -> None:
    """Thread: poll backend every BACKEND_POLL_INTERVAL seconds, emit song changes."""
    while not stop_event.is_set():
        result = poller.fetch()
        if result is not None and poller.has_changed(result):
            event_queue.put(("song_changed", result))
            poller.acknowledge(result.song_name)
        stop_event.wait(BACKEND_POLL_INTERVAL)


def run(backend_url: str, store_path: Path) -> None:
    """Main daemon loop. Blocks until interrupted with Ctrl-C."""
    store = PresetStore(store_path)
    state = PedalboardState.initial()

    button_q: queue.Queue = queue.Queue()
    event_q: queue.Queue = queue.Queue()

    # Import display here — fails fast if luma.oled is not installed
    try:
        from katana_bass.pedalboard.display import OLEDDisplay
    except ImportError:
        logger.error(
            "luma.oled is required for the display. "
            "Install with: pip install -e '.[pedalboard]'"
        )
        sys.exit(1)

    # Import GPIO here — only available on Raspberry Pi
    try:
        from katana_bass.pedalboard.gpio import ButtonHandler
    except ImportError:
        logger.error(
            "RPi.GPIO is required for GPIO buttons. "
            "Install with: pip install RPi.GPIO"
        )
        sys.exit(1)

    gpio_handler = ButtonHandler(button_q)
    gpio_handler.setup()

    display = OLEDDisplay()
    display.update(state, store.get(state.current_slot))

    # Backend poller thread (runs always; only emits events when in LISTEN mode)
    poller = BackendPoller(backend_url)
    stop_event = threading.Event()
    poll_thread = threading.Thread(
        target=_backend_poll_loop, args=(poller, event_q, stop_event), daemon=True
    )
    poll_thread.start()

    # Try to connect to Katana
    midi_out: Optional[object] = None
    _last_preset: Optional[object] = None  # last preset received from backend

    def _try_connect_amp():
        nonlocal midi_out, state
        try:
            midi_out = open_katana()
            state = on_amp_status(state, connected=True)
            logger.info("Katana connected")
        except KatanaError:
            midi_out = None
            state = on_amp_status(state, connected=False)
            logger.warning("Katana not found — will retry in %ds", AMP_RETRY_INTERVAL)

    _try_connect_amp()
    display.update(state, store.get(state.current_slot))

    last_amp_retry = time.monotonic()

    try:
        while True:
            # --- Process button events ---
            while not button_q.empty():
                btn_event: ButtonEvent = button_q.get_nowait()
                new_state, actions = on_button(state, btn_event)
                state = new_state

                for action in actions:
                    if action.type == ActionType.APPLY_SLOT and midi_out:
                        _apply_slot(midi_out, store, state)
                    elif action.type == ActionType.SAVE_BACKEND_SONG:
                        if state.backend_song_name and _last_preset is not None:
                            entry = PresetEntry(state.backend_song_name, _last_preset)
                            store.set(action.slot, entry)
                            store.save()
                            logger.info(
                                "Saved '%s' to %s",
                                state.backend_song_name,
                                action.slot.to_key(),
                            )

                display.update(state, store.get(state.current_slot))

            # --- Process backend events ---
            while not event_q.empty():
                kind, payload = event_q.get_nowait()
                if kind == "song_changed" and state.mode.value == "LISTEN":
                    result: SongResponse = payload
                    state = on_song_changed(state, result.song_name)
                    state = on_backend_status(state, online=True)
                    if result.preset and midi_out:
                        try:
                            msgs = build_preset_messages(result.preset)
                            send_messages(midi_out, msgs)
                            _last_preset = result.preset
                        except Exception:
                            logger.warning("Failed to apply backend preset", exc_info=True)
                    display.update(state, store.get(state.current_slot))

            # --- Retry amp connection if disconnected ---
            if not state.amp_connected:
                if time.monotonic() - last_amp_retry >= AMP_RETRY_INTERVAL:
                    last_amp_retry = time.monotonic()
                    _try_connect_amp()
                    display.update(state, store.get(state.current_slot))

            time.sleep(0.05)  # 50ms main loop tick

    except KeyboardInterrupt:
        logger.info("Shutting down pedalboard daemon.")
    finally:
        stop_event.set()
        gpio_handler.cleanup()
        if midi_out:
            midi_out.close_port()


def main() -> None:
    """CLI entry point for katana-pedalboard."""
    parser = argparse.ArgumentParser(
        prog="katana-pedalboard",
        description=(
            "Pedalboard daemon for the Katana Bass 110. "
            "Run on a Raspberry Pi Zero 2W connected to the amp via USB."
        ),
    )
    parser.add_argument(
        "--backend",
        default="http://localhost:8000",
        metavar="URL",
        help="Backend server base URL (default: http://localhost:8000)",
    )
    parser.add_argument(
        "--store",
        default=str(Path.home() / ".katana" / "presets.json"),
        metavar="PATH",
        help="Path to preset store JSON (default: ~/.katana/presets.json)",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    Path(args.store).parent.mkdir(parents=True, exist_ok=True)
    run(backend_url=args.backend, store_path=Path(args.store))


if __name__ == "__main__":
    main()
