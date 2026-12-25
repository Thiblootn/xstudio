# Security

Please report a vulnerability privately through **Security > Report a vulnerability** on GitHub, not in a public issue.

What XStudio does and does not do:

- It never asks for, sees or stores your Apple ID password. You type it in AltServer or in an xtool terminal.
- It sends no usage data. Its only own network request is the update check on GitHub, which you can turn off in Settings.
- Updates install only after you click, and only when the file matches the SHA-256 checksum that GitHub publishes for it.
- After **Install on iPhone** it asks your iPhone, over the cable and through the iTunes service, whether your app is on it. Only your own app is looked up in the answer, nothing is changed and nothing leaves your PC.
- The repair scripts ask for administrator rights. You can read them in `xstudio/assets` first.
- Installers are not code-signed yet.
