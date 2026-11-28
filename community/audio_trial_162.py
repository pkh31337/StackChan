"""Install or roll back the StackChan 1.6.2 audio trial using this unit's own backup."""
import argparse
import hashlib
import io
import json
import struct
import sys
import zlib
from pathlib import Path

import esptool


FLASH_SIZE = 0x1000000
PAGE = 0x1000
TABLE = 0x8000
OTA = 0xD000
SLOTS = (0x20000, 0x510000)
SLOT_SIZE = 0x4F0000
APP_SIZE = 0x39B550
TABLE_SHA = "70860a23158ec0a1a26d5670f5fac4e54657364f01013736e385647f14b87ade"
STOCK_SHA = "93ac225de85a05bb5c50a3a1adac8ddec4069e7f5edbfe7ca182eeb7da191a13"
TRIAL_SHA = "6393677dcd22405cc5d2e7bda96a18a8ffbc1f8096d63bc714f04b92b1fa724c"
EMPTY = b"\xff" * PAGE


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def make_trial(stock):
    require(sha(stock) == STOCK_SHA, "Selected application is not the supported stock 1.6.2 build.")
    image = bytearray(stock)
    # Offsets within this single verified ESP application, never flash addresses.
    edits = (
        (0x111ED0, b"\x1c"),                         # Wait for room in the decode queue
        (0x1130A6, bytes.fromhex("02 ec")),          # Prefer WebSocket
        (0x16C741, bytes.fromhex("0c 88 89 2a 99 3a")),  # Eight DMA descriptors
    )
    for offset, replacement in edits:
        for index, byte in enumerate(replacement, offset):
            image[-33] ^= image[index] ^ byte
            image[index] = byte
    image[-32:] = hashlib.sha256(image[:-32]).digest()
    require(sha(image) == TRIAL_SHA, "Generated trial failed its release SHA-256 check.")
    return bytes(image)


def sequence_crc(sequence):
    return zlib.crc32(struct.pack("<I", sequence), 0xffffffff)


def plan(dump):
    require(len(dump) == FLASH_SIZE and sha(dump[TABLE:TABLE + PAGE]) == TABLE_SHA,
            "Expected the official StackChan 16 MB partition layout.")
    pages = [dump[OTA:OTA + PAGE], dump[OTA + PAGE:OTA + 2 * PAGE]]
    valid = []
    for index, page in enumerate(pages):
        if page == EMPTY:
            continue
        seq, state, crc = struct.unpack_from("<I20xII", page)
        require(0 < seq < 0xfffffffd and crc == sequence_crc(seq),
                "Unrecognized OTA sequence. Use the official recovery instructions.")
        require(state in (2, 0xffffffff), "Complete stock startup first. OTA state is not stable.")
        valid.append((seq, index))
    require(len(valid) < 2 or valid[0][0] != valid[1][0], "Ambiguous OTA records.")
    if valid:
        seq, active_page = max(valid)
        stock_slot = (seq - 1) % 2
        new_seq, trial_page = seq + 1, 1 - active_page
    else:
        stock_slot, new_seq, trial_page = 0, 2, 1  # No factory app in this partition table.
    start = SLOTS[stock_slot]
    trial = make_trial(dump[start:start + APP_SIZE])
    record = bytearray(EMPTY)
    struct.pack_into("<I20xII", record, 0, new_seq, 0, sequence_crc(new_seq))
    return stock_slot, trial_page, bytes(record), trial


def matches(device, address, data):
    return device.flash_md5sum(address, len(data)) == hashlib.md5(data).hexdigest()


def write_checked(device, address, data):
    with io.BytesIO(data) as stream:
        stream.name = f"0x{address:x}.bin"
        opts = argparse.Namespace(addr_filename=[(address, stream)], compress=True, no_compress=False,
                                  no_stub=False, force=False, erase_all=False, encrypt=False,
                                  encrypt_files=None, ignore_flash_encryption_efuse_setting=False,
                                  flash_size="keep", flash_mode="keep", flash_freq="keep")
        esptool.write_flash(device, opts)
    require(matches(device, address, data), f"Readback failed at 0x{address:x}.")


