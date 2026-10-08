import asyncio
import logging
from bleak import BleakScanner, BleakClient
from .protocol import LineDecoder

DEVICE_NAME = "HC-05"
SERVICE_UUID = "0000ffe0-0000-1000-8000-00805f9b34fb"
CHAR_UUID = "0000ffe1-0000-1000-8000-00805f9b34fb"

class BLESource:
    def __init__(self, mode="single", decoder_factory=None):
        self.mode = mode
        self.decoder_factory = decoder_factory or (lambda: LineDecoder(self.mode))

    async def run(self, emit, status):
        while True:
            try:
                status("BLE: scanning for HC-05")
                devices = await BleakScanner.discover(timeout=5)
                device = next((d for d in devices if d.name and DEVICE_NAME in d.name), None)
                if device is None:
                    status("BLE: device not found; retrying")
                else:
                    status("BLE: HC-05 found; connecting")
                    decoder = self.decoder_factory()
                    async with BleakClient(device) as client:
                        def receive(sender, data):
                            for sample in decoder.feed(data):
                                emit(sample)
                        await client.start_notify(CHAR_UUID, receive)
                        status("BLE: connected")
                        while client.is_connected:
                            await asyncio.sleep(.2)
                    status("BLE: disconnected; retrying")
            except asyncio.CancelledError:
                raise
            except Exception:
                logging.getLogger(__name__).exception("BLE acquisition failed")
                status("BLE: connection error; retrying (see log)")
            await asyncio.sleep(3)
