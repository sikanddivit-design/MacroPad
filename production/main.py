"""
WASD Gaming Macropad - Seeed XIAO RP2040 + CircuitPython + KMK
--------------------------------------------------------------
4x MX (W/A/S/D, direct GPIO), EC11E encoder w/ push switch,
0.91" 128x32 SSD1306 OLED (I2C 0x3C), 4x SK6812 MINI-E under the keys.

Required on CIRCUITPY:
  /kmk/                              (KMK firmware folder)
  /lib/adafruit_displayio_ssd1306.mpy
  /lib/adafruit_display_text/        (folder)
  /lib/neopixel.mpy
"""

import board
import busio
import displayio
import terminalio

from kmk.kmk_keyboard import KMKKeyboard
from kmk.keys import KC, make_key
from kmk.scanners.keypad import KeysScanner
from kmk.modules.encoder import EncoderHandler
from kmk.extensions.rgb import RGB, AnimationModes

try:  # older KMK versions need this extension for KC.MUTE etc.
    from kmk.extensions.media_keys import MediaKeys
except ImportError:
    MediaKeys = None

from adafruit_display_text import label
import adafruit_displayio_ssd1306

try:  # CircuitPython 9+
    from i2cdisplaybus import I2CDisplayBus
except ImportError:  # CircuitPython 8.x
    I2CDisplayBus = displayio.I2CDisplay

# =============================================================================
#  PIN DEFINITIONS  -- edit these after verifying your KiCad netlist
# =============================================================================

# --- Switches (direct GPIO, no diodes). Order = keymap order: W, A, S, D ----
PIN_SW1_W = board.D0
PIN_SW2_A = board.D1
PIN_SW3_S = board.D2
PIN_SW4_D = board.D3
KEY_PINS = (PIN_SW1_W, PIN_SW2_A, PIN_SW3_S, PIN_SW4_D)

# --- Rotary encoder (EC11E) --------------------------------------------------
PIN_ENC_A = board.D8
PIN_ENC_B = board.D9
PIN_ENC_SW = board.D10
ENC_INVERT_DIRECTION = False   # True if clockwise goes to the previous profile
ENC_DIVISOR = 4                # pulses per detent: try 2 or 4 for EC11E

# --- OLED (SSD1306 128x32, I2C) ---------------------------------------------
PIN_OLED_SCL = board.D5
PIN_OLED_SDA = board.D4
OLED_ADDR = 0x3C
OLED_WIDTH = 128
OLED_HEIGHT = 32
OLED_ROTATION = 0              # set to 180 if the display is mounted upside down

# --- RGB (SK6812 MINI-E, GRB order) -----------------------------------------
PIN_LED_DATA = board.D6
NUM_LEDS = 4
LED_ORDER = (1, 0, 2)          # GRB. Use (0, 1, 2) if red/green look swapped

# =============================================================================
#  PROFILES
#  hue/sat/val are 0-255 (hue 128 = pure cyan). All stay in the ice-cyan/aqua
#  family so switching profiles is a subtle shift, not a colour change.
# =============================================================================
PROFILES = [
    {
        "name": "ROBLOX RIVALS",
        "line2": "WASD | Btn: MUTE",
        "btn": KC.MUTE,
        "hue": 128, "sat": 105, "val": 130,   # ice cyan
    },
    {
        "name": "GENERAL ROBLOX",
        "line2": "WASD | Btn: ESC menu",
        "btn": KC.ESC,
        "hue": 118, "sat": 120, "val": 130,   # leans aqua / seafoam
    },
    {
        "name": "FORTNITE",
        "line2": "WASD | Btn: MAP (M)",
        "btn": KC.M,
        "hue": 138, "sat": 100, "val": 130,   # leans sky / icy blue
    },
]

current = 0

# =============================================================================
#  KEYBOARD SETUP
# =============================================================================
keyboard = KMKKeyboard()

if MediaKeys is not None:
    keyboard.extensions.append(MediaKeys())

keyboard.matrix = KeysScanner(
    pins=KEY_PINS,
    value_when_pressed=False,   # switches wired to GND, internal pull-ups
    pull=True,
)

