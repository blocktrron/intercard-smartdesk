# InterCard SMART.DESK

The InterCard Smart.Desk terminal is a countertop terminal designed to
interact with MIFARE DESFire cards. It is often used as a payment terminal in cafeterias.

Internals are a Microchip PIC16F886 for the UI/keypad terminal and an
HID OMNIKEY Multi-ISO reader for the card interface. They share the same
serial bus.

OmniKey calls this the "Party-Line" protocol.

## Protocol

| Field | Length | Value / Description |
|-------|--------|----------------------|
| **STX** | 1 byte | `0x02` — Start of Transmission; marks the beginning of the packet |
| **Station ID** | 1 byte | Address of the receiver or sender (`0x01` to `0xFE` for the reader; commonly defaults to `0x01`) |
| **Length** | 1 byte | Number of bytes in the following data field |
| **Data** | Variable | The command itself (for example, `0x78` / `'x'` for reset), plus any parameters |
| **BCC** | 1 byte | Block Check Character (checksum): bitwise XOR of the Station ID, Length, and all Data bytes |
| **ETX** | 1 byte | `0x03` — End of Transmission; marks the end of the packet |

## Hardware
### PIC16F886

This chip drives the screen and a (very annoying) piezo buzzer.

#### Commands

| Cmd | ASCII | Meaning | Payload | Reply |
|-----|-------|---------|---------|-------|
| `0x61` | `a` | silent poll / ping | — | `06` (ACK) |
| `0x62` | `b` | set RGB backlight | 1 byte colour index | — |
| `0x64` | `d` | write LCD | `0x01`, up to 8 ASCII chars, `0x00` | `06` |
| `0x70` | `p` | buzzer | duration byte(s) — longer value = longer beep | varies |


##### Write Display

```
  02 63 LEN 64 01 <up to 8 ASCII bytes> 00 BCC 03
```

Pad with spaces to clear leftover characters.
The display will not automatically clear unused character positions.

##### Set Backlight

```
  02 63 LEN 62 01 <colour byte> BCC 03
```

| value | colour |
|------:|--------|
| `0x00` | red |
| `0x01` | green |
| `0x02` | blue |
| `0x03` | yellow |
| `0x04` | off |


##### Buzzer

```
  02 63 LEN 70 <duration byte(s)> BCC 03
```

The buzzer is driven by the PIC's CCP module.

### Boot banner / operating mode (EEPROM)

The marquee shown on boot (`smart.DESK`, `smart.ASSIGN`, …) is selected
from a byte in the PIC's data EEPROM at `0x10`.

| EEPROM `[0x10]` | Boot banner |
|-----------------|-------------|
| `0x0B` | identity line (`PIC 16F886 smart.DESK V1.4`) |
| `0x0C` | (blank) |
| `0x0D` | `smart.EDIT` |
| `0x0E` | `smart.ASSIGN` |
| `0x0F` | `smart.ASTA` |
| `0x10` | `smart.BOOK` |
| `...`  | `smart.DESK` |

This can be set by cycling thru using the physical button on the underside
of the device at bootup. It can be clicked thru a hole in the casing.

#### SPI Handler

The Firmware has a SPI interface handler but no SPI device attached?

### HID OMNIKEY Multi-ISO reader

The HID OMNIKEY Multi-ISO reader handles communication with the DESFire card
and the inserted MIFARE SAM. It is responsible for all NFC/RFID interactions.

The Microchip PIC16F886 does not talk to the OMNIKEY reader, as the serial
bus is used exclusively by the host PC to communicate with each device individually.

### SAM

The MIFARE SAM (Secure Access Module) is inserted into the HID OMNIKEY reader
and handles secure cryptographic operations. It requires AES-128 host authentication
before it will use its card keys.

Failed authentication attempts increment an error counter that can permanently lock the SAM.
Only read-only queries such as `GetVersion`, `GetKeyEntry`, and `GetKUCEntry` are safe
without host authentication.
