# Arquitetura do Lumen

[Início](../README.md) · [Manual](Manual.pdf) · [Validação](Validacao.md)

> Mapa do cliente completo. O simulador público usa somente os módulos de renderização e a janela local. Veja [como compilar](Compilar.md).

## Fluxo em execução

```mermaid
flowchart LR
    A["Artemis 2"] --> P["Plugins SL e K580"]
    P --> C["Lumen na sessão do Windows"]
    A --> O["OpenRGB"]
    O --> M["RAM e fita"]
    H["Home Assistant"] <--> Q["MQTT"]
    Q <--> C
    C --> V["TelaSL"]
    V --> D["LCD por USB"]
    C --> K["K580PRO por cabo ou receptor"]
    C --> N["Núcleo SL R15"]
    T["Temperatura da CPU"] --> N
    B["PWM da placa via dongle"] --> N
    N --> R["L-Wireless V1"]
    R --> F["Giro e 40 LEDs da SL"]
```

O desenho separa as saídas usadas nesta montagem. Efeitos compartilhados do Lumen também podem chegar ao Artemis pelo plugin. Os controles visuais rodam na conta do usuário. O Núcleo, quando ativado, permanece como serviço do Windows.

## Mapa do código

| Responsabilidade | Arquivo para começar | O que observar |
| --- | --- | --- |
| Entrada e ambiente | [Lumen.cs](../Instalador/Lumen.cs), [Lumen.pyw](../Aplicativo/Lumen.pyw), [ambiente.py](../Aplicativo/ambiente.py) | Seleção do Python, runtimes privados e modo de abertura. |
| Telas e rotas de navegação | [hub.py](../Aplicativo/slstudio/hub.py) | O menu e as páginas internas. As páginas individuais estão em `pages_*.py`. |
| Decisão de cena | [suite.py](../Aplicativo/slstudio/suite.py), [vida.py](../Aplicativo/slstudio/vida.py), [repouso.py](../Aplicativo/slstudio/repouso.py) | Eventos, saída escolhida, festa ativa, horários e alerta térmico. |
| Persistência | [library.py](../Aplicativo/slstudio/library.py), [arquivo.py](../Aplicativo/slstudio/arquivo.py), [restauro.py](../Aplicativo/slstudio/restauro.py) | Biblioteca e mecanismo de recuperação. A rotina de cópias é distinta da exportação. |
| Captura e cadência | [resident.py](../Aplicativo/slstudio/resident.py), [cadencia.py](../Aplicativo/slstudio/cadencia.py), [native_link.py](../Aplicativo/slstudio/native_link.py) | Perfil, mudanças de cor, agrupamento dos quadros e compatibilidade da revisão. |
| Núcleo do serviço | [Program.cs](../src/Termica/Nucleo/Program.cs), [Engine.cs](../src/Termica/Nucleo/Engine.cs), [Thermal.cs](../src/Termica/Nucleo/Thermal.cs) | Entrada, verificações, agendamento de controle e tratamento de perda. |
| Curva | [FanCurve.cs](../src/Termica/Base/NucleoV13/FanCurve.cs), [Progressive.cs](../src/Termica/Nucleo/Progressive.cs) | Limites da curva, patamares e retorno gradual. |
| Sensores | [Selecao.cs](../src/Termica/Comum/Selecao.cs), [Leitor.cs](../src/Termica/Comum/Leitor.cs) | Fonte térmica, validade da leitura e seleção de CPU. |
| Imagem | [display.py](../Aplicativo/slstudio/display.py), [Quadros](../src/LCD/Quadros/) | Produção do quadro, envio USB e recurso de boot. |
| Teclado | [vata_cenas.py](../Aplicativo/slstudio/vata_cenas.py), [vata_sync.py](../Aplicativo/slstudio/vata_sync.py), [vata_memoria.py](../Aplicativo/slstudio/vata_memoria.py) | Decisão de cena, sincronização temporária e gravações explícitas. |
| Home Assistant | [casa.py](../Aplicativo/slstudio/casa.py), [casa_mqtt.py](../Aplicativo/slstudio/casa_mqtt.py) | Disponibilidade, entidades, descoberta e comandos. |

## Regras que devem sobreviver a uma refatoração

- Uma operação de galeria, editor ou teclado não deve assumir o motor. A instalação do aplicativo e a ativação do Núcleo são separadas.
- O cliente deve preservar a geometria por LED. Conciliar quadros de momentos adjacentes só faz sentido para o mesmo ponto e perfil. Somar cores das duas fileiras recriaria o espelhamento.
- A troca de executável é avaliada por saída. Em uma regra apenas de teclado, o LCD e os LEDs do gabinete devem continuar seguindo suas próprias regras.
- Uma festa ou um evento de data e hora suspende o repouso do Lumen enquanto vencer a programação. O repouso interno do teclado sem fio é independente.
- O alerta visual tem configuração própria. O serviço de proteção continua usando a temperatura da CPU mesmo se um modelo de LCD mostrar porcentagem de uso.
- O Lumen pode retomar uma saída interrompida. Uma intervenção posterior do usuário tem prioridade sobre uma solicitação antiga que ainda aguarda conexão.
- O mapa fixo do K580PRO troca na mudança estável da cena. Efeitos animados permanecem temporários para evitar gravações por quadro.
- Mídias, credenciais locais e a prova de controle térmico têm ciclos de vida distintos. Uma importação de biblioteca não transfere o direito de comandar outro grupo físico.

## Revisões e compatibilidade

As pastas `Base/Nucleo`, `Base/NucleoV2` e `Base/NucleoV13` contêm fontes que a R15 ainda compila. O arquivo [Directory.Build.props](../src/Termica/Directory.Build.props) injeta a leitura compartilhada nos projetos. A distribuição de referência fornecia binários de compatibilidade de revisões anteriores fora deste repositório. Eles preservam a identificação de instalações antigas.

Uma nova compilação pode ter outro hash. A prova de uma instalação anterior só vale para o binário e a montagem que foram aprovados naquele PC. Use os fluxos de atualização e ensaio do produto para uma mudança de versão.
