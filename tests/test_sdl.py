import ctypes.util
import os
import subprocess
import sys
import unittest

from roms_dashboard.ui import input_map


class InputMapTests(unittest.TestCase):
    def test_keyboard_actions(self):
        # Literal SDL keycodes, not the module constants: SDLK_UP and
        # SDLK_DOWN were wrong (End and PageDown) before the settings window.
        self.assertEqual(input_map.key_to_action(1073741904), "left")
        self.assertEqual(input_map.key_to_action(1073741903), "right")
        self.assertEqual(input_map.key_to_action(1073741906), "up")
        self.assertEqual(input_map.key_to_action(1073741905), "down")
        self.assertEqual(input_map.key_to_action(1073741899), "prev_view")  # PageUp
        self.assertEqual(input_map.key_to_action(1073741902), "next_view")  # PageDown
        self.assertEqual(input_map.key_to_action(13), "accept")  # Return
        self.assertEqual(input_map.key_to_action(32), "accept")  # Space
        self.assertEqual(input_map.key_to_action(8), "back")  # Backspace
        self.assertEqual(input_map.key_to_action(27), "quit")  # Escape
        self.assertEqual(input_map.key_to_action(ord("q")), "quit")
        for sym in (ord("x"), ord("y"), ord("z"), 1073741901):  # X, Y, Z, End
            self.assertIsNone(input_map.key_to_action(sym), sym)

    def test_keyboard_constants(self):
        self.assertEqual(input_map.SDLK_BACKSPACE, 8)
        self.assertEqual(input_map.SDLK_RETURN, 13)
        self.assertEqual(input_map.SDLK_ESCAPE, 27)
        self.assertEqual(input_map.SDLK_SPACE, 32)
        self.assertEqual(input_map.SDLK_PAGEUP, 1073741899)
        self.assertEqual(input_map.SDLK_PAGEDOWN, 1073741902)
        self.assertEqual(input_map.SDLK_LEFT, 1073741904)
        self.assertEqual(input_map.SDLK_RIGHT, 1073741903)
        self.assertEqual(input_map.SDLK_UP, 1073741906)
        self.assertEqual(input_map.SDLK_DOWN, 1073741905)

    def test_controller_buttons(self):
        # KNULLI names the face buttons by direction: the printed A is the
        # EAST button, which SDL reports as B (button 1); printed B is SOUTH =
        # SDL A (button 0). X (2) and Y (3) stay unbound.
        self.assertEqual(input_map.controller_button_to_action(0), "back")
        self.assertEqual(input_map.controller_button_to_action(1), "accept")
        self.assertIsNone(input_map.controller_button_to_action(2))
        self.assertIsNone(input_map.controller_button_to_action(3))
        self.assertEqual(input_map.controller_button_to_action(4), "quit")  # Select
        self.assertEqual(input_map.controller_button_to_action(6), "quit")  # Start
        self.assertEqual(input_map.controller_button_to_action(9), "prev_view")  # L1
        self.assertEqual(input_map.controller_button_to_action(10), "next_view")  # R1
        self.assertEqual(input_map.controller_button_to_action(11), "up")
        self.assertEqual(input_map.controller_button_to_action(12), "down")
        self.assertEqual(input_map.controller_button_to_action(13), "left")
        self.assertEqual(input_map.controller_button_to_action(14), "right")
        self.assertIsNone(input_map.controller_button_to_action(15))

    def test_controller_axes(self):
        self.assertEqual(input_map.controller_axis_to_action(0, -20000), "left")
        self.assertEqual(input_map.controller_axis_to_action(0, 20000), "right")
        self.assertEqual(input_map.controller_axis_to_action(1, -20000), "up")
        self.assertEqual(input_map.controller_axis_to_action(1, 20000), "down")
        self.assertIsNone(input_map.controller_axis_to_action(1, 5000))
        self.assertIsNone(input_map.controller_axis_to_action(2, 20000))  # right stick
        self.assertIsNone(input_map.controller_axis_to_action(4, 20000))  # trigger

    def test_raw_joystick_fallback_buttons(self):
        # Generic raw joystick following the SDL controller button order:
        # SDL A (0) is the printed B, SDL B (1) is the printed A.
        self.assertEqual(input_map.joystick_button_to_action(0), "back")
        self.assertEqual(input_map.joystick_button_to_action(1), "accept")
        self.assertIsNone(input_map.joystick_button_to_action(2))
        self.assertIsNone(input_map.joystick_button_to_action(3))
        self.assertEqual(input_map.joystick_button_to_action(4), "quit")  # Select
        self.assertEqual(input_map.joystick_button_to_action(6), "quit")  # Start
        self.assertIsNone(input_map.joystick_button_to_action(7))
        self.assertEqual(input_map.joystick_button_to_action(9), "prev_view")  # L1
        self.assertEqual(input_map.joystick_button_to_action(10), "next_view")  # R1
        self.assertEqual(input_map.joystick_button_to_action(11), "up")
        self.assertEqual(input_map.joystick_button_to_action(12), "down")
        self.assertEqual(input_map.joystick_button_to_action(13), "left")
        self.assertEqual(input_map.joystick_button_to_action(14), "right")
        self.assertIsNone(input_map.joystick_button_to_action(99))
        self.assertEqual(
            input_map.joystick_profile_for_name("Anbernic RG40XX-H Controller"),
            "anbernic",
        )
        self.assertEqual(
            input_map.joystick_profile_for_name("Xbox Wireless Controller"), "generic"
        )

    def test_anbernic_raw_buttons(self):
        # Raw ids from es_input.cfg ("Anbernic RG40XX-H Controller") and measured
        # on the console: printed A = 3, B = 4, X = 6, Y = 5, L1 = 7, R1 = 8,
        # Select = 9, Start = 10, Function = 11, L3 = 12, L2 = 13, R2 = 14,
        # R3 = 15. X and Y (6, 5) stay unbound.
        expected = {
            3: "accept",
            4: "back",
            7: "prev_view",
            8: "next_view",
            9: "quit",
            10: "quit",
        }
        for button in range(17):
            self.assertEqual(
                input_map.joystick_button_to_action(button, "anbernic"),
                expected.get(button),
                f"raw button {button}",
            )

    def test_anbernic_controls_cover_navigation_and_exit(self):
        actions = {
            input_map.joystick_button_to_action(button, "anbernic")
            for button in range(17)
        }
        actions |= {input_map.hat_to_action(value) for value in (1, 2, 4, 8)}
        actions |= {
            input_map.axis_to_action(axis, value)
            for axis in (0, 1, 6, 7)
            for value in (-20000, 20000)
        }
        actions.discard(None)
        self.assertEqual(
            actions,
            {
                "left",
                "right",
                "up",
                "down",
                "quit",
                "prev_view",
                "next_view",
                "accept",
                "back",
            },
        )

    def test_hat_and_axis_actions(self):
        self.assertEqual(input_map.hat_to_action(1), "up")
        self.assertEqual(input_map.hat_to_action(4), "down")
        self.assertEqual(input_map.hat_to_action(8), "left")
        self.assertEqual(input_map.hat_to_action(2), "right")
        self.assertIsNone(input_map.hat_to_action(0))
        self.assertEqual(input_map.axis_to_action(0, -20000), "left")
        self.assertEqual(input_map.axis_to_action(0, 20000), "right")
        self.assertEqual(input_map.axis_to_action(1, -20000), "up")
        self.assertEqual(input_map.axis_to_action(1, 20000), "down")
        self.assertEqual(input_map.axis_to_action(6, 20000), "right")
        self.assertEqual(input_map.axis_to_action(7, -20000), "up")
        self.assertIsNone(input_map.axis_to_action(0, 5000))
        self.assertIsNone(input_map.axis_to_action(2, 20000))


