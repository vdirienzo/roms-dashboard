"""Minimal SDL2 binding through ctypes (video + game controller).

Uses the libSDL2 already present on KNULLI; no pip packages and no compiled
extensions are required on the console.
"""

from __future__ import annotations

import ctypes
import ctypes.util
import os
import time

from . import input_map
from .canvas import Canvas

SDL_INIT_VIDEO = 0x00000020
SDL_INIT_JOYSTICK = 0x00000200
SDL_INIT_GAMECONTROLLER = 0x00002000

SDL_WINDOW_FULLSCREEN = 0x00000001
SDL_WINDOW_SHOWN = 0x00000004
SDL_WINDOW_FULLSCREEN_DESKTOP = 0x00001001
SDL_WINDOWPOS_UNDEFINED = 0x1FFF0000

SDL_QUIT = 0x100
SDL_KEYDOWN = 0x300
SDL_JOYAXISMOTION = 0x600
SDL_JOYHATMOTION = 0x602
SDL_JOYBUTTONDOWN = 0x603
SDL_JOYBUTTONUP = 0x604
SDL_JOYDEVICEADDED = 0x605
SDL_CONTROLLERBUTTONDOWN = 0x651
SDL_CONTROLLERBUTTONUP = 0x652
SDL_CONTROLLERDEVICEADDED = 0x653
SDL_CONTROLLERAXISMOTION = 0x650

# SDL reports a device that has a game-controller mapping through BOTH event
# streams (raw joystick and game controller). Only the stream that was actually
# opened is handled, so one physical press always produces exactly one action.
_RAW_EVENTS = frozenset(
    {
        SDL_JOYAXISMOTION,
        SDL_JOYHATMOTION,
        SDL_JOYBUTTONDOWN,
        SDL_JOYBUTTONUP,
    }
)
_CONTROLLER_EVENTS = frozenset(
    {
        SDL_CONTROLLERBUTTONDOWN,
        SDL_CONTROLLERBUTTONUP,
        SDL_CONTROLLERAXISMOTION,
    }
)

# An identical action from the same control closer than this is contact bounce
# or a duplicated event, not a second press (nobody taps faster than 12 Hz).
REPEAT_GUARD_S = 0.08

# Analog triggers (SDL_CONTROLLER_AXIS_TRIGGERLEFT/RIGHT and their raw twins).
# Unlike a stick, a trigger can jitter around the threshold, so every crossing
# of axes 4 and 5 also goes through the repeat guard.
_TRIGGER_AXES = frozenset({4, 5})

# Optional diagnostic log of every raw SDL event and the action it produced.
# Enable with ROM_DASHBOARD_INPUT_LOG=/path/to/log; nothing is written otherwise.
INPUT_LOG_ENV = "ROM_DASHBOARD_INPUT_LOG"

_EVENT_NAMES = {
    SDL_QUIT: "QUIT",
    SDL_KEYDOWN: "KEYDOWN",
    SDL_JOYAXISMOTION: "JOYAXISMOTION",
    SDL_JOYHATMOTION: "JOYHATMOTION",
    SDL_JOYBUTTONDOWN: "JOYBUTTONDOWN",
    SDL_JOYBUTTONUP: "JOYBUTTONUP",
    SDL_JOYDEVICEADDED: "JOYDEVICEADDED",
    SDL_CONTROLLERBUTTONDOWN: "CONTROLLERBUTTONDOWN",
    SDL_CONTROLLERBUTTONUP: "CONTROLLERBUTTONUP",
    SDL_CONTROLLERDEVICEADDED: "CONTROLLERDEVICEADDED",
    SDL_CONTROLLERAXISMOTION: "CONTROLLERAXISMOTION",
}


class SDL_Keysym(ctypes.Structure):
    _fields_ = [
        ("scancode", ctypes.c_int),
        ("sym", ctypes.c_int),
        ("mod", ctypes.c_uint16),
        ("unused", ctypes.c_uint32),
    ]


