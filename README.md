# Lumen

**[Português do Brasil](README.pt-BR.md)** · [Build guide](docs/BUILD.md) · [Contributing](CONTRIBUTING.md) · [Roadmap](ROADMAP.md) · [GPL v3](LICENSE)

Lumen coordinates the lights on a PC, the round LCD on a Lian Li UNI FAN SL Wireless LCD 120 and the 104 keys of a Redragon K580PRO. An Artemis profile or a foreground app can change all three together. A separate, optional Windows service handles CPU fan control.

![Example layout with four independent fan LED strips, two memory modules and a case strip](docs/gabinete.svg)

## Try it without hardware

Use Python 3.11 or newer with Tk. The preview runs locally, with no administrator rights, account, private media kit or connected hardware. It reads the same RGB tracks and keyboard geometry as the Windows client. The LCD uses simulated CPU values.

```sh
git clone https://github.com/reilouco/Lumen.git
cd Lumen
python simulator.py
```

Choose **Prisma**, press **Pause** and click a key or a case light to inspect its RGB value. Change the effect or brightness while paused to compare the same instant. To build a portable Python archive, run `python build.py` and then `python build/Lumen.pyz`.

## What you can work on

| Area | Start here |
| --- | --- |
| Cabinet lighting | [40 independent fan LEDs](Aplicativo/slstudio/geometry.py), 24 RAM lights and 20 strip lights in the example layout. [Artemis plugins](src/Artemis/) exchange per-LED colors. |
| Keyboard | [Scene selection and rendering](Aplicativo/slstudio/vata_cenas.py), per-key lighting, app profiles, wireless sleep and macros. |
| LCD | [Live instruments](Aplicativo/slstudio/instruments.py), [gallery](Aplicativo/slstudio/library.py), original [mascot](arte/Arte%20do%20mascote.md) and [USB transport](src/LCD/). |
| Integrations | [Spotify](Aplicativo/slstudio/spotify.py), [Home Assistant via MQTT](Aplicativo/slstudio/casa_mqtt.py), [scheduled rest](Aplicativo/slstudio/repouso.py) and [events](Aplicativo/slstudio/vida.py). |
| Cooling | [CPU sensor selection](src/Termica/Comum/Selecao.cs), [Núcleo SL](src/Termica/Nucleo/) and [safety review](SECURITY.md). |

## Windows client and hardware

The desktop sources are based on **Lumen 0.1.6 and Núcleo SL R15**, for Windows x64. The [build guide](docs/BUILD.md) covers the Python client, .NET projects, native helpers and optional Artemis plugins. The public build uses source files and public dependencies. The private MSI, its recovery image, licensed media and previously approved service binaries are separate. A fresh clone will not reproduce every gallery item in the [reference manual in Portuguese](docs/Manual.pdf).

**Cooling changes require separate review.** Building the project does not install a service or take control of a fan. Keep the existing cooling configuration in place during development. A simulated reading or a successful build cannot establish that a given computer can safely hand over CPU cooling. See [the review policy](SECURITY.md) and [historical validation notes](docs/Validacao.md).

## Join the project

[Report a bug](https://github.com/reilouco/Lumen/issues/new?template=bug.yml) · [Suggest a feature](https://github.com/reilouco/Lumen/issues/new?template=feature.yml) · [Browse issues](https://github.com/reilouco/Lumen/issues)

English and Portuguese are welcome. Pick a [roadmap item](ROADMAP.md), fork the repository and send a focused pull request. You can help with effects, documentation, translations, layout support or simulations without owning a fan.

Original project material is licensed under **[GNU GPL version 3 only](COPYING.md)**. [Third-party notices and artwork provenance](THIRD_PARTY.md) apply separately. Lumen is an independent project.