class SdlEventConstantsTests(unittest.TestCase):
    def test_event_type_values_match_sdl_events_h(self):
        # Values from SDL2's SDL_events.h. A wrong value silently disables an
        # entire event stream (0x650 is CONTROLLERAXISMOTION, not 0x654).
        from roms_dashboard.ui import sdl

        self.assertEqual(sdl.SDL_QUIT, 0x100)
        self.assertEqual(sdl.SDL_KEYDOWN, 0x300)
        self.assertEqual(sdl.SDL_JOYAXISMOTION, 0x600)
        self.assertEqual(sdl.SDL_JOYHATMOTION, 0x602)
        self.assertEqual(sdl.SDL_JOYBUTTONDOWN, 0x603)
        self.assertEqual(sdl.SDL_JOYBUTTONUP, 0x604)
        self.assertEqual(sdl.SDL_JOYDEVICEADDED, 0x605)
        self.assertEqual(sdl.SDL_CONTROLLERAXISMOTION, 0x650)
        self.assertEqual(sdl.SDL_CONTROLLERBUTTONDOWN, 0x651)
        self.assertEqual(sdl.SDL_CONTROLLERBUTTONUP, 0x652)
        self.assertEqual(sdl.SDL_CONTROLLERDEVICEADDED, 0x653)