class SDL_KeyboardEvent(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_uint32),
        ("timestamp", ctypes.c_uint32),
        ("windowID", ctypes.c_uint32),
        ("state", ctypes.c_uint8),
        ("repeat", ctypes.c_uint8),
        ("padding2", ctypes.c_uint8),
        ("padding3", ctypes.c_uint8),
        ("keysym", SDL_Keysym),
    ]


class SDL_ControllerButtonEvent(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_uint32),
        ("timestamp", ctypes.c_uint32),
        ("which", ctypes.c_int32),
        ("button", ctypes.c_uint8),
        ("state", ctypes.c_uint8),
        ("padding1", ctypes.c_uint8),
        ("padding2", ctypes.c_uint8),
    ]


class SDL_ControllerAxisEvent(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_uint32),
        ("timestamp", ctypes.c_uint32),
        ("which", ctypes.c_int32),
        ("axis", ctypes.c_uint8),
        ("padding1", ctypes.c_uint8),
        ("padding2", ctypes.c_uint8),
        ("padding3", ctypes.c_uint8),
        ("value", ctypes.c_int16),
        ("padding4", ctypes.c_uint16),
    ]


class SDL_ControllerDeviceEvent(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_uint32),
        ("timestamp", ctypes.c_uint32),
        ("which", ctypes.c_int32),
    ]


class SDL_JoyButtonEvent(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_uint32),
        ("timestamp", ctypes.c_uint32),
        ("which", ctypes.c_int32),
        ("button", ctypes.c_uint8),
        ("state", ctypes.c_uint8),
        ("padding1", ctypes.c_uint8),
        ("padding2", ctypes.c_uint8),
    ]


class SDL_JoyHatEvent(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_uint32),
        ("timestamp", ctypes.c_uint32),
        ("which", ctypes.c_int32),
        ("hat", ctypes.c_uint8),
        ("value", ctypes.c_uint8),
        ("padding1", ctypes.c_uint8),
        ("padding2", ctypes.c_uint8),
    ]


class SDL_JoyAxisEvent(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_uint32),
        ("timestamp", ctypes.c_uint32),
        ("which", ctypes.c_int32),
        ("axis", ctypes.c_uint8),
        ("padding1", ctypes.c_uint8),
        ("padding2", ctypes.c_uint8),
        ("padding3", ctypes.c_uint8),
        ("value", ctypes.c_int16),
        ("padding4", ctypes.c_uint16),
    ]


class SDL_QuitEvent(ctypes.Structure):
    _fields_ = [("type", ctypes.c_uint32), ("timestamp", ctypes.c_uint32)]


class SDL_Event(ctypes.Union):
    _fields_ = [
        ("type", ctypes.c_uint32),
        ("key", SDL_KeyboardEvent),
        ("cbutton", SDL_ControllerButtonEvent),
        ("caxis", SDL_ControllerAxisEvent),
        ("cdevice", SDL_ControllerDeviceEvent),
        ("jbutton", SDL_JoyButtonEvent),
        ("jhat", SDL_JoyHatEvent),
        ("jaxis", SDL_JoyAxisEvent),
        ("quit", SDL_QuitEvent),
        ("padding", ctypes.c_uint8 * 64),
    ]


_LIB = None


def _load_lib():
    global _LIB
    if _LIB is not None:
        return _LIB
    candidates = []
    for name in ("SDL2", "SDL2-2.0"):
        found = ctypes.util.find_library(name)
        if found:
            candidates.append(found)
    candidates += ["libSDL2-2.0.so.0", "libSDL2.so.2", "libSDL2.so"]
    last_error: Exception | None = None
    for candidate in candidates:
        try:
            lib = ctypes.CDLL(candidate)
            break
        except OSError as exc:
            last_error = exc
    else:
        raise RuntimeError(f"libSDL2 not found ({last_error})")
    _configure(lib)
    _LIB = lib
    return lib


