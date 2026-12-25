# Matriz de validação da edição 0.1.6

[Compilação](Compilar.md) · [Manual](Manual.pdf) · [Arquitetura](Arquitetura.md)

> Registro histórico da distribuição de referência, com os seus binários e mídias. Esta página não certifica o clone público nem alterações posteriores.

Registro de 25 de dezembro de 2026. A preparação daquela distribuição usou cópias isoladas. Não houve instalação de serviço, acesso exclusivo ao rádio ou alteração dos perfis em uso.

| Conferência | Método | Resultado |
| --- | --- | --- |
| Projetos .NET | SDK 10.0.401 em Release, com as referências locais do Artemis 2 | 16 projetos compilados. |
| Módulos nativos | Visual Studio 2022 x64 e Windows SDK | TintaSL, AtmosferaSL, PulsoSL, SpotifySL e AvisosK580 compilados. |
| Primeira ativação | `ProvasCPU --inicio` | 19.286 verificações em memória, 39 canais, 13 posições, com e sem CPU_FAN. |
| Núcleo | `NucleoSL --autoteste` | 6.883 verificações em memória sem abrir serviços ou dispositivos. |
| Teclado | `ferramentas/verificar_cliente.py` | 104 posições, quatro camadas, 39 modos, 9 datas, 26 efeitos, macros simuladas, recuperação e desfazer. Dados de teste gerados em memória. |
| Teclado 0.1.6 | `testes/Teclado/revisao.py` | Seleção do vínculo ativo e inativo, remoção de vínculo, cancelamento e exclusão de cena, preservação da biblioteca de macros, pausa do Spotify com áudio externo, silêncio e retomada. Interface real com dados e teclado simulados. |
| Cadência | `validar_carga.py` | Cinco padrões de intervalo simulados, mantendo lados independentes, pausa e retomada. |
| RGB e LCD | `validar_fluxo.py` | Em 15,06 s de simulação, 58 de 58 cenas confirmadas, 206 respostas de LCD e nenhuma janela perdida. Foram calculados 31,93 FPS confirmados em movimento. |
| Reconstrução completa | Cliente do Git + kit de dependências + WiX 5.0.2 | 3.584 arquivos conferidos na imagem e novamente após extração dos nove CABs do MSI de teste. |
| Documentação | Extração textual, renderização e navegação offline | 29 páginas em PDF, índice clicável, marcadores, busca e HTML responsivo verificado em 320, 390, 768, 970 e 1.440 px. |

A conferência de integridade atesta o conteúdo da edição de referência. Os executáveis que acabaram de ser compilados ficaram separados do conjunto de referência. Não foi feita uma nova instalação para testar o código recompilado.

## Evidências de uso anteriores à exportação

A estação de referência usa Ryzen 5 5500, SL Wireless LCD 120, dongle V1 e USB do LCD. O Núcleo SL estava em execução automática e os dois serviços instalados do L-Connect estavam desativados. A leitura supervisionada identificou o par já existente em cerca de 1,34 segundo. O modo com CPU_FAN foi retomado.

A separação dos lados e a volta ao perfil anterior foram observadas durante uma cena de movimento. O K580PRO também mostrou os mapas de teste no cabo e em 2,4 GHz. O usuário observou a retomada do repouso sem fio após uma tecla.

## Pendências que uma validação futura precisa distinguir

- Partida a frio e entrada no Windows após remover o L-Connect de fato.
- Primeira configuração em uma máquina recém-formatada e comprovação com outra CPU física, especialmente Intel.
- Recuperação do pareamento de um receptor originalmente livre. Identificar um par já formado não valida esse caso.
- Cadência sob saturação prolongada da CPU e frequência exibida pela iluminação física. Um contador USB ou uma simulação não mede a luz com um sensor óptico.
- Outros controladores, múltiplas fans ou outros layouts de teclado.

Os testes antigos em `testes/SLStudio`, `testes/SLGuard` e partes dos utilitários de laboratório descrevem revisões anteriores. Alguns dependem de artefatos descartáveis do desenvolvimento ou do hardware. Execute as provas identificadas em [Compilar.md](Compilar.md) em vez de executar todos os scripts da árvore indiscriminadamente.
