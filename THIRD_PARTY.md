# Source, artwork and third-party notices

[Português](#português) · [License scope](COPYING.md) · [Full notices](Aplicativo/slstudio/NOTICE.txt)

Lumen is an independent community project. Names of hardware, games, platforms and services identify supported products, imported profile keys or search terms. Their owners have not endorsed this project.

## Code and dependencies

| Material | Origin and terms |
| --- | --- |
| USB LCD transport in `src/LCD/{Tela,Ciclo,Quadros}/Vendor` | [FanLCD source revision](https://github.com/SaLei86/FanLCD/tree/f92b78ba9956f9fe31f01ce4de96d7e545651fc1/src/FanLCD) · [provenance](src/LCD/Tela/Provenance.md) · MIT notices in [Tela](src/LCD/Tela/Vendor/LICENSE.txt), [Ciclo](src/LCD/Ciclo/Vendor/LICENSE.txt) and [Quadros](src/LCD/Quadros/Vendor/LICENSE.txt). Keep them in derived distributions. |
| Wireless lighting and protocol references | [WirelessCanvas RGB](https://github.com/qdellp/wirelesscanvas-rgb), lian-li-linux, [FanControl.LianLi](https://github.com/lewisgibson/FanControl.LianLi), [protocol notes](https://github.com/RobAnon/lianli-signalrgb-bridge/blob/main/docs/PROTOCOL.md) and [TinyUZ](https://github.com/sisong/tinyuz). See [retained credits and MIT notices](Aplicativo/slstudio/NOTICE.txt). |
| Temperature sensors | [LibreHardwareMonitorLib](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/tree/3d331e3370efb858411f19511373eff65a218701) 0.9.6, [MPL 2.0](https://www.mozilla.org/MPL/2.0/). See [NuGet lockfile](src/Termica/Nucleo/packages.lock.json). [PawnIO](https://pawnio.eu/) is an external driver. |
| Managed code and plugins | [.NET runtime sources](https://github.com/dotnet/runtime), System.ServiceProcess.ServiceController and [Artemis](https://github.com/Artemis-RGB/Artemis). The optional plugin builds reference the user's local Artemis assemblies. |
| Windows desktop client | [Python dependencies](requirements.txt) and the standard Tk interface. [Eclipse Paho MQTT](https://github.com/eclipse-paho/paho.mqtt.python/tree/v2.1.0) carries the Eclipse Distribution License included in the notices. The optional JPEG XL wheels are listed in [jxl.txt](ferramentas/jxl.txt). [resvg notice](Aplicativo/slstudio/bin/resvg-LICENSE.txt). |
| Video encoding | [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg) obtains an FFmpeg build as a Python dependency. Check the [terms for the specific build](https://ffmpeg.org/legal.html) before distributing binaries. |

The repository ships no manufacturer installer, firmware, drivers, third-party runtime, DLL or wheel. Dependency terms remain applicable when you fetch or distribute those components separately.

## Art inventory

The public tree contains these documented project assets and their editable sources.

- [Arena SL](arte/Arena/Fontes.md) and [Forja 93](arte/Forja/Fontes.md) have original generated sprite sheets, production notes and rendering code.
- [Mascot gestures](arte/Arte%20do%20mascote.md) document the original character designs and their generation. The gallery of reference animations is separate.
- [Lighting tracks](Aplicativo/slstudio/partituras.py) use a project-specific table of per-pixel colors and palette weights. The `.rgb` resource contains no audio. [Format notes](docs/BUILD.md#lighting-data).
- The illustrated [reference manual](docs/Manual.pdf) and [editable source](docs/fonte/) document a separate distribution. Its installation instructions and results apply to that distribution.

Pre-rendered themed videos, franchise-specific production materials, third-party logos for the LCD, private reference images, music, album covers, user photos, exported profiles and the local distribution kit are excluded. Some legacy scene names and checksums remain as compatibility metadata. A name or checksum does not supply the media or permission to distribute it.

## Português

Os arquivos originais do Lumen seguem a [GPL v3](COPYING.md). Preserve os termos e os créditos de terceiros indicados acima. O código de transporte do LCD mantém os avisos MIT nas três variantes. A biblioteca de sensores é restaurada pelo NuGet. As dependências opcionais têm licenças próprias.

As pranchas originais de Arena, Forja e do mascote têm notas de produção, incluindo o uso de geração de imagens. A tabela RGB guarda cores e pesos de paleta. Os vídeos de franquias, logos do fabricante, materiais de referência sem autorização de redistribuição, músicas, capas de álbuns, fotografias pessoais e o kit privado ficam de fora. Alguns nomes e hashes de cenas permanecem no código para reconhecer bibliotecas existentes.

Para contribuir com mídia, descreva a autoria, a origem e os direitos de redistribuição e modificação. Inclua o material editável. Um link para uma imagem encontrada na internet ou uma cópia instalada localmente não comprova esses direitos.
