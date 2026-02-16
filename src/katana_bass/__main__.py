"""CLI for the Katana Bass 110 MIDI controller."""

import argparse
import json
import sys

import rtmidi

from .midi import DeviceNotFoundError, KatanaError, find_katana_port, open_katana, send_messages
from .builder import build_preset_messages
from .reset import build_reset_messages


def cmd_connect_details(args):
    """Connect to the Katana and display device and port info."""
    try:
        midi_out = rtmidi.MidiOut()
        port_name = find_katana_port(midi_out)
        ports = midi_out.get_ports()
        port_index = ports.index(port_name)
        midi_out.open_port(port_index)
    except (KatanaError, DeviceNotFoundError) as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    print(f"Device: {port_name}")
    print(f"Port:   {port_index}")
    midi_out.close_port()


def cmd_ports(args):
    """List available MIDI output ports."""
    midi_out = rtmidi.MidiOut()
    ports = midi_out.get_ports()
    if not ports:
        print("No MIDI output ports found.")
        return
    for i, port in enumerate(ports):
        print(f"  {i}: {port}")


def cmd_reset(args):
    """Send factory reset to the amp."""
    try:
        midi_out = open_katana(port_name=args.port)
    except (KatanaError, DeviceNotFoundError) as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    messages = build_reset_messages()
    count = send_messages(midi_out, messages)
    print(f"Sent {count} reset messages.")
    midi_out.close_port()


def cmd_send(args):
    """Send a preset JSON file to the amp."""
    try:
        with open(args.file) as f:
            preset_data = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        print(f"Error reading preset: {e}", file=sys.stderr)
        sys.exit(1)

    try:
        midi_out = open_katana(port_name=args.port)
    except (KatanaError, DeviceNotFoundError) as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    messages = build_preset_messages(preset_data)
    count = send_messages(midi_out, messages)
    print(f"Sent {count} preset messages.")
    midi_out.close_port()


def main():
    parser = argparse.ArgumentParser(
        prog="katana-bass",
        description="Katana Bass 110 MIDI controller",
    )
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("connect_details", help="Connect to the Katana and show device/port info")

    sub.add_parser("ports", help="List available MIDI output ports")

    reset_p = sub.add_parser("reset", help="Send factory reset to the amp")
    reset_p.add_argument("--port", help="MIDI port name (auto-detect if omitted)")

    send_p = sub.add_parser("send", help="Send a preset JSON file to the amp")
    send_p.add_argument("file", help="Path to preset JSON file")
    send_p.add_argument("--port", help="MIDI port name (auto-detect if omitted)")

    args = parser.parse_args()

    if args.command is None:
        parser.print_help()
        sys.exit(1)

    dispatch = {
        "connect_details": cmd_connect_details,
        "ports": cmd_ports,
        "reset": cmd_reset,
        "send": cmd_send,
    }
    dispatch[args.command](args)


if __name__ == "__main__":
    main()
