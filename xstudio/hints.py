"""Turns known error output into a plain explanation with a next step."""

from __future__ import annotations

import re

# (pattern, title, what to do)
_HINTS = [
    (r"-29004|environment mismatch",
     "Apple refused this login identity",
     "Your password is not the problem. Use Install on iPhone (AltServer) instead, or wait for an xtool update. "
     "Do not keep retrying: Apple may limit sign-ins."),
    (r"HCS/|CreateVm|HCS_E_",
     "WSL cannot start its virtual machine",
     "Open Home and choose Repair next to Windows Subsystem for Linux."),
    (r"WSL_E_DISTRO_NOT_FOUND|no distribution with the supplied name|no installed distributions",
     "The Linux distribution was not found",
     "Install Ubuntu from Home, or pick another distribution in Settings."),
    (r"xtool: command not found|xtool: not found",
     "xtool is not installed in WSL",
     "Open Home and choose Install next to Swift and xtool."),
    (r"swift: command not found|swift: not found",
     "Swift is not installed in WSL",
     "Open Home and choose Install next to Swift and xtool."),
    (r"not supported by the compiler",
     "Xcode and Swift versions do not match",
     "Install the Swift version that belongs to your Xcode, or use the Xcode version the xtool guide recommends."),
    (r"Path to Xcode\.xip|Darwin SDK is (out of date|incompatible)",
     "The iOS SDK is missing or outdated",
     "Open Home and choose your Xcode .xip next to iOS SDK."),
    (r"Could not find Package\.swift",
     "This folder is not an app project",
     "Choose the folder that contains Package.swift."),
    (r"No space left on device",
     "The disk is full",
     "Free up space on the drive that holds WSL, usually C:."),
    (r"muxError|usbmuxd",
     "Linux cannot see your iPhone",
     "Use Install on iPhone (AltServer), which needs no USB passthrough."),
    (r"error: .*\.swift|\.swift:\d+:\d+: error:",
     "There is an error in your Swift code",
     "The first red line in the console names the file and line."),
]


def explain(output: str) -> tuple[str, str] | None:
    for pattern, title, action in _HINTS:
        if re.search(pattern, output, re.IGNORECASE):
            return title, action
    return None
