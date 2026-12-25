from livro import *
import livro
livro.group='Recuperação e diagnóstico'

page('copias','Backup e mudança de PC',
 'Escolha o arquivo pelo que você precisa recuperar. O aplicativo, a biblioteca, o pareamento e a autorização do serviço têm funções diferentes.',
 rows('Arquivo ou recurso|O que ele preserva',
 'Instalador .msi|O software e os componentes da edição. Não inclui os seus ajustes particulares.',
 'Biblioteca .slpack|Dados e mídias dos grupos escolhidos, modelos, regras, vínculos e, opcionalmente, progresso e perfis nativos do Artemis.',
 'Perfil .zip do Artemis|Camadas do perfil nativo para importar no Artemis. Arquivos externos podem precisar de cópia e novos caminhos.',
 'Cartão .slid|Ajuda a identificar o grupo físico da SL. Não transfere a curva, a permissão térmica ou as preferências.',
 'Histórico automático|Até três versões válidas por arquivo crítico, no mesmo PC. A recuperação da biblioteca independe da janela e do progresso.')+
 '<h3>Antes de formatar</h3>'+
 check('Em <b>Configurações → Recuperação</b>, use <b>Conferir e salvar</b>. Verifique se o Lumen informa que os arquivos estão íntegros.',
 'Em <b>Configurações → Exportar e importar</b>, escolha <b>Exportar biblioteca…</b>. Com o Artemis disponível, inclua os perfis nativos se quiser levar as camadas.',
 'Em <b>Lumen · Conexões</b>, use <b>Guardar cartão</b> se precisar distinguir a SL de outros receptores.',
 'Guarde o instalador, o pacote, o cartão e as mídias externas em outra unidade. Confira se a cópia abre e se os grupos esperados aparecem.')+
 note('Mantenha os arquivos pessoais fora do GitHub',
 'O pacote exportado não é criptografado. O cartão identifica o seu hardware. Preserve também as macros, imagens pessoais e arquivos de vínculo em um local privado.','warn'),'Backup antes de formatar')

page('restaurar','Recuperar uma instalação',
 'Recupere somente a parte que falhou. Um perfil perdido, uma biblioteca corrompida e um aplicativo que não abre pedem procedimentos diferentes.',
 section('O programa abre, mas uma escolha sumiu',
 'Em <b>Configurações → Recuperação → Recuperar uma versão</b>, selecione o conjunto, compare data e resumo e restaure a versão desejada. As mídias importadas depois da data são preservadas. Ao abrir, o Lumen tenta usar a cópia íntegra mais recente se detectar uma gravação interrompida.')+
 section('O programa não abre',
 'Saia do Lumen pela bandeja se houver uma instância aberta. Procure <b>Restaurar Lumen</b> no menu Iniciar e use <b>Recuperar dados</b> para o conteúdo. Se faltarem arquivos da instalação, execute o MSI e escolha <b>Reparar</b>. Mantenha o serviço da fan funcionando.')+
 '<h3>Depois de instalar em outro Windows</h3>'+
 steps('Configure a SL com a '+go('ativar','aprovação local')+'. Instale os plugins e confira o mapa físico no Artemis. O vínculo térmico anterior não substitui a nova prova.',
 'Em <b>Exportar e importar → Escolher arquivo .slpack…</b>, abra o pacote e revise os grupos. Use <b>Salvar ZIPs do Artemis…</b> e importe-os no próprio Artemis quando aplicável.',
 'Em <b>Vínculos → Atualizar do Artemis</b>, confira nomes e categorias. Resolva correspondências ambíguas antes de <b>Aplicar grupos selecionados</b>.',
 'Confira o perfil, a cena e o teclado. Reconfigure credenciais, permissões e início com o Windows. Para reverter a importação, use <b>Desfazer edição</b> antes de outra alteração ou de sair.')+
 note('Limites da recuperação automática',
 'O histórico tem até três versões válidas por arquivo crítico. Há até 256 MiB para cópias de mídia e até três arquivos isolados, limitados a 32 MiB no total. Os pacotes .slpack exportados por você ficam fora da rotação.'),'Restaurar e importar')

