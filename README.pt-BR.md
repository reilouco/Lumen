# Lumen

**[English](README.md)** · [Como compilar](docs/Compilar.md) · [Contribuir](CONTRIBUTING.md#português) · [Plano de desenvolvimento](ROADMAP.md) · [GPL v3](LICENSE)

O Lumen sincroniza a iluminação do computador, o visor circular da Lian Li UNI FAN SL Wireless LCD 120 e as 104 teclas do Redragon K580PRO. Você pode vincular os três a um perfil do Artemis ou ao aplicativo em primeiro plano. Um serviço opcional do Windows cuida da rotação da fan da CPU.

![Exemplo com quatro fileiras independentes da fan, duas memórias e a fita de LEDs](docs/gabinete.svg)

## Experimente sem os dispositivos

Use Python 3.11 ou superior com Tk. A prévia roda localmente, sem acesso aos periféricos, conta, kit privado ou permissão de administrador. Ela usa os mesmos dados de iluminação e o mesmo mapa de teclas do cliente Windows. Os valores da CPU no LCD são simulados.

```sh
git clone https://github.com/reilouco/Lumen.git
cd Lumen
python simulator.py --lang pt
```

Escolha **Prisma**, clique em **Pausar** e selecione uma tecla ou um LED para ver a cor RGB. Mude o brilho ou o efeito para comparar o mesmo instante. Para gerar o arquivo portátil, execute `python build.py` e abra com `python build/Lumen.pyz --lang pt`.

## Onde contribuir

| Área | Comece por aqui |
| --- | --- |
| Gabinete | [40 LEDs independentes da fan](Aplicativo/slstudio/geometry.py), 24 das memórias e 20 da fita na montagem de exemplo. Os [plugins do Artemis](src/Artemis/) trocam as cores por LED. |
| Teclado | [Escolha e desenho das cenas](Aplicativo/slstudio/vata_cenas.py), efeitos por tecla, regras por aplicativo, repouso sem fio e macros. |
| LCD | [Indicadores ao vivo](Aplicativo/slstudio/instruments.py), [galeria](Aplicativo/slstudio/library.py), [mascote](arte/Arte%20do%20mascote.md) e [saída USB](src/LCD/). |
| Integrações | [Spotify](Aplicativo/slstudio/spotify.py), [Home Assistant via MQTT](Aplicativo/slstudio/casa_mqtt.py), [repouso programado](Aplicativo/slstudio/repouso.py) e [eventos](Aplicativo/slstudio/vida.py). |
| Refrigeração | [Seleção do sensor de CPU](src/Termica/Comum/Selecao.cs), [Núcleo SL](src/Termica/Nucleo/) e [política de revisão](SECURITY.md). |

## Cliente Windows e componentes físicos

A base é o **Lumen 0.1.6 com Núcleo SL R15**, para Windows x64. O [guia de compilação](docs/Compilar.md) cobre o cliente Python, os projetos .NET, os auxiliares nativos e os plugins opcionais do Artemis. A compilação pública usa os fontes e dependências públicas. O MSI privado, a imagem de recuperação, as mídias com restrições e os serviços anteriormente aprovados ficam de fora. Por isso, parte do catálogo do [manual de referência](docs/Manual.pdf) depende da distribuição original.

**Alterações de refrigeração exigem revisão específica.** A compilação não instala serviço nem assume a rotação da fan. Preserve a refrigeração existente durante o desenvolvimento. Uma simulação ou compilação bem-sucedida não comprova que é seguro transferir esse controle no seu PC. Consulte a [política de revisão](SECURITY.md) e os [resultados históricos](docs/Validacao.md).

## Participe

[Relatar uma falha](https://github.com/reilouco/Lumen/issues/new?template=bug.yml) · [Sugerir um recurso](https://github.com/reilouco/Lumen/issues/new?template=feature.yml) · [Ver as discussões em Issues](https://github.com/reilouco/Lumen/issues)

Aceitamos contribuições em português e inglês. Escolha um item do [plano de desenvolvimento](ROADMAP.md), crie um fork e abra um pull request. Dá para ajudar com efeitos, documentação, traduções, layouts e simulações mesmo sem os dispositivos.

O material original do projeto segue a **[GNU GPL versão 3 somente](COPYING.md)**. Consulte os [avisos de terceiros e a origem das artes](THIRD_PARTY.md). O Lumen é um projeto independente.