# --- RGB ---------------------------------------------------------------------
rgb = RGB(
    pixel_pin=PIN_LED_DATA,
    num_pixels=NUM_LEDS,
    rgb_order=LED_ORDER,
    hue_default=PROFILES[0]["hue"],
    sat_default=PROFILES[0]["sat"],
    val_default=PROFILES[0]["val"],
    val_limit=200,
    animation_mode=AnimationModes.STATIC,
    refresh_rate=30,
)
keyboard.extensions.append(rgb)

# =============================================================================
#  OLED
# =============================================================================
oled_ok = False
title_lbl = info_lbl = footer_lbl = None

try:
    displayio.release_displays()
    i2c = busio.I2C(scl=PIN_OLED_SCL, sda=PIN_OLED_SDA)
    bus = I2CDisplayBus(i2c, device_address=OLED_ADDR)
    display = adafruit_displayio_ssd1306.SSD1306(
        bus, width=OLED_WIDTH, height=OLED_HEIGHT, rotation=OLED_ROTATION
    )
    group = displayio.Group()
    title_lbl = label.Label(
        terminalio.FONT, text="", color=0xFFFFFF,
        anchor_point=(0.0, 0.5), anchored_position=(2, 5),
    )
    info_lbl = label.Label(
        terminalio.FONT, text="", color=0xFFFFFF,
        anchor_point=(0.0, 0.5), anchored_position=(2, 16),
    )
    footer_lbl = label.Label(
        terminalio.FONT, text="", color=0xFFFFFF,
        anchor_point=(0.0, 0.5), anchored_position=(2, 27),
    )
    group.append(title_lbl)
    group.append(info_lbl)
    group.append(footer_lbl)
    display.root_group = group   # CircuitPython 9+; use display.show(group) on 8.x
    oled_ok = True
except Exception as e:  # keyboard still works if the OLED is missing/miswired
    print("OLED init failed:", e)


def draw_oled():
    if not oled_ok:
        return
    p = PROFILES[current]
    title_lbl.text = "> " + p["name"]
    info_lbl.text = p["line2"]
    footer_lbl.text = "Profile {}/{}  spin=switch".format(current + 1, len(PROFILES))


# =============================================================================
#  PROFILE SWITCHING / ENCODER ACTIONS
# =============================================================================
def apply_profile():
    p = PROFILES[current]
    rgb.hue = p["hue"]
    rgb.sat = p["sat"]
    rgb.val = p["val"]
    rgb.animation_mode = AnimationModes.STATIC  # re-triggers the static fill
    draw_oled()


def _next_profile(key, keyboard, *args, **kwargs):
    global current
    current = (current + 1) % len(PROFILES)
    apply_profile()
    return keyboard


def _prev_profile(key, keyboard, *args, **kwargs):
    global current
    current = (current - 1) % len(PROFILES)
    apply_profile()
    return keyboard


def _quick_action(key, keyboard, *args, **kwargs):
    keyboard.tap_key(PROFILES[current]["btn"])
    return keyboard


make_key(names=("PROF_NEXT",), on_press=_next_profile)
make_key(names=("PROF_PREV",), on_press=_prev_profile)
make_key(names=("PROF_BTN",), on_press=_quick_action)

# --- Encoder -----------------------------------------------------------------
encoder_handler = EncoderHandler()
encoder_handler.divisor = ENC_DIVISOR
encoder_handler.pins = (
    (PIN_ENC_A, PIN_ENC_B, PIN_ENC_SW, ENC_INVERT_DIRECTION),
)
# (clockwise, counter-clockwise, push)
encoder_handler.map = [
    ((KC.PROF_NEXT, KC.PROF_PREV, KC.PROF_BTN),),
]
keyboard.modules.append(encoder_handler)

# =============================================================================
#  KEYMAP  (single layer; profiles only change LEDs/OLED/button action)
# =============================================================================
keyboard.keymap = [
    [KC.W, KC.A, KC.S, KC.D],
]

# =============================================================================
#  GO
# =============================================================================
draw_oled()

if __name__ == "__main__":
    keyboard.go()
