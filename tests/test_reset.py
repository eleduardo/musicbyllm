"""Tests for the factory-reset SysEx sequence."""

from katana_bass.protocol import SYSEX_HEADER, SYSEX_END, roland_checksum
from katana_bass.reset import build_reset_messages


def test_reset_messages_are_valid_sysex():
    """Every reset message must be a well-formed Roland DT1 SysEx."""
    msgs = build_reset_messages()
    assert len(msgs) > 0

    for i, msg in enumerate(msgs):
        # Starts with Roland SysEx header (DT1 command 0x12)
        assert msg[:9] == SYSEX_HEADER, f"msg {i}: bad header"
        # Ends with 0xF7
        assert msg[-1] == SYSEX_END, f"msg {i}: missing F7 terminator"
        # All bytes between header and checksum+F7 are 7-bit (< 0x80)
        payload = msg[9:-2]
        for j, b in enumerate(payload):
            assert b < 0x80, f"msg {i} byte {j}: 0x{b:02X} >= 0x80"


def test_reset_messages_checksums():
    """Each message must have a correct Roland checksum."""
    msgs = build_reset_messages()

    for i, msg in enumerate(msgs):
        addr_and_data = list(msg[9:-2])  # between header and checksum+F7
        expected = roland_checksum(addr_and_data)
        actual = msg[-2]
        assert actual == expected, (
            f"msg {i}: checksum 0x{actual:02X} != expected 0x{expected:02X}"
        )


def test_reset_message_count():
    """Verify the expected number of reset messages."""
    msgs = build_reset_messages()
    # 39 parameter blocks extracted from the capture
    assert len(msgs) == 39


def test_first_message_is_panel_mode():
    """First message should set panel mode selector (7F 01 00 03 = 00)."""
    msgs = build_reset_messages()
    first = msgs[0]
    # Address bytes: 7F 01 00 03, data: 00
    assert list(first[9:13]) == [0x7F, 0x01, 0x00, 0x03]
    assert first[13] == 0x00


def test_reset_messages_are_bytes():
    """All messages should be bytes objects."""
    for msg in build_reset_messages():
        assert isinstance(msg, bytes)