page('falhas','Diagnóstico por sintoma',
 'Comece pelo último componente que funcionou. Faça uma alteração de cada vez e pare quando o comportamento esperado voltar.',
 rows('Sintoma|Primeira ação',
 '<b>Fan parada ou giro incerto</b>|Interrompa a carga. Se a hélice parou, desligue o PC. Com a fan girando, confira <b>Proteção</b> e a leitura da CPU antes de retomar. Não encerre o Núcleo para testar a luz.',
 '<b>Giro em 100%</b>|Veja o PWM da placa, a temperatura e a validade das leituras. Um pedido alto da placa ou a perda de dados confiáveis pode impor o máximo.',
 '<b>LCD congelado</b>|Confira o USB da tela e a saída LCD em <b>Sistema</b>. Espere a tentativa automática de retomada. Quando houver conexão, use <b>Retomar LCD</b> e confira um relógio ou uma animação.',
 '<b>A cena antiga voltou</b>|Revise <b>Aplicar em</b>, o programa em foco, a agenda e o perfil prioritário. Uma escolha temporária termina na troca de perfil ou no fim do prazo.',
 '<b>Fan espelhada ou uniforme</b>|Revise as camadas do Artemis e a orientação das fileiras. Remova a fixação em <b>Editor de LEDs → Retomar automático</b>.',
 '<b>Só RAM e fita apagadas</b>|Confira se aparecem no OpenRGB e se as camadas no Artemis incluem esses dispositivos.',
 '<b>Teclado alternando cores</b>|Confira a origem, o perfil fixo na memória e se o utilitário da Redragon também escreve. No rádio, acorde o teclado com uma tecla.',
 '<b>Entidades indisponíveis</b>|Confira o Lumen na bandeja, o servidor, o certificado, a conta, a porta e a descoberta MQTT.')+
 note('Para investigar sem repetir a falha',
 'Em <b>Sistema → Proteção → Últimas leituras → Última interrupção</b>, anote horário e saída afetada. Uma lacuna significa falta de amostra. Evite publicar os registros brutos. A janela de observação é curta.'),'Diagnóstico por sintoma')

livro.group='Referência técnica'
page('arquitetura','Arquitetura do programa',
 'A interface, o serviço, os plugins e os processos de mídia têm ciclos de vida independentes. Para localizar um problema, identifique primeiro qual processo produz o dado e qual o entrega.',
 rows('Camada|Responsabilidade e ponto de entrada',
 'Cliente do Windows|<code>Lumen.exe</code> inicia <code>Aplicativo/Lumen.pyw</code>. A interface Python/Tk usa <code>slstudio/hub.py</code> para organizar as telas.',
 'Regras e catálogo|<code>suite.py</code>, <code>vida.py</code>, <code>repouso.py</code> e <code>library.py</code> combinam decisões de perfil, evento e saída. <code>resident.py</code> e <code>cadencia.py</code> tratam a entrega visual.',
 'Artemis e LEDs|Os plugins C# representam a SL e o teclado. O cliente processa cores, mapas e efeitos. <code>native_link.py</code> faz a ponte com o serviço.',
 'Núcleo térmico|<code>src/Termica/Nucleo</code> concentra motor, rádio, partida e agendamento. <code>Comum</code> e <code>Canal</code> compartilham leitura e transporte de temperatura.',
 'LCD|<code>display.py</code> envia quadros para o processo <code>TelaSL</code>. As implementações de tela, ciclo, quadros e leitura de imagem estão em <code>src/LCD</code>.',
 'Sensores e efeitos|Cinco componentes C++ em <code>src/Nativos</code> cuidam de áudio, composição, atmosfera, sessão do Spotify e avisos do Windows.',
 'Teclado e casa|Os módulos <code>vata_*</code> tratam o K580PRO. Os módulos <code>casa_*</code> implementam a integração MQTT, seus ajustes e o vínculo com o Artemis.')+
 note('Como as saídas se recuperam',
 'O cliente reavalia a programação após uma interrupção. Se o Núcleo estiver confirmando a conexão, a última escolha pode aguardar até 15 segundos na mesma sessão do LCD. Uma nova sessão ou uma troca de perfil pode invalidar o pedido.','info'),'Componentes do sistema')

