"""Per-device preset schema generators, keyed by `device.json` `id`.

To add a device (plan 0002a: Katana), write `schemagen/<device>.py` with a
`generate(device_dir, device) -> dict` function and register it here.
"""
from . import podexpress

GENERATORS = {
    "line6.podexpress.bass": podexpress.generate,
}