def switch(device, dump, rollback):
    stock, page_index, trial_record, trial = plan(dump)
    old_start, new_start = SLOTS[stock], SLOTS[1 - stock]
    record_at = OTA + page_index * PAGE
    other_at = OTA + (1 - page_index) * PAGE
    require(matches(device, TABLE, dump[TABLE:TABLE + PAGE]) and
            matches(device, old_start, dump[old_start:old_start + APP_SIZE]) and
            matches(device, other_at, dump[other_at:other_at + PAGE]),
            "Layout, original app, or other OTA record changed since backup. Stop and inspect.")
    old_record = dump[record_at:record_at + PAGE]
    current = device.read_flash(record_at, PAGE)
    trial_present = matches(device, new_start, trial)
    if current != old_record:
        # The bootloader/app may advance just ota_state (NEW through ABORTED).
        known = (current[:24] == trial_record[:24] and current[28:] == trial_record[28:]
                 and struct.unpack_from("<I", current, 24)[0] in range(5))
        require(trial_present and known, "Unknown OTA selection. Stop and inspect.")
        if rollback:
            write_checked(device, record_at, old_record)
        else:
            require(struct.unpack_from("<I", current, 24)[0] <= 2,
                    "Trial boot was rejected. Roll back before another attempt.")
            print("Trial already selected.")
    elif not rollback:
        if not trial_present:
            require(matches(device, new_start, dump[new_start:new_start + SLOT_SIZE]),
                    "The inactive slot changed since backup. It has been left untouched.")
            write_checked(device, new_start, trial)
        write_checked(device, record_at, trial_record)
    if rollback:
        print(f"Original boot selection restored (stock ota_{stock}). The inactive slot is retained.")
    else:
        print(f"Trial selected in ota_{1 - stock}. Original stock app is in ota_{stock}.")


def run(args):
    require(esptool.__version__ == "4.13.0", "Install esptool==4.13.0.")
    image_file = args.folder / "device-flash.bin"
    manifest_file = args.folder / "backup.json"
    if args.action == "backup":
        require(not args.folder.exists(), "Use a new backup folder to preserve the existing backup.")
    else:
        manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
        dump = image_file.read_bytes()
        require(sha(dump) == manifest["sha256"], "Backup failed SHA-256 validation.")
        plan(dump)
    device = esptool.detect_chip(port=args.port, connect_attempts=3)
    try:
        require(device.CHIP_NAME == "ESP32-S3" and not device.secure_download_mode
                and not device.get_secure_boot_enabled() and not device.get_flash_encryption_enabled(),
                "Requires an unencrypted ESP32-S3 without secure boot or restricted download mode.")
        unit = bytes(device.read_mac()).hex()
        device = device.run_stub()
        require(esptool.detect_flash_size(device) == "16MB", "Expected a 16 MB device.")
        device.flash_set_parameters(FLASH_SIZE)
        device.change_baud(args.baud)
        if args.action == "backup":
            print("Reading and verifying 16 MiB. Keep USB connected.", flush=True)
            dump = device.read_flash(0, FLASH_SIZE)
            require(len(dump) == FLASH_SIZE and matches(device, 0, dump), "Full backup readback failed.")
            args.folder.mkdir(parents=True, exist_ok=False)
            with image_file.open("xb") as target:
                target.write(dump)
            with manifest_file.open("x", encoding="utf-8") as target:
                json.dump({"device": unit, "sha256": sha(dump)}, target)
            print("Backup saved. Checking trial eligibility.")
            stock, _, _, _ = plan(dump)
            print(f"Eligible. Stock 1.6.2 is in ota_{stock}.")
        else:
            require(unit == manifest["device"], "Backup belongs to another device.")
            switch(device, dump, args.action == "rollback")
    finally:
        try:
            device.hard_reset()
        finally:
            device._port.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["backup", "install", "rollback"])
    parser.add_argument("port", help="Windows COM port, e.g. COM7")
    parser.add_argument("folder", type=Path, help="private backup directory for this unit")
    parser.add_argument("--baud", type=int, default=460800, choices=[115200, 460800, 921600])
    try:
        run(parser.parse_args())
    except (ValueError, KeyError, OSError, esptool.FatalError) as exc:
        sys.exit(str(exc))