def _configure(lib) -> None:
    lib.SDL_Init.argtypes = [ctypes.c_uint32]
    lib.SDL_Init.restype = ctypes.c_int
    lib.SDL_Quit.argtypes = []
    lib.SDL_Quit.restype = None
    lib.SDL_GetError.argtypes = []
    lib.SDL_GetError.restype = ctypes.c_char_p

    lib.SDL_CreateWindow.argtypes = [
        ctypes.c_char_p,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_uint32,
    ]
    lib.SDL_CreateWindow.restype = ctypes.c_void_p
    lib.SDL_DestroyWindow.argtypes = [ctypes.c_void_p]
    lib.SDL_DestroyWindow.restype = None
    lib.SDL_GetWindowSurface.argtypes = [ctypes.c_void_p]
    lib.SDL_GetWindowSurface.restype = ctypes.c_void_p
    lib.SDL_UpdateWindowSurface.argtypes = [ctypes.c_void_p]
    lib.SDL_UpdateWindowSurface.restype = ctypes.c_int

    lib.SDL_CreateRGBSurfaceFrom.argtypes = [
        ctypes.c_void_p,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_uint32,
        ctypes.c_uint32,
        ctypes.c_uint32,
        ctypes.c_uint32,
    ]
    lib.SDL_CreateRGBSurfaceFrom.restype = ctypes.c_void_p
    lib.SDL_FreeSurface.argtypes = [ctypes.c_void_p]
    lib.SDL_FreeSurface.restype = None
    lib.SDL_UpperBlitScaled.argtypes = [
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
    ]
    lib.SDL_UpperBlitScaled.restype = ctypes.c_int

    lib.SDL_PollEvent.argtypes = [ctypes.POINTER(SDL_Event)]
    lib.SDL_PollEvent.restype = ctypes.c_int
    lib.SDL_WaitEventTimeout.argtypes = [ctypes.POINTER(SDL_Event), ctypes.c_int]
    lib.SDL_WaitEventTimeout.restype = ctypes.c_int

    lib.SDL_NumJoysticks.argtypes = []
    lib.SDL_NumJoysticks.restype = ctypes.c_int
    lib.SDL_IsGameController.argtypes = [ctypes.c_int]
    lib.SDL_IsGameController.restype = ctypes.c_int
    lib.SDL_GameControllerOpen.argtypes = [ctypes.c_int]
    lib.SDL_GameControllerOpen.restype = ctypes.c_void_p
    lib.SDL_GameControllerClose.argtypes = [ctypes.c_void_p]
    lib.SDL_GameControllerClose.restype = None
    lib.SDL_JoystickOpen.argtypes = [ctypes.c_int]
    lib.SDL_JoystickOpen.restype = ctypes.c_void_p
    lib.SDL_JoystickNameForIndex.argtypes = [ctypes.c_int]
    lib.SDL_JoystickNameForIndex.restype = ctypes.c_char_p
    lib.SDL_JoystickClose.argtypes = [ctypes.c_void_p]
    lib.SDL_JoystickClose.restype = None
    lib.SDL_JoystickEventState.argtypes = [ctypes.c_int]
    lib.SDL_JoystickEventState.restype = ctypes.c_int
    lib.SDL_GameControllerEventState.argtypes = [ctypes.c_int]
    lib.SDL_GameControllerEventState.restype = ctypes.c_int

    lib.SDL_GetVersion.argtypes = [ctypes.c_void_p]
    lib.SDL_GetVersion.restype = None
    for name in ("SDL_JoystickNumButtons", "SDL_JoystickNumAxes", "SDL_JoystickNumHats"):
        fn = getattr(lib, name)
        fn.argtypes = [ctypes.c_void_p]
        fn.restype = ctypes.c_int


def _error(lib) -> str:
    raw = lib.SDL_GetError()
    return raw.decode("utf-8", "replace") if raw else "unknown SDL error"


