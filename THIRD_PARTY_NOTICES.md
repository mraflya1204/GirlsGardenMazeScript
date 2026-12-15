# Third-party notices

R.A.M.I. uses the third-party software and fonts below. Each item keeps its own licence.
The licence in `LICENSE` does not apply to them.

## Bundled in the Windows release

| Component | Use in R.A.M.I. | Licence |
|---|---|---|
| [Python](https://www.python.org/) | Runs the bot | Python Software Foundation License |
| [OpenCV](https://opencv.org/) (`opencv-python-headless`) | Image matching | Apache License 2.0 (wheel: MIT) |
| [NumPy](https://numpy.org/) | Image data | BSD 3-Clause |
| [PyYAML](https://pyyaml.org/) | Reads the files in `config/` | MIT |
| [pytesseract](https://github.com/madmaze/pytesseract) | Calls Tesseract | Apache License 2.0 |
| [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) (UB Mannheim build) | Reads text on screen | Apache License 2.0 (its DLLs have their own licences) |
| [PyInstaller](https://pyinstaller.org/) bootloader | Starts `rami-bot.exe` | GPL 2.0 with the PyInstaller bootloader exception |
| [Tauri](https://tauri.app/) and its plugins | The window (`RAMI.exe`) | MIT or Apache License 2.0 |
| [Svelte](https://svelte.dev/) | The window's interface | MIT |
| Rust crates (`serde`, `serde_json`, `regex`, `chrono`, `base64`) | The window | MIT or Apache License 2.0 |
| Microsoft Edge WebView2 | Shows the window (part of Windows, not bundled) | Microsoft software licence |

## Fonts

| Font | Licence |
|---|---|
| M PLUS Rounded 1c | SIL Open Font License 1.1 (`assets/fonts/OFL-MPLUSRounded1c.txt`) |
| Mochiy Pop One | SIL Open Font License 1.1 (`assets/fonts/OFL-MochiyPopOne.txt`) |

## Techniques

The Windows touch input uses the "AnchoredTouch" technique described by
[MaaFramework](https://github.com/MaaXYZ/MaaFramework). No MaaFramework code is included.

## Game material

Muv-Luv Girls Garden X, its names, characters, images and other material belong to their owners.
The images in `templates/` are crops of the game's screens. R.A.M.I. claims no rights to them.