@unittest.skipUnless(
    ctypes.util.find_library("SDL2") or ctypes.util.find_library("SDL2-2.0"),
    "libSDL2 not available",
)
class SdlKeyNameTests(unittest.TestCase):
    def test_constants_match_libsdl2_key_names(self):
        import ctypes

        name = ctypes.util.find_library("SDL2") or ctypes.util.find_library("SDL2-2.0")
        lib = ctypes.CDLL(name)
        lib.SDL_GetKeyName.argtypes = [ctypes.c_int]
        lib.SDL_GetKeyName.restype = ctypes.c_char_p
        expected = {
            input_map.SDLK_BACKSPACE: "Backspace",
            input_map.SDLK_RETURN: "Return",
            input_map.SDLK_ESCAPE: "Escape",
            input_map.SDLK_SPACE: "Space",
            input_map.SDLK_PAGEUP: "PageUp",
            input_map.SDLK_PAGEDOWN: "PageDown",
            input_map.SDLK_LEFT: "Left",
            input_map.SDLK_RIGHT: "Right",
            input_map.SDLK_UP: "Up",
            input_map.SDLK_DOWN: "Down",
        }
        for sym, key_name in expected.items():
            actual = (lib.SDL_GetKeyName(sym) or b"").decode()
            self.assertEqual(actual, key_name, sym)