class SdlBackend:
    def __init__(
        self,
        width: int = 640,
        height: int = 480,
        fullscreen: bool = True,
        title: str = "ROMs · RG40XX-H",
    ):
        self.lib = _load_lib()
        self.width = width
        self.height = height
        flags = SDL_INIT_VIDEO | SDL_INIT_JOYSTICK | SDL_INIT_GAMECONTROLLER
        if self.lib.SDL_Init(flags) != 0:
            raise RuntimeError(f"SDL_Init: {_error(self.lib)}")
        # Both streams stay enabled so device-added notifications arrive; the
        # events themselves are filtered by input_source in poll_events().
        self.lib.SDL_JoystickEventState(1)  # SDL_ENABLE
        self.lib.SDL_GameControllerEventState(1)  # SDL_ENABLE
        self._closed = False
        if fullscreen:
            flag_options = (SDL_WINDOW_FULLSCREEN_DESKTOP, SDL_WINDOW_FULLSCREEN, SDL_WINDOW_SHOWN)
        else:
            flag_options = (SDL_WINDOW_SHOWN,)
        self.window = None
        for window_flags in flag_options:
            self.window = self.lib.SDL_CreateWindow(
                title.encode("utf-8"),
                SDL_WINDOWPOS_UNDEFINED,
                SDL_WINDOWPOS_UNDEFINED,
                width,
                height,
                window_flags,
            )
            if self.window:
                break
        if not self.window:
            message = _error(self.lib)
            self.lib.SDL_Quit()
            raise RuntimeError(f"SDL_CreateWindow: {message}")
        self._src_surface = None
        self._src_marker = None
        self._canvas = None
        self.controller = None
        self.joystick = None
        self.joystick_profile = "generic"
        # "controller" | "joystick" | "none": the single stream that is handled.
        self.input_source = "none"
        self._axis_last: dict[tuple, str | None] = {}
        self._last_emit: dict[tuple, tuple[str | None, float]] = {}
        self._clock = time.monotonic
        self._open_controller()
        self._log_file = None
        log_path = os.environ.get(INPUT_LOG_ENV)
        if log_path:
            try:
                self._log_file = open(log_path, "a", encoding="utf-8", buffering=1)
            except OSError:
                self._log_file = None
        self._log_startup()

    def _open_controller(self) -> None:
        if self.controller or self.joystick:
            return
        count = self.lib.SDL_NumJoysticks()
        for idx in range(count):
            if self.lib.SDL_IsGameController(idx):
                handle = self.lib.SDL_GameControllerOpen(idx)
                if handle:
                    self.controller = handle
                    self.input_source = "controller"
                    return
        if count > 0:
            handle = self.lib.SDL_JoystickOpen(0)
            if handle:
                self.joystick = handle
                raw = self.lib.SDL_JoystickNameForIndex(0)
                name = raw.decode("utf-8", "replace") if raw else ""
                self.joystick_profile = input_map.joystick_profile_for_name(name)
                self.input_source = "joystick"

    def _source_surface(self, canvas: Canvas):
        if self._canvas is not canvas or self._src_surface is None:
            if self._src_surface:
                self.lib.SDL_FreeSurface(self._src_surface)
                self._src_surface = None
            # Keep the ctypes array alive: SDL reads the Canvas buffer in place.
            marker = (ctypes.c_char * len(canvas.buffer)).from_buffer(canvas.buffer)
            surface = self.lib.SDL_CreateRGBSurfaceFrom(
                ctypes.cast(marker, ctypes.c_void_p),
                canvas.width,
                canvas.height,
                24,
                canvas.width * 3,
                0x0000FF,
                0x00FF00,
                0xFF0000,
                0,
            )
            if not surface:
                raise RuntimeError(f"SDL_CreateRGBSurfaceFrom: {_error(self.lib)}")
            self._src_marker = marker
            self._canvas = canvas
            self._src_surface = surface
        return self._src_surface

    def present(self, canvas: Canvas) -> None:
        source = self._source_surface(canvas)
        window_surface = self.lib.SDL_GetWindowSurface(self.window)
        if not window_surface:
            raise RuntimeError(f"SDL_GetWindowSurface: {_error(self.lib)}")
        if self.lib.SDL_UpperBlitScaled(source, None, window_surface, None) != 0:
            raise RuntimeError(f"SDL_BlitScaled: {_error(self.lib)}")
        if self.lib.SDL_UpdateWindowSurface(self.window) != 0:
            raise RuntimeError(f"SDL_UpdateWindowSurface: {_error(self.lib)}")

    def log(self, message: str) -> None:
        """Append a diagnostic line when input logging is enabled."""
        if self._log_file is None:
            return
        try:
            self._log_file.write(f"{time.time():.3f} {message}\n")
        except (OSError, ValueError):
            pass

    def _log_startup(self) -> None:
        if self._log_file is None:
            return
        lib = self.lib
        version = (ctypes.c_uint8 * 3)()
        lib.SDL_GetVersion(version)
        self.log(f"start sdl={tuple(version)} cwd={os.getcwd()}")
        self.log(
            "start env_sdl="
            f"{ {k: v for k, v in os.environ.items() if k.startswith('SDL_')} }"
        )
        count = lib.SDL_NumJoysticks()
        self.log(f"start joysticks={count}")
        for idx in range(count):
            raw = lib.SDL_JoystickNameForIndex(idx)
            name = raw.decode("utf-8", "replace") if raw else ""
            self.log(
                f"start device[{idx}] name={name!r}"
                f" is_game_controller={lib.SDL_IsGameController(idx)}"
            )
        if self.joystick:
            self.log(
                f"start input_source={self.input_source} profile={self.joystick_profile}"
                f" buttons={lib.SDL_JoystickNumButtons(self.joystick)}"
                f" axes={lib.SDL_JoystickNumAxes(self.joystick)}"
                f" hats={lib.SDL_JoystickNumHats(self.joystick)}"
            )
        else:
            self.log(f"start input_source={self.input_source}")
        try:
            targets = []
            for fd in os.listdir("/proc/self/fd"):
                try:
                    target = os.readlink(f"/proc/self/fd/{fd}")
                except OSError:
                    continue
                if "/dev/input" in target:
                    targets.append(target)
            self.log(f"start input_fds={sorted(targets)}")
        except OSError:
            pass

    def _log_event(self, event, action, note: str = "") -> None:
        if self._log_file is None:
            return
        etype = event.type
        name = _EVENT_NAMES.get(etype, f"TYPE_0x{etype:x}")
        detail = ""
        if etype in (SDL_JOYBUTTONDOWN, SDL_JOYBUTTONUP):
            detail = f"which={event.jbutton.which} button={event.jbutton.button}"
        elif etype == SDL_JOYHATMOTION:
            detail = f"which={event.jhat.which} hat={event.jhat.hat} value={event.jhat.value}"
        elif etype == SDL_JOYAXISMOTION:
            detail = f"which={event.jaxis.which} axis={event.jaxis.axis} value={event.jaxis.value}"
        elif etype in (SDL_CONTROLLERBUTTONDOWN, SDL_CONTROLLERBUTTONUP):
            detail = f"which={event.cbutton.which} button={event.cbutton.button}"
        elif etype == SDL_CONTROLLERAXISMOTION:
            detail = f"which={event.caxis.which} axis={event.caxis.axis} value={event.caxis.value}"
        elif etype == SDL_KEYDOWN:
            detail = (
                f"sym={event.key.keysym.sym} scancode={event.key.keysym.scancode}"
                f" repeat={event.key.repeat}"
            )
        elif etype in (SDL_JOYDEVICEADDED, SDL_CONTROLLERDEVICEADDED):
            detail = f"which={event.cdevice.which}"
        suffix = f" note={note}" if note else ""
        self.log(f"event {name} {detail} -> action={action}{suffix}")

    def _repeat_too_fast(self, source: tuple, action: str) -> bool:
        """True when the same control repeats the same action within the guard."""
        now = self._clock()
        previous, previous_at = self._last_emit.get(source, (None, 0.0))
        self._last_emit[source] = (action, now)
        return action == previous and now - previous_at < REPEAT_GUARD_S

    def poll_events(self, timeout_ms: int = 0) -> list[str]:
        actions: list[str] = []
        event = SDL_Event()
        if timeout_ms > 0:
            got = self.lib.SDL_WaitEventTimeout(ctypes.byref(event), int(timeout_ms))
        else:
            got = self.lib.SDL_PollEvent(ctypes.byref(event))
        if not got:
            return actions
        while got:
            etype = event.type
            action = None
            note = ""
            if etype == SDL_QUIT:
                action = "quit"
            elif etype == SDL_KEYDOWN:
                if not event.key.repeat:
                    action = input_map.key_to_action(event.key.keysym.sym)
            elif etype in _RAW_EVENTS:
                if self.input_source != "joystick":
                    note = "ignored-raw"
                elif etype == SDL_JOYBUTTONDOWN:
                    action = input_map.joystick_button_to_action(
                        event.jbutton.button, self.joystick_profile
                    )
                    if action and self._repeat_too_fast(
                        ("button", event.jbutton.which, event.jbutton.button), action
                    ):
                        action = None
                        note = "repeat-guard"
                elif etype == SDL_JOYHATMOTION:
                    action = input_map.hat_to_action(event.jhat.value)
                    if action and self._repeat_too_fast(
                        ("hat", event.jhat.which, event.jhat.hat), action
                    ):
                        action = None
                        note = "repeat-guard"
                else:  # SDL_JOYAXISMOTION
                    key = ("axis", event.jaxis.which, event.jaxis.axis)
                    action = input_map.axis_to_action(
                        event.jaxis.axis,
                        event.jaxis.value,
                        profile=self.joystick_profile,
                    )
                    previous = self._axis_last.get(key)
                    self._axis_last[key] = action
                    if action == previous:
                        action = None
                        note = "axis-repeat"
                    elif (
                        action
                        and event.jaxis.axis in _TRIGGER_AXES
                        and self._repeat_too_fast(key, action)
                    ):
                        action = None
                        note = "repeat-guard"
            elif etype in _CONTROLLER_EVENTS:
                if self.input_source != "controller":
                    note = "ignored-controller"
                elif etype == SDL_CONTROLLERBUTTONDOWN:
                    action = input_map.controller_button_to_action(event.cbutton.button)
                    if action and self._repeat_too_fast(
                        ("cbutton", event.cbutton.which, event.cbutton.button), action
                    ):
                        action = None
                        note = "repeat-guard"
                elif etype == SDL_CONTROLLERAXISMOTION:
                    key = ("caxis", event.caxis.which, event.caxis.axis)
                    action = input_map.controller_axis_to_action(
                        event.caxis.axis, event.caxis.value
                    )
                    previous = self._axis_last.get(key)
                    self._axis_last[key] = action
                    if action == previous:
                        action = None
                        note = "axis-repeat"
                    elif (
                        action
                        and event.caxis.axis in _TRIGGER_AXES
                        and self._repeat_too_fast(key, action)
                    ):
                        action = None
                        note = "repeat-guard"
            elif etype in (SDL_CONTROLLERDEVICEADDED, SDL_JOYDEVICEADDED):
                self._open_controller()
            self._log_event(event, action, note)
            if action:
                actions.append(action)
            got = self.lib.SDL_PollEvent(ctypes.byref(event))
        return actions

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self._src_surface:
            self.lib.SDL_FreeSurface(self._src_surface)
            self._src_surface = None
        if self.controller:
            self.lib.SDL_GameControllerClose(self.controller)
            self.controller = None
        if self.joystick:
            self.lib.SDL_JoystickClose(self.joystick)
            self.joystick = None
        if getattr(self, "window", None):
            self.lib.SDL_DestroyWindow(self.window)
            self.window = None
        if self._log_file is not None:
            try:
                self._log_file.close()
            except OSError:
                pass
            self._log_file = None
        self.lib.SDL_Quit()
