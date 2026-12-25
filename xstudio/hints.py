"""Turns known error output into a plain explanation with a next step."""

from __future__ import annotations

import re

# (pattern, title, what to do)
_HINTS = [
    (r"Could not read file or directory at path|cd: /mnt/[a-z]\b.*No such file",
     "Linux cannot read that drive",
     "This happens with some USB, network and cloud drives. Copy the file or project to your C: drive, "
     "for example to Downloads, and choose it again."),
    (r"-29004|environment mismatch",
     "Apple refused this login identity",
     "Your password is not the problem. Use Install on iPhone (AltServer) instead, or wait for an xtool update. "
     "Do not keep retrying: Apple may limit sign-ins."),
    (r"HCS/|CreateVm|HCS_E_",
     "WSL cannot start its virtual machine",
     "Open Setup and choose Repair next to Windows Subsystem for Linux."),
    (r"WSL_E_DISTRO_NOT_FOUND|no distribution with the supplied name|no installed distributions",
     "The Linux distribution was not found",
     "Install Ubuntu from Setup, or pick another distribution in Settings."),
    (r"xtool: command not found|xtool: not found",
     "xtool is not installed in WSL",
     "Open Setup and choose Install next to Swift and xtool."),
    (r"swift: command not found|swift: not found",
     "Swift is not installed in WSL",
     "Open Setup and choose Install next to Swift and xtool."),
    (r"not supported by the compiler",
     "Xcode and Swift versions do not match",
     "Install the Swift version that belongs to your Xcode, or use the Xcode version the xtool guide recommends."),
    (r"Path to Xcode\.xip|Darwin SDK is (out of date|incompatible)",
     "The iOS SDK is missing or outdated",
     "Open Setup and choose your Xcode .xip next to iOS SDK."),
    (r"NSPOSIXErrorDomain Code=1\b|Code=513",
     "Linux may not change files in that folder",
     "Move the project to another folder, for example C:\\Apps, add it again on the Projects page and build once more."),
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
