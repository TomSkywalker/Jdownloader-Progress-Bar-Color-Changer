# JDownloader Progress Bar Color Changer

Customize the download progress bar color in **JDownloader 2** using your own RGB/HEX color.

This project patches `JDownloader.jar` to change the progress bar color displayed in JDownloader's download table.

## Features

- 🎨 Set any custom HEX color.
- 🖥️ Supports the latest JDownloader renderer structure targeted by the patcher.
- 🔄 Change the color again by running the script with a different HEX value.
- 💾 Automatically creates a timestamped backup of the original JAR.
- 🛡️ Validates the modified JAR before replacing the original.
- ⚡ Simple PowerShell interface.
- 🐍 Uses Python 3 for Java bytecode modification.
- ❌ Refuses to patch unexpected bytecode rather than blindly modifying the JAR.

## Requirements

- Windows 10 / Windows 11
- JDownloader 2
- Python 3
- Administrator privileges
- JDownloader must be completely closed before patching.

## Installation

1. Download both script files from this repository:
   - `Change-JDownloaderProgressColor-LATEST.ps1`
   - `Change-JDownloaderProgressColor.py`
2. Place both files in the same folder.
3. Make sure Python 3 is installed and accessible through `py` or `python`.
4. Close JDownloader completely, including its system tray process.

## Usage

Open PowerShell **as Administrator**, navigate to the JDownloader installation directory and run:

```powershell
& "C:\Program Files\JDownloader\Change-JDownloaderProgressColor-fixed.ps1" "#FFB74D"
```

Replace `#35A7FF` with your preferred HEX color.

### Examples

| Color | HEX |
|---|---|
| Blue | `#35A7FF` |
| Green | `#00FF00` |
| Red | `#FF0000` |
| Purple | `#9932CC` |
| Orange | `#FF8C00` |
| White | `#FFFFFF` |
| Cyan | `#00FFFF` |

### Custom JDownloader installation directory

If JDownloader is installed somewhere other than the default directory:

```powershell
.\Change-JDownloaderProgressColor-LATEST.ps1 -Color "#35A7FF" -JdDir "D:\JDownloader"
```

## How It Works

The Python patcher modifies the Java bytecode of:

```text
org/appwork/swing/exttable/renderercomponents/RendererProgressBar.class
```

It injects instructions into the renderer constructor to set the desired foreground color using Java's `java.awt.Color`.

The patcher:

1. Opens `JDownloader.jar`.
2. Locates the progress bar renderer class.
3. Checks the expected constructor bytecode.
4. Injects the custom RGB color.
5. Rebuilds the JAR.
6. Validates the resulting archive.
7. Creates a timestamped backup.
8. Replaces the original JAR.

## Backups and Restoration

Before replacing the original JAR, the script creates a backup:

```text
JDownloader.jar.bak-color-YYYYMMDD-HHMMSS
```

To restore the original JAR:

1. Close JDownloader.
2. Rename the current `JDownloader.jar` to something like `JDownloader-patched.jar`.
3. Rename your backup to `JDownloader.jar`.

Alternatively, use the original backup created before the first patch.

## Troubleshooting

### Access denied / PermissionError

Make sure:
- JDownloader is completely closed.
- PowerShell is running as Administrator.
- No other process is accessing `JDownloader.jar`.

### Python not found

Install Python 3 and ensure the Python launcher (`py`) or `python.exe` is available in PATH.

### Unsupported renderer bytecode

JDownloader updates can change Java bytecode structures. The patcher checks the expected constructor instructions and refuses to modify an unexpected structure.

A future JDownloader update may require adapting the patcher.

### Changes are not visible

Restart JDownloader after successfully applying the patch.

A JDownloader update may replace the modified JAR, requiring the patch to be applied again.

## Disclaimer

This project is an unofficial modification for JDownloader 2.

- Use at your own risk.
- Always keep a backup of your original JAR.
- The modification may be overwritten by JDownloader updates.
- No affiliation with or endorsement by JDownloader or AppWork GmbH is implied.

## License

MIT License (see `LICENSE`).

---

**Enjoy customizing your JDownloader progress bar!**