page('pastas','Onde ficam os arquivos',
 'Os caminhos abaixo usam variáveis do Windows. Cole o caminho da pasta na barra do Explorador de Arquivos. O diretório do projeto é separado da instalação em uso.',
 '<h3>Windows · instalação por usuário</h3>'+
 code(r'%LOCALAPPDATA%\Programs\Lumen')+
 r'<p>O inicializador fica na raiz. A subpasta <b>Aplicativo</b> contém o cliente, os plugins, as mídias e os runtimes. <b>work\estado-slguard</b> contém o vínculo e os registros locais da instalação MSI.</p>'+
 code(r'%LOCALAPPDATA%\SLStudio\Biblioteca'+'\n'+r'%LOCALAPPDATA%\SLStudio\Recuperacao')+
 '<p>A biblioteca mantém <b>colecao.json</b> e dados pessoais. A recuperação mantém históricos e o cartão, quando salvo ali. Evite substituir arquivos enquanto o cliente estiver gravando.</p>'+
 code(r'%ProgramFiles%\SL Studio Nucleo\NucleoSL.exe')+
 '<p>Local do serviço na instalação de referência. Use <b>Serviços</b> para consultar o caminho efetivo. A remoção do aplicativo e a migração do controlador térmico são operações independentes.</p>'+
 '<h3>Projeto · pasta para desenvolvimento</h3>'+
 rows('Diretório|Conteúdo',
 '<code>Aplicativo/</code>|Cliente Python e dados da interface da edição 0.1.6.',
 '<code>src/</code> e <code>arte/</code>|Fontes do Núcleo, LCD, plugins, componentes nativos e arte editável.',
 '<code>Instalador/</code>|Manifesto da edição, preparação, WiX, inicializador e conferência do MSI.',
 '<code>testes/</code> e <code>ferramentas/</code>|Testes do cliente e utilitários para o desenvolvedor.',
 '<code>docs/</code>|Manual, fonte editável, instruções de compilação e notas de distribuição.')+
 '<p class="fine">O kit local fica ao lado do repositório, fora da árvore do Git. Ele não contém o perfil ativo, macros pessoais ou o pareamento da máquina.</p>','Arquivos e diretórios')

page('compilar','Compilar e conferir',
 'Execute os exemplos em PowerShell na raiz do repositório Lumen. Os comandos geram saídas de desenvolvimento. Nenhum deles ativa a fan ou instala o serviço.',
 section('1   ·   Verificar o cliente',
 'Use Python 3.14 x64. A verificação compara os arquivos do cliente com o catálogo da edição publicada. Faça-a antes de alterar os fontes.')+
 code(r'python -B .\Instalador\preparar.py --somente-fontes')+
 section('2   ·   Compilar os componentes',
 'Com o SDK .NET 10 e acesso às dependências NuGet, use o comando abaixo. Acrescente <b>--artemis</b> com o caminho da instalação do Artemis para incluir seus plugins. As duas provas são simuladas.')+
 code(r'python -B .\ferramentas\compilar.py --provas')+
 '<p>Para os cinco módulos C++, use o Developer PowerShell x64 do Visual Studio 2022 com C++ e Windows SDK.</p>'+
 code(r'.\ferramentas\nativos.ps1')+
 section('3   ·   Reconstituir o MSI de referência',
 'Mantenha a pasta <b>Kit local</b> ao lado do repositório. O primeiro comando usa os binários validados da versão original. O segundo abre o MSI gerado e compara os arquivos incorporados.')+
 code(r'''python -B .\Instalador\preparar.py --wix "..\Kit local\WiX" --montar
python -B .\Instalador\conferir.py''')+
 note('O que a conferência comprova',
 'O alvo é o conteúdo instalado, arquivo por arquivo. Data e metadados podem mudar o hash externo do MSI. Para publicar uma edição com código modificado, gere novos manifestos e valide o hardware de novo. Consulte <b>docs/Compilar.md</b>.','warn'),'Compilar e verificar')

