# Build Lumen from source

[Português](Compilar.md) · [Home](../README.md) · [Architecture](Arquitetura.md) · [Third-party notices](../THIRD_PARTY.md)

Run these commands from a new checkout. The default target works without the private kit, an installer, administrator access or any devices. The desktop and hardware projects are separate opt-in targets. Building them does not register services, install drivers, upload images or write to device memory.

## 1. Lighting simulator

Use Python 3.11+ with Tk and a graphical desktop. The preview needs no pip packages. If Tk is missing, use a Python installation with Tcl/Tk support.

```sh
python simulator.py
python build.py
python build/Lumen.pyz
```

The first command launches the source directly. Close the preview before the next command. The last two build and open the portable application. The archive includes a small allowlist of modules, the lighting table and license files. It still needs Python with Tk. Pass `--lang pt` to either launch command to use Portuguese.

The preview shows 40 fan, 24 RAM and 20 case strip pixels plus a 104-key keyboard. Pause, select an individual light and change the effect or brightness. The LCD dial uses generated CPU samples. No sensor, audio, keyboard input monitoring, MQTT, Artemis connection or USB driver is started.

## 2. Windows desktop sources

Use 64-bit CPython 3.14 with Tk on Windows x64. These commands create an isolated environment, obtain the dependencies and compile the client modules. No activation script is needed.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt
.\.venv\Scripts\python.exe build.py --client
```

The output in `build/desktop/Aplicativo` contains source, Python bytecode and the files listed in [desktop-files.txt](../ferramentas/desktop-files.txt). Add any new desktop resources to that list. Move the previous `build/desktop` directory out of the way before rebuilding. To stage the optional Paho MQTT and JPEG XL wheels too, use `--client --wheels` **instead of** `--client`. The download uses explicit PyPI hashes and stops on a mismatch. The dependencies installed in the virtual environment remain separate from the output.

[The desktop entry point](../Aplicativo/Lumen.pyw) is the real Windows client. It may read local profiles and communicate with installed services. Use the simulator if you want to avoid device access. The staged client does not include historical media, the recovery image, manufacturer files or approved binaries. Some legacy gallery items, help links and hardware integrations therefore require additional components. It is not a replacement installer.

## 3. Managed code

On Windows x64 install the [.NET 10 SDK](https://dotnet.microsoft.com/download/dotnet/10.0). Run one of the following from the repository root.

```powershell
python build.py --dotnet
python build.py --artemis "C:\Program Files\Artemis"
python ferramentas/compilar.py --termica
```

The first command builds the simulator and the default set of managed projects, including LCD, thermal and Forja sources. The second includes the five Artemis projects. Point it at an [Artemis](https://github.com/Artemis-RGB/Artemis) installation with `Artemis.Core.dll` and the referenced dependencies. Plugin manifests target 1.2026.1127.3 or later. The third builds just the thermal projects. Output goes to each project's `bin/Release`. Restore uses NuGet and existing lockfiles. The first restore requires public network access or an appropriate local NuGet feed.

### Native helpers

Use an x64 Developer PowerShell for Visual Studio 2022 with the C++ toolchain, Windows SDK and C++/WinRT.

```powershell
.\ferramentas\nativos.ps1
```

The five outputs go to `build/nativos`. The script does not copy them into an installed client. A local build has its own identity. Do not edit checksums or overwrite installed files to force acceptance. See [the review policy](../SECURITY.md).

## 4. Optional contributor checks

Run only the checks relevant to your change. These commands are separate from the default build. The first two use synthetic keyboard data and the Python environment above. The last builds the managed projects and runs two in-memory exercises on Windows.

```powershell
.\.venv\Scripts\python.exe -I -B -X utf8 ferramentas/verificar_cliente.py
.\.venv\Scripts\python.exe -I -B -X utf8 testes/Teclado/revisao.py
python ferramentas/compilar.py --provas
```

Several historical scripts target previous installations. Avoid blanket discovery. [Recorded results](Validacao.md) are for the reference distribution.

## Lighting data

[partituras.rgb](../Aplicativo/slstudio/partituras.rgb) is the editable data table shared by the client and the Artemis plugin. It stores a little-endian `LFX1` header, frame rate and track count. Each track starts with a 32-bit frame count, three RGB colors and three padding bytes. Each frame has 84 records of six bytes each, with RGB followed by three palette weights. The [reader](../Aplicativo/slstudio/partituras.py) checks dimensions, palette and duration. Preserve track order because existing presets use numeric IDs.

The geometry lives in [geometry.py](../Aplicativo/slstudio/geometry.py) and [vata_mapa.py](../Aplicativo/slstudio/vata_mapa.py). The archived simulator uses the same [per-key renderer](../Aplicativo/slstudio/vata_cenas.py) as the client.
