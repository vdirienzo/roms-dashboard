"""Pure input mappings shared by SDL events and tests."""

from __future__ import annotations

# SDL2 key symbols (SDL_keycode), checked against libSDL2's SDL_GetKeyName.
SDLK_BACKSPACE = 8
SDLK_RETURN = 13
SDLK_ESCAPE = 27
SDLK_SPACE = 32
SDLK_PAGEUP = 1073741899
SDLK_PAGEDOWN = 1073741902
SDLK_LEFT = 1073741904
SDLK_RIGHT = 1073741903
SDLK_UP = 1073741906
SDLK_DOWN = 1073741905


def key_to_action(sym: int) -> str | None:
    if sym == SDLK_LEFT:
        return "left"
    if sym == SDLK_RIGHT:
        return "right"
    if sym == SDLK_UP:
        return "up"
    if sym == SDLK_DOWN:
        return "down"
    if sym == SDLK_PAGEUP:
        return "prev_view"
    if sym == SDLK_PAGEDOWN:
        return "next_view"
    if sym in (SDLK_RETURN, SDLK_SPACE):
        return "accept"
    if sym == SDLK_BACKSPACE:
        return "back"
    if sym in (SDLK_ESCAPE, ord("q")):
        return "quit"
    # X and Y are intentionally unbound: the sort, extension-filter and
    # scraping-filter options are not defined.
    return None


# SDL_GameControllerButton values.
#
# KNULLI names the face buttons by direction, not by the printed label
# (knulli.org -> Play -> Basic Inputs): the printed A is the EAST button, which
# SDL's GameController API reports as B (button 1); printed B is SOUTH = SDL A
# (button 0); printed X is NORTH = SDL Y (button 3); printed Y is WEST = SDL X
# (button 2). X and Y stay unbound.
def controller_button_to_action(button: int) -> str | None:
    if button in (4, 6):  # Back/Select, Start
        return "quit"
    if button == 0:  # printed B
        return "back"
    if button == 1:  # printed A
        return "accept"
    if button == 9:  # L1
        return "prev_view"
    if button == 10:  # R1
        return "next_view"
    if button == 11:  # D-pad up
        return "up"
    if button == 12:  # D-pad down
        return "down"
    if button == 13:  # D-pad left
        return "left"
    if button == 14:  # D-pad right
        return "right"
    return None


# SDL_GameControllerAxis values (left stick only; triggers/right stick unused).
def controller_axis_to_action(axis: int, value: int, threshold: int = 16000) -> str | None:
    if axis == 0:  # SDL_CONTROLLER_AXIS_LEFTX
        if value <= -threshold:
            return "left"
        if value >= threshold:
            return "right"
    elif axis == 1:  # SDL_CONTROLLER_AXIS_LEFTY
        if value <= -threshold:
            return "up"
        if value >= threshold:
            return "down"
    return None


def joystick_profile_for_name(name: str) -> str:
    lower = (name or "").lower()
    if "anbernic" in lower or "rg40xx" in lower:
        return "anbernic"
    return "generic"


# Fallback for controllers without an SDL gamecontroller mapping (for example
# when the app is started outside EmulationStation, which is what injects
# SDL_GAMECONTROLLERCONFIG for this device). Raw ids for the Anbernic
# RG40XX-H, from /usr/share/emulationstation/es_input.cfg (block "Anbernic
# RG40XX-H Controller") and measured on the console:
#   printed A = 3, B = 4, X = 6, Y = 5, L1 = 7, R1 = 8, Select = 9,
#   Start = 10, Function = 11, L3 = 12, L2 = 13, R2 = 14, R3 = 15,
#   D-pad = hat 0, left stick = axes 0/1, right stick = axes 2/3.
# X and Y (6, 5) stay unbound.
def joystick_button_to_action(button: int, profile: str = "generic") -> str | None:
    if profile == "anbernic":
        return {
            3: "accept",  # printed A
            4: "back",  # printed B
            7: "prev_view",  # L1
            8: "next_view",  # R1
            9: "quit",  # Select
            10: "quit",  # Start
        }.get(button)
    # Generic raw joystick that follows the SDL controller button order:
    # SDL A (0) is the printed B, SDL B (1) is the printed A.
    if button in (4, 6):  # Back/Select, Start
        return "quit"
    if button == 0:
        return "back"
    if button == 1:
        return "accept"
    if button == 9:  # L1
        return "prev_view"
    if button == 10:  # R1
        return "next_view"
    if button == 11:  # D-pad up
        return "up"
    if button == 12:  # D-pad down
        return "down"
    if button == 13:  # D-pad left
        return "left"
    if button == 14:  # D-pad right
        return "right"
    return None


# Raw SDL hat values (bitmask): up=1, right=2, down=4, left=8.
def hat_to_action(value: int) -> str | None:
    if value & 1:
        return "up"
    if value & 4:
        return "down"
    if value & 8:
        return "left"
    if value & 2:
        return "right"
    return None


# Raw joystick axes: left stick (0/1) and common Linux dpad hat axes (6/7).
def axis_to_action(axis: int, value: int, threshold: int = 16000) -> str | None:
    if axis in (0, 6):
        if value <= -threshold:
            return "left"
        if value >= threshold:
            return "right"
    elif axis in (1, 7):
        if value <= -threshold:
            return "up"
        if value >= threshold:
            return "down"
    return None
