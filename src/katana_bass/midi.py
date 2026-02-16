"""USB MIDI transport layer for the Katana Bass 110."""

import time

import rtmidi


class KatanaError(Exception):
    """Base exception for Katana MIDI errors."""


class DeviceNotFoundError(KatanaError):
    """Raised when no Katana device is found on any MIDI port."""


def find_katana_port(midi_out=None):
    """Scan MIDI output ports for a Katana device.

    Returns the first port name containing "KATANA" (case-insensitive).

    Args:
        midi_out: Optional rtmidi.MidiOut instance (created if not provided).

    Returns:
        The matching port name.

    Raises:
        DeviceNotFoundError: If no matching port is found.
    """
    if midi_out is None:
        midi_out = rtmidi.MidiOut()

    ports = midi_out.get_ports()
    for port in ports:
        if "katana" in port.lower():
            return port

    raise DeviceNotFoundError(
        "No Katana device found. Available ports: "
        + (", ".join(ports) if ports else "(none)")
    )


def open_katana(port_name=None):
    """Open a MIDI connection to the Katana Bass.

    Args:
        port_name: Explicit port name. If None, auto-detects via find_katana_port.

    Returns:
        An open rtmidi.MidiOut instance.

    Raises:
        DeviceNotFoundError: If auto-detect finds no Katana.
        KatanaError: If the port cannot be opened.
    """
    midi_out = rtmidi.MidiOut()

    if port_name is None:
        port_name = find_katana_port(midi_out)

    ports = midi_out.get_ports()
    try:
        port_index = ports.index(port_name)
    except ValueError:
        raise KatanaError(f"Port not found: {port_name!r}")

    midi_out.open_port(port_index)
    return midi_out


def send_messages(midi_out, messages, delay=0.02):
    """Send a sequence of SysEx messages to the amp.

    Args:
        midi_out: An open rtmidi.MidiOut instance.
        messages: Iterable of bytes objects (SysEx messages).
        delay: Seconds to wait between messages (default 20ms).

    Returns:
        Number of messages sent.
    """
    count = 0
    for msg in messages:
        midi_out.send_message(list(msg))
        count += 1
        if delay > 0:
            time.sleep(delay)
    return count