@unittest.skipUnless(
    ctypes.util.find_library("SDL2") or ctypes.util.find_library("SDL2-2.0"),
    "libSDL2 not available",
)
class SdlDummySmokeTests(unittest.TestCase):
    def test_backend_roundtrip_under_dummy_driver(self):
        env = dict(os.environ)
        env["SDL_VIDEODRIVER"] = "dummy"
        env["SDL_AUDIODRIVER"] = "dummy"
        probe = """
import ctypes, ctypes.util
name = ctypes.util.find_library("SDL2") or "libSDL2-2.0.so.0"
lib = ctypes.CDLL(name)
lib.SDL_Init.argtypes = [ctypes.c_uint32]
lib.SDL_Init.restype = ctypes.c_int
lib.SDL_Quit.argtypes = []
if lib.SDL_Init(0x20) != 0:
    raise SystemExit(1)
lib.SDL_Quit()
"""
        checked = subprocess.run(
            [sys.executable, "-c", probe],
            env=env,
            capture_output=True,
            text=True,
            timeout=20,
        )
        if checked.returncode != 0:
            self.skipTest("SDL dummy video driver not available on this system")
        code = """
import ctypes
from roms_dashboard.ui.canvas import Canvas
from roms_dashboard.ui.sdl import (
    SdlBackend, SDL_Event, SDL_KEYDOWN, SDL_CONTROLLERBUTTONDOWN,
    SDL_JOYBUTTONDOWN, SDL_JOYHATMOTION, SDL_JOYAXISMOTION,
    SDL_CONTROLLERAXISMOTION,
)
from roms_dashboard.ui import input_map

b = SdlBackend(width=640, height=480, fullscreen=False)
clock = [100.0]
b._clock = lambda: clock[0]
try:
    c = Canvas(640, 480, (10, 20, 30))
    c.fill_rect(10, 10, 50, 50, (200, 100, 50))
    b.present(c)
    lib = b.lib
    lib.SDL_PushEvent.argtypes = [ctypes.POINTER(SDL_Event)]
    lib.SDL_PushEvent.restype = ctypes.c_int

    def push(etype, **fields):
        ev = SDL_Event()
        ev.type = etype
        for name, value in fields.items():
            parts = name.split(".")
            target = ev
            for part in parts[:-1]:
                target = getattr(target, part)
            setattr(target, parts[-1], value)
        lib.SDL_PushEvent(ctypes.byref(ev))

    def key(sym):
        ev = SDL_Event()
        ev.type = SDL_KEYDOWN
        ev.key.state = 1
        ev.key.keysym.sym = sym
        lib.SDL_PushEvent(ctypes.byref(ev))

    # --- raw joystick stream (used when SDL has no game-controller mapping) ---
    b.input_source = "joystick"
    b.joystick_profile = "anbernic"
    key(input_map.SDLK_RIGHT)
    assert b.poll_events(0) == ["right"]
    key(1073741906)  # Up arrow
    assert b.poll_events(0) == ["up"]
    key(1073741905)  # Down arrow
    assert b.poll_events(0) == ["down"]
    key(input_map.SDLK_PAGEUP)
    assert b.poll_events(0) == ["prev_view"]
    key(input_map.SDLK_PAGEDOWN)
    assert b.poll_events(0) == ["next_view"]
    key(input_map.SDLK_RETURN)
    assert b.poll_events(0) == ["accept"]
    key(input_map.SDLK_BACKSPACE)
    assert b.poll_events(0) == ["back"]
    push(SDL_JOYBUTTONDOWN, **{"jbutton.button": 3})  # printed A
    assert b.poll_events(0) == ["accept"]
    push(SDL_JOYBUTTONDOWN, **{"jbutton.button": 4})  # printed B
    assert b.poll_events(0) == ["back"]
    push(SDL_JOYBUTTONDOWN, **{"jbutton.button": 7})  # L1
    assert b.poll_events(0) == ["prev_view"]
    push(SDL_JOYBUTTONDOWN, **{"jbutton.button": 8})  # R1
    assert b.poll_events(0) == ["next_view"]
    push(SDL_CONTROLLERBUTTONDOWN, **{"cbutton.button": 9})  # same press, other stream
    assert b.poll_events(0) == [], "controller events must be ignored on the raw path"

    push(SDL_JOYHATMOTION, **{"jhat.value": 4})
    assert b.poll_events(0) == ["down"]
    push(SDL_JOYHATMOTION, **{"jhat.value": 4})  # bounce while held
    assert b.poll_events(0) == []
    push(SDL_JOYHATMOTION, **{"jhat.value": 0})
    assert b.poll_events(0) == []
    clock[0] = 100.05  # bounce press inside the repeat guard
    push(SDL_JOYHATMOTION, **{"jhat.value": 4})
    assert b.poll_events(0) == []
    push(SDL_JOYHATMOTION, **{"jhat.value": 0})
    clock[0] = 100.4  # deliberate next press
    push(SDL_JOYHATMOTION, **{"jhat.value": 4})
    assert b.poll_events(0) == ["down"]

    push(SDL_JOYAXISMOTION, **{"jaxis.axis": 1, "jaxis.value": 20000})
    assert b.poll_events(0) == ["down"]
    push(SDL_JOYAXISMOTION, **{"jaxis.axis": 1, "jaxis.value": 20000})  # held
    assert b.poll_events(0) == []
    push(SDL_JOYAXISMOTION, **{"jaxis.axis": 1, "jaxis.value": -20000})
    assert b.poll_events(0) == ["up"]

    # --- game controller stream (EmulationStation injects a mapping) ---
    b.input_source = "controller"
    push(SDL_JOYBUTTONDOWN, **{"jbutton.button": 7})  # raw twin of the same press
    assert b.poll_events(0) == [], "raw events must be ignored on the controller path"
    push(SDL_CONTROLLERBUTTONDOWN, **{"cbutton.button": 1})  # printed A
    assert b.poll_events(0) == ["accept"]
    push(SDL_CONTROLLERBUTTONDOWN, **{"cbutton.button": 0})  # printed B
    assert b.poll_events(0) == ["back"]
    push(SDL_CONTROLLERBUTTONDOWN, **{"cbutton.button": 12})  # D-pad down
    assert b.poll_events(0) == ["down"]
    push(SDL_CONTROLLERBUTTONDOWN, **{"cbutton.button": 9})  # L1
    assert b.poll_events(0) == ["prev_view"]
    push(SDL_CONTROLLERBUTTONDOWN, **{"cbutton.button": 10})  # R1
    assert b.poll_events(0) == ["next_view"]
    push(SDL_CONTROLLERBUTTONDOWN, **{"cbutton.button": 6})  # Start
    assert b.poll_events(0) == ["quit"]
    push(SDL_CONTROLLERAXISMOTION, **{"caxis.axis": 1, "caxis.value": -20000})
    assert b.poll_events(0) == ["up"]
    push(SDL_CONTROLLERAXISMOTION, **{"caxis.axis": 1, "caxis.value": -20000})  # held
    assert b.poll_events(0) == []
    push(SDL_CONTROLLERAXISMOTION, **{"caxis.axis": 0, "caxis.value": 20000})
    assert b.poll_events(0) == ["right"]

    # --- no device open: gamepad events are not handled at all ---
    b.input_source = "none"
    push(SDL_JOYBUTTONDOWN, **{"jbutton.button": 7})
    push(SDL_CONTROLLERBUTTONDOWN, **{"cbutton.button": 9})
    assert b.poll_events(0) == []
finally:
    b.close()
print("SDL_OK")
"""
        proc = subprocess.run(
            [sys.executable, "-c", code],
            env=env,
            cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            capture_output=True,
            text=True,
            timeout=20,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("SDL_OK", proc.stdout)


if __name__ == "__main__":
    unittest.main()
