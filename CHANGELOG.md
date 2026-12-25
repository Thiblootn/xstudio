# Changelog

## 0.3.6 (beta)

- Fixed: an Xcode .xip or a project on a USB drive failed with *Could not read file or directory*. XStudio now connects that drive to WSL by itself
- Fixed: installing or updating xtool failed when XStudio itself was on such a drive
- Fixed: *You don't have permission* / *Operation not permitted* at the end of a build. On PCs where Linux may not set permissions on the Windows drive, XStudio builds in a Linux folder and puts the finished .ipa in your project
- If a drive still cannot be read, XStudio says so and tells you what to do

## 0.3.5 (beta)

- **Install on iPhone** now tells you when the app is really on your iPhone. Keep the iPhone on its cable to see it

## 0.3.4 (beta)

- The download buttons on the Setup page are now always visible, also for finished steps
- A step that has to wait for another one shows a greyed-out button instead of none

## 0.3.3 (beta)

- Setup shows one big button for the next thing you need, and says what each part is and how it gets installed
- **Show downloads** on the Setup page lists the install buttons for finished steps too
- AltServer downloads directly, instead of opening its website
- Fixed: scrolling through Settings could change *Where xtool runs* by accident, after which building failed. XStudio now repairs that setting by itself

## 0.3.2 (beta)

- Update xtool button, so a future xtool fix for the Apple login (-29004) is one click away
- The Advanced page is clearer that you do not need it for installing on your iPhone

## 0.3.1 (beta)

First public version.

- Setup page that checks WSL, Swift, xtool, the iOS SDK, iTunes and AltServer, with a button for each missing part
- Repair scripts for two problems that stop beginners: WSL that cannot start, and a missing iPhone driver
- Create apps, set the bundle ID and choose an app icon
- Build an .ipa and hand it to AltServer in a few clicks
- Plain explanations for common errors
- Update button that verifies each download before it installs
