"""BLE UART bridge. A classic-only Bluetooth serial module cannot notify Bleak."""

import asyncio
import logging

from bleak import BleakClient, BleakScanner

from .protocol import LineDecoder

DEVICE_NAME = "HC-05"
SERVICE_UUID = "0000ffe0-0000-1000-8000-00805f9b34fb"
CHAR_UUID = "0000ffe1-0000-1000-8000-00805f9b34fb"


class BLESource:
    def __init__(self, mode="single", decoder_factory=None, name=DEVICE_NAME):
        self.mode = mode
        self.name = name
        self.decoder_factory = decoder_factory or (lambda: LineDecoder(self.mode))

    async def run(self, emit, status):
        while True:
            try:
                status(f"BLE: scanning for {self.name}")
                devices = await BleakScanner.discover(timeout=5)
                matches = [d for d in devices if d.name and self.name in d.name]
                if not matches:
                    status("BLE: device not found · retrying")
                elif len(matches) > 1:
                    status("BLE: multiple matches · isolate one device")
                else:
                    device = matches[0]
                    status(f"BLE: {self.name} found · connecting")
                    # A reconnect must never join a partial line from an earlier link.
                    decoder = self.decoder_factory()
                    async with BleakClient(device) as client:

                        def receive(sender, data, decoder=decoder):
                            for sample in decoder.feed(data):
                                emit(sample)

                        await client.start_notify(CHAR_UUID, receive)
                        status("BLE: connected")
                        while client.is_connected:
                            await asyncio.sleep(0.2)
                    status("BLE: disconnected · retrying")
            except asyncio.CancelledError:
                raise
            except Exception:
                logging.getLogger(__name__).exception("BLE acquisition failed")
                status("BLE: connection error · retrying (see log)")
            await asyncio.sleep(3)