page('evidencia','O que foi verificado',
 'A edição foi conferida em Windows x64, com Ryzen 5 5500 e uma SL Wireless LCD 120. Os resultados de laboratório e as observações físicas têm alcances diferentes.',
 rows('Evidência|Resultado e limite de interpretação',
 'Compilação da cópia|16 projetos .NET, incluindo os plugins e projetos de prova, e cinco módulos C++ compilados em Windows x64.',
 'Simulação da partida|19.286 verificações de primeira ativação, com 39 canais e 13 posições. O autoteste do Núcleo concluiu 6.883 verificações em memória.',
 'Distribuição|3.584 arquivos conferidos por tamanho e SHA-256 após extrair os nove gabinetes do MSI recomposto. Essa prova não exige reinstalar o software.',
 'Identificação no PC|Consulta supervisionada do par existente em cerca de 1,34 s, com seis respostas do receptor e duas do transmissor. O serviço anterior retomou a operação.',
 'Movimento da SL|Uma amostra local registrou 31,92 quadros enviados por segundo e 30,89 com mudança. Houve observação física de lados independentes. Não houve medição óptica de FPS.',
 'Tela e teclado|A amostra registrou 1.555 entregas de LCD em 1.555 tentativas. A iluminação do teclado foi vista por USB e por 2,4 GHz. O repouso sem fio foi observado fisicamente.')+
 section('Limites que ainda importam',
 'A R15 seleciona sensores disponíveis de AMD e Intel. Em AMD Zen procura a leitura adequada de Tctl/Tdie. Em Intel prioriza CPU Package ou a leitura válida mais quente dos núcleos físicos. Três pares de leitura precisam concordar em até 2,5 °C. O ensaio de 36 segundos exige no mínimo 102 leituras e intervalo máximo de 900 ms.')+
 note('Não generalize os números',
 'Faltam testes em outros computadores físicos, após uma formatação real, depois da remoção do L-Connect e sob carga sustentada de 100% da CPU. A cadência medida em uma amostra não assegura fluidez contínua nesses cenários.','warn'),'Validação e limites')

page('fontes','Referências e termos',
 'Para reproduzir uma verificação, comece pela versão do programa e pelo arquivo que define o comportamento. Os links externos são opcionais. O restante do manual funciona offline.',
 '<h3>Onde confirmar no próprio projeto</h3>'+
 rows('Tema|Referência na pasta Lumen',
 'Versão e funções|<code>Aplicativo/Primeiros passos.html</code>, <code>Aplicativo/slstudio/hub.py</code> e <code>Aplicativo/slstudio/__init__.py</code>.',
 'Proteção e validação|<code>Aplicativo/NucleoSL/Guia.html</code>, <code>src/Termica/Base/NucleoV13/FanCurve.cs</code> e <code>src/Termica/Nucleo/Thermal.cs</code>.',
 'Automação|<code>Aplicativo/slstudio/repouso.py</code>, <code>vida.py</code>, <code>suite.py</code> e os módulos <code>vata_*</code>.',
 'Entrega e integridade|<code>Instalador/arquivos-0.1.6.json</code>, <code>docs/Compilar.md</code> e <code>docs/Distribuicao.md</code>.')+
 '<h3>Documentação externa</h3>'+
 '<ul class="links"><li><a href="https://lian-li.com/product/uni-fan-sl-wireless/">Lian Li · UNI FAN SL Wireless</a> — família e conexões da fan.</li><li><a href="https://learn.microsoft.com/en-us/windows-hardware/drivers/usbcon/automatic-installation-of-winusb">Microsoft · WinUSB</a> — instalação do driver USB no Windows.</li><li><a href="https://pawnio.eu/">PawnIO</a> — driver usado pelo caminho de leitura dos sensores.</li><li><a href="https://www.home-assistant.io/integrations/mqtt/">Home Assistant · MQTT</a> — integração e descoberta de dispositivos.</li><li><a href="https://github.com/SaLei86/FanLCD">FanLCD</a> — origem da biblioteca da tela, com licença MIT incluída.</li></ul>'+
 section('Siglas que aparecem na interface',
 '<b>PWM</b> é o sinal de controle de rotação. <b>RPM</b> é o valor medido em rotações por minuto. <b>FPS</b> representa quadros por segundo e precisa ser lido no contexto do jogo, da captura ou do envio. <b>MQTT</b> é o protocolo usado para trocar estados e comandos com o Home Assistant.')+
 '<div class="endmark">LUMEN &nbsp; / &nbsp; 0.1.6 &nbsp; · &nbsp; NÚCLEO R15 &nbsp; · &nbsp; 25 DE DEZEMBRO DE 2026</div>','Referências e termos')
