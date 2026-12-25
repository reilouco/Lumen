# Compilar o Lumen a partir do GitHub

[English](BUILD.md) · [Início](../README.pt-BR.md) · [Arquitetura](Arquitetura.md) · [Avisos de terceiros](../THIRD_PARTY.md)

Abra um terminal na raiz do clone. O alvo padrão funciona sem o kit privado, o MSI, acesso de administrador ou periféricos. As etapas do cliente e dos componentes nativos são opcionais. A compilação não instala serviço nem driver, não envia imagem ao LCD e não grava no teclado.

## 1. Simulador

Use Python 3.11 ou superior com Tk e uma área de trabalho gráfica. A prévia usa apenas a biblioteca padrão.

```sh
python simulator.py --lang pt
python build.py
python build/Lumen.pyz --lang pt
```

O primeiro comando abre diretamente o código da prévia. Feche a janela antes de prosseguir. Os dois últimos geram e abrem o arquivo portátil. O `.pyz` inclui os módulos de renderização, a tabela de luzes e as licenças. Para abri-lo em outro PC, também é preciso ter Python com Tk.

A prévia desenha 40 pontos da fan, 24 das memórias, 20 da fita e 104 teclas. Pause a cena, selecione uma luz e experimente mudar o brilho ou o efeito. O indicador de CPU usa valores fictícios. O simulador não lê sensores, áudio ou digitação, nem se conecta ao Artemis, MQTT ou USB.

## 2. Cliente Windows

Use Windows x64 e CPython 3.14 de 64 bits com Tk. Crie o ambiente, baixe as dependências e compile os módulos do cliente.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt
.\.venv\Scripts\python.exe build.py --client
```

A saída em `build/desktop/Aplicativo` contém fontes, bytecode e recursos da [lista de arquivos](../ferramentas/desktop-files.txt). Inclua módulos novos nessa lista. Para recompilar, mova a saída anterior para outro local. Se precisar dos pacotes opcionais Paho MQTT e JPEG XL, substitua `--client` por `--client --wheels`. A transferência do PyPI confere os hashes dos pacotes. O ambiente virtual fica separado da saída.

[Lumen.pyw](../Aplicativo/Lumen.pyw) é a entrada do cliente real. Ele pode ler perfis locais e se comunicar com serviços instalados. Quem deseja trabalhar sem interação com o PC deve usar o simulador. O cliente compilado fica sem as mídias históricas, a imagem de recuperação, os arquivos do fabricante e os binários aprovados na instalação anterior. Alguns itens da galeria, links de ajuda e funções físicas dependem desses componentes. Esse diretório não substitui o MSI.

## 3. Projetos .NET

Instale o [SDK .NET 10](https://dotnet.microsoft.com/download/dotnet/10.0) no Windows x64. Escolha um dos comandos.

```powershell
python build.py --dotnet
python build.py --artemis "C:\Program Files\Artemis"
python ferramentas/compilar.py --termica
```

O primeiro compila o simulador e os projetos padrão, incluindo LCD, Núcleo e Forja. O segundo acrescenta cinco projetos do Artemis e usa o diretório que contém `Artemis.Core.dll`. Os manifestos pedem Artemis 1.2026.1127.3 ou superior. O terceiro compila somente a parte térmica. As saídas ficam em `bin/Release` de cada projeto. A primeira restauração usa o NuGet ou um repositório local de pacotes.

## 4. Auxiliares nativos

Abra o Developer PowerShell x64 do Visual Studio 2022 com C++, Windows SDK e C++/WinRT.

```powershell
.\ferramentas\nativos.ps1
```

Os cinco módulos ficam em `build/nativos`. O script não copia os arquivos para o programa instalado. Cada nova compilação tem sua identidade. Preserve as verificações de integridade e o serviço que já funciona. Consulte a [política de revisão](../SECURITY.md#português).

## 5. Verificações opcionais para colaboradores

Use somente as que fizerem sentido para a alteração. Os dois primeiros comandos usam dados fictícios do teclado. O terceiro compila os projetos gerenciados e executa duas simulações em memória no Windows.

```powershell
.\.venv\Scripts\python.exe -I -B -X utf8 ferramentas/verificar_cliente.py
.\.venv\Scripts\python.exe -I -B -X utf8 testes/Teclado/revisao.py
python ferramentas/compilar.py --provas
```

Alguns scripts históricos dependem de instalações anteriores. Evite executar toda a árvore de uma vez. Os [resultados anteriores](Validacao.md) e o [manual](Manual.pdf) descrevem a distribuição de referência. Os comandos deste guia valem para o clone público.

## Onde editar os efeitos

O [formato das faixas RGB](BUILD.md#lighting-data) é compartilhado com o plugin do Artemis. Cada ponto guarda uma cor e três pesos de paleta. Preserve a ordem das faixas porque os perfis salvos usam identificadores numéricos. O [mapa da fan](../Aplicativo/slstudio/geometry.py) e o [mapa do teclado](../Aplicativo/slstudio/vata_mapa.py) ficam separados da [renderização por tecla](../Aplicativo/slstudio/vata_cenas.py).
