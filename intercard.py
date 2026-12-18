#!/usr/bin/env python3

import argparse
import os
import sys
import time

import serial

STX = 0x02
ETX = 0x03
PIC_STATION = 0x63
MASTER_STATION = 0x00
BAUD = 115200

DISPLAY_WIDTH = 8
DISPLAY_CMD = 0x64
COLOR_CMD = 0x62
BUZZER_CMD = 0x70
POLL_CMD = 0x61

COLORS = {"red": 0x00, "green": 0x01, "blue": 0x02, "yellow": 0x03, "off": 0x04}


def build_frame(payload, station=PIC_STATION):
    header = bytes([station, len(payload)]) + bytes(payload)
    bcc = 0
    for byte in header:
        bcc ^= byte
    return bytes([STX]) + header + bytes([bcc, ETX])


def reply_payload(raw):
    if len(raw) >= 6 and raw[0] == STX and raw[1] == MASTER_STATION:
        length = raw[2]
        return raw[3:3 + length]
    return b""


def transact(device, payload, wait):
    with serial.Serial(device, BAUD, timeout=0.2) as port:
        port.reset_input_buffer()
        port.write(build_frame(payload))
        port.flush()
        time.sleep(wait)
        return port.read(256)


def show_result(raw):
    if not raw:
        print("no reply")
        return
    payload = reply_payload(raw)
    hexed = " ".join(f"{b:02X}" for b in raw)
    if payload == b"\x06":
        print(f"ACK   ({hexed})")
    else:
        print(f"reply {hexed}")


def parse_byte(text):
    text = text.strip()
    try:
        if text.lower().startswith("0x"):
            value = int(text, 16)
        elif text.isdigit():
            value = int(text, 10)
        elif len(text) == 1:
            value = ord(text)
        else:
            raise ValueError
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a byte: {text!r}")
    if not 0 <= value <= 0xFF:
        raise argparse.ArgumentTypeError(f"byte out of range: {text!r}")
    return value


def cmd_poll(args):
    return [POLL_CMD]


def cmd_display(args):
    text = " ".join(args.text)
    data = text.encode("latin-1", "replace")[:DISPLAY_WIDTH]
    if not args.no_pad:
        data = data.ljust(DISPLAY_WIDTH)
    return [DISPLAY_CMD, 0x01] + list(data) + [0x00]


def cmd_color(args):
    name = args.color.lower()
    if name in COLORS:
        return [COLOR_CMD, COLORS[name]]
    try:
        return [COLOR_CMD, parse_byte(args.color)]
    except argparse.ArgumentTypeError:
        sys.exit(f"unknown colour {args.color!r}; use {', '.join(COLORS)} or a byte like 0x03")


def cmd_buzzer(args):
    return [BUZZER_CMD] + args.duration


def cmd_raw(args):
    return [args.command] + args.bytes


def build_parser():
    parser = argparse.ArgumentParser(description="Control the Intercard smart.DESK PIC terminal.")
    parser.add_argument("--device", help="serial port; defaults to $INTERCARD_TTY")
    parser.add_argument("--wait", type=float, default=0.3, help="seconds to wait for a reply")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("poll", help="ping the terminal (expects ACK)").set_defaults(func=cmd_poll)

    p = sub.add_parser("display", help="write up to 8 characters to the LCD")
    p.add_argument("text", nargs="+")
    p.add_argument("--no-pad", action="store_true", help="do not pad with spaces to 8 chars")
    p.set_defaults(func=cmd_display)

    p = sub.add_parser("color", help=f"set backlight: {', '.join(COLORS)} or a byte")
    p.add_argument("color")
    p.set_defaults(func=cmd_color)

    p = sub.add_parser("buzzer", help="beep; optional duration byte(s)")
    p.add_argument("duration", nargs="*", type=parse_byte)
    p.set_defaults(func=cmd_buzzer)

    p = sub.add_parser("raw", help="send an arbitrary command byte and payload")
    p.add_argument("command", type=parse_byte)
    p.add_argument("bytes", nargs="*", type=parse_byte)
    p.set_defaults(func=cmd_raw)

    return parser


def main():
    args = build_parser().parse_args()

    device = args.device or os.environ.get("INTERCARD_TTY")
    if not device:
        sys.exit("No serial port: pass --device or set INTERCARD_TTY")

    payload = args.func(args)
    try:
        raw = transact(device, payload, args.wait)
    except serial.SerialException as exc:
        sys.exit(f"serial error: {exc}")
    show_result(raw)


if __name__ == "__main__":
    main()
