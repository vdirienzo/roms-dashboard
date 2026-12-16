"""Pure input mappings shared by SDL events and tests."""

from __future__ import annotations

# SDL2 key symbols (SDL_keycode), checked against libSDL2's SDL_GetKeyName.
SDLK_BACKSPACE = 8
SDLK_RETURN = 13
SDLK_ESCAPE = 27
SDLK_SPACE = 32
SDLK_HOME = 1073741898
SDLK_END = 1073741901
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
    # New bindings, pending validation on the device: the keyboard is the PC
    # fallback and the ids come from SDL_keycode.h.
    if sym == ord("x"):
        return "sort"
    if sym == ord("y"):
        return "filter"
    if sym == SDLK_HOME:
        return "page_up"
    if sym == SDLK_END:
        return "page_down"
    return None


# SDL_GameControllerButton values.
#
# KNULLI names the face buttons by direction, not by the printed label
# (knulli.org -> Play -> Basic Inputs): the printed A is the EAST button, which
# SDL's GameController API reports as B (button 1); printed B is SOUTH = SDL A
# (button 0); printed X is NORTH = SDL Y (button 3); printed Y is WEST = SDL X
# (button 2). The X and Y ids come from the SDL GameController API and are
# pending validation on the device; the other ids were measured on the console.
#
# A raw joystick without a game-controller mapping reports its buttons in the
# same order, so the generic raw profile reads this table too: every binding is
# defined once and the two paths cannot drift apart.
_SDL_BUTTON_ACTIONS = {
    0: "back",  # printed B
    1: "accept",  # printed A
    2: "filter",  # printed Y (SDL X, west)
    3: "sort",  # printed X (SDL Y, north)
    4: "quit",  # Back/Select
    6: "quit",  # Start
    9: "prev_view",  # L1
    10: "next_view",  # R1
    11: "up",  # D-pad up
    12: "down",  # D-pad down
    13: "left",  # D-pad left
    14: "right",  # D-pad right
}


def controller_button_to_action(button: int) -> str | None:
    return _SDL_BUTTON_ACTIONS.get(button)


# SDL_GameControllerAxis values (left stick and the two triggers; the right
# stick is unused).
#
# The trigger ids come from the SDL GameController API and are pending
# validation on the device. A trigger rests at 0 and only goes positive
# (0..32767), so only the positive side is tested: a value below the threshold
# is not a press.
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
    elif axis == 4:  # SDL_CONTROLLER_AXIS_TRIGGERLEFT
        if value >= threshold:
            return "page_up"
    elif axis == 5:  # SDL_CONTROLLER_AXIS_TRIGGERRIGHT
        if value >= threshold:
            return "page_down"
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
# The X, Y, L2 and R2 ids come from es_input.cfg and are pending validation on
# the device; the other ids were measured on the console.
def joystick_button_to_action(button: int, profile: str = "generic") -> str | None:
    if profile == "anbernic":
        return {
            3: "accept",  # printed A
            4: "back",  # printed B
            5: "filter",  # printed Y
            6: "sort",  # printed X
            7: "prev_view",  # L1
            8: "next_view",  # R1
            9: "quit",  # Select
            10: "quit",  # Start
            13: "page_up",  # L2
            14: "page_down",  # R2
        }.get(button)
    # Generic raw joystick that follows the SDL controller button order:
    # the printed A/B swap is documented on _SDL_BUTTON_ACTIONS.
    return _SDL_BUTTON_ACTIONS.get(button)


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


# Raw joystick axes: left stick (0/1), the two triggers (4/5) and common Linux
# dpad hat axes (6/7). The right stick (2/3) stays unbound.
#
# The trigger ids are pending validation on the device. As in the controller
# path, a trigger rests at 0 and only goes positive, so only the positive side
# is tested. Only the generic profile binds axes 4/5: on the Anbernic profile
# L2/R2 are the buttons 13/14, and binding the axes as well could emit one
# press twice, because the repeat guard keys a button and an axis differently.
def axis_to_action(
    axis: int, value: int, threshold: int = 16000, profile: str = "generic"
) -> str | None:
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
    elif axis == 4 and profile == "generic":  # left trigger
        if value >= threshold:
            return "page_up"
    elif axis == 5 and profile == "generic":  # right trigger
        if value >= threshold:
            return "page_down"
    return None
