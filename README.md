<p align="center"><img src="docs/logo.png" width="96" alt=""></p>
<h1 align="center">XStudio</h1>
<p align="center">Build iPhone apps on Windows and run them on your own iPhone. No Mac needed.</p>
<p align="center">
  <a href="../../releases/latest"><b>Download for Windows</b></a> ·
  <a href="#install">Install</a> ·
  <a href="#problems">Problems</a> ·
  <a href="CONTRIBUTING.md">Contribute</a>
</p>

![The Build page after a successful build](docs/build.png)

XStudio is a free, open-source Windows app around [xtool](https://github.com/xtool-org/xtool). xtool does the building. XStudio takes care of the rest: it checks your PC, installs what is missing, builds your app and helps you put it on your iPhone.

> [!NOTE]
> **This is a beta.** It has been used from start to finish on one Windows 11 PC with an iPhone 16 Pro Max on iOS 26. It should work on other PCs, but yours may bring up something new. [Tell us](../../issues/new/choose) if it does.

## What it does

- **Checks your PC** and gives you a button for every missing part
- **Creates a working SwiftUI app** that you can edit in any editor
- **Sets the app icon** from any PNG or JPG
- **Builds an `.ipa`** and hands it to AltServer
- **Explains errors** in plain words
- **Updates itself** when you click Update

## What you need

- Windows 10 (2004 or newer) or Windows 11, 64-bit, with virtualization turned on
- About 20 GB of free space on `C:`
- An Apple ID. A free one is enough
- An iPhone on iOS 17 or newer, and a cable

## Install

1. Download **`XStudio-Setup.exe`** from the [latest release](../../releases/latest) and run it. You do not need administrator rights.
2. Open XStudio. The **Setup** page checks your PC and has a button for everything that is missing.

The installer contains XStudio itself. The other parts are too big, or may not be redistributed, so Setup gets them for you:

| Part | How it gets on your PC |
|---|---|
| WSL with Ubuntu | **Install** button |
| Swift and xtool | **Install** button |
| iOS SDK | **Download Xcode** opens Apple's site, where you sign in yourself. Then **Choose .xip** |
| iTunes | **Install** button |
| AltServer | **Download AltServer** button, then run the setup in the zip |

![The Setup page](docs/setup.png)

Setup takes a while the first time. Xcode is a download of about 2 GB from Apple, and you have to sign in there yourself. You only need the `.xip` file, not a Mac.

**Windows shows a blue warning?** The installer is not code-signed yet, so SmartScreen does not know it. Compare the file with `SHA256SUMS.txt` in the release if you want to be sure, then choose **More info > Run anyway**.

## Your first app

1. **Projects > New app**, and choose a name and a folder.
2. Edit `Sources/<name>/ContentView.swift` in your editor.
3. **Install on iPhone**. XStudio builds the app and shows the remaining steps for AltServer.
4. The first time, your iPhone asks you to trust your Apple ID and to turn on Developer Mode.

## Good to know

- With a free Apple ID an app runs for **7 days**, and you can have 3 of these apps at a time. Install again to renew. These are Apple's limits.
- XStudio does not publish to the App Store.
- There is no iPhone simulator and no visual editor.
- Consider a separate Apple ID. AltServer and xtool use private Apple interfaces to sign apps.

## Problems

| What you see | What to do |
|---|---|
| WSL does not start (`HCS/ERROR_NOT_FOUND`) | **Setup > Repair**. Often the *Microsoft Virtual Drive Enumerator* was turned off by a tweak guide |
| iTunes does not see the iPhone | **Setup > Install driver**, then restart Windows |
| `-29004` or *environment mismatch* in xtool | Apple refused the login. Use **Install on iPhone** (AltServer) instead |
| *SDK is not supported by the compiler* | Your Xcode and Swift versions do not match. Use the Xcode version from the [xtool guide](https://xtool.sh) |
| The app does not open after a week | The free signature expired. Install it again |

Reports of the repair tools are in `%APPDATA%\XStudio`.

<details>
<summary><b>Let xtool install to the iPhone without AltServer</b></summary>

This needs a working Apple login in xtool and [usbipd](https://learn.microsoft.com/windows/wsl/connect-usb). In PowerShell as administrator:

```powershell
winget install --interactive --exact dorssel.usbipd-win
usbipd list
usbipd bind --busid <BUSID>
usbipd attach --wsl --busid <BUSID>
```

Then use **Advanced > Refresh** and **Build and run**. While the iPhone is attached to WSL, iTunes and AltServer cannot see it.
</details>

## Privacy

XStudio never sees your Apple password and sends no usage data. More in [SECURITY.md](SECURITY.md).

## Credits

- [xtool](https://github.com/xtool-org/xtool) by Kabir Oberai and contributors makes all of this possible
- [AltStore](https://altstore.io) signs and installs the apps
- Built with [Qt for Python](https://doc.qt.io/qtforpython-6/)

XStudio is an independent project. It is not affiliated with or endorsed by Apple, xtool or AltStore. Xcode, iPhone and iTunes are trademarks of Apple Inc.

[MIT License](LICENSE)
