from livro import *
import livro
livro.group='Automação e periféricos'

page('aplicativos','Uma regra por aplicativo',
 'Configure o comportamento no mesmo lugar para as três saídas. A regra acompanha a janela que está em primeiro plano. Deixe cada saída não escolhida seguir a programação normal.',
 fig(routing(),'Exemplo de troca temporária. Se outra regra entrar em vigor durante o jogo, ela poderá assumir na saída.')+
 steps('Abra <b>Por aplicativo → Em execução…</b>. Procure o programa pelo nome, ícone ou título da janela. Use <b>F5</b> para atualizar.',
 'Escolha o executável da janela do jogo. O inicializador pode continuar aberto em segundo plano sem representar a partida.',
 'Atribua a cena do LCD, o efeito dos LEDs ou o perfil do teclado. Salve apenas as escolhas que quiser substituir.',
 'Alterne entre o jogo e a área de trabalho. Ao perder o foco, a regra libera suas saídas. Verifique qual perfil, festa ou configuração manual está valendo agora.')+
 section('Qual regra ganha?',
 'Uma regra de aplicativo em foco pode vencer a opção genérica de tela cheia. Para o teclado ela também vence a festa e a escolha manual. Alertas térmicos e restrições de repouso têm tratamento próprio. Um controle encerrado manualmente exige retomada.')+
 note('Se só uma parte deve mudar',
 'Para trocar o mapa do teclado durante um jogo sem perder o efeito atual do gabinete, selecione apenas o teclado nessa regra. Deixe LCD e LEDs sem substituição.'),'Regras por aplicativo')

page('rotinas','Repouso, festas e mascote',
 'Uma rotina decide quando apagar as luzes. O mascote pode continuar no LCD com a aparência escolhida. Eventos com hora marcada suspendem a rotina enquanto estiverem ativos.',
 '<h3>Exemplo de madrugada</h3>'+
 '<div class="night"><b>23h</b><div><span>30 min sem uso</span><strong>LEDs apagados · LCD ativo</strong></div><b>8h</b></div>'+
 steps('Em <b>Rotinas → Repouso programado</b>, escolha os dias e o período de 23h a 8h. Selecione <b>Após inatividade</b> e defina 30 minutos.',
 'Escolha <b>Apagar os LEDs e manter o LCD</b>. Use <b>Trocar na Galeria</b> para apontar uma cena específica e selecione o mascote dormindo se desejar.',
 'Em <b>Mascote</b>, ajuste a skin e o nome. As sugestões são <b>Luna</b> e <b>Eclipse</b>. Um nome personalizado também funciona.',
 'Ao voltar a usar o PC ou ao terminar a faixa de horário, o Lumen reavalia o perfil atual. O repouso do teclado sem fio tem seu próprio temporizador.')+
 section('Datas, aniversários e eventos',
 'Em <b>Festas e datas</b>, escolha uma das nove celebrações ou cadastre um aniversário. Defina véspera, duração, uso em tela cheia e inclusão do teclado. Confira em <b>Testar 12 s</b> antes de salvar. Em <b>Eventos</b>, escolha o gatilho e as saídas correspondentes.')+
 note('Uma festa pode reacender o gabinete',
 'Uma festa ou um evento ativo de data ou horário suspende o repouso, inclusive se a rotina já apagou as luzes. Para manter a madrugada escura, ajuste a janela da festa. Ao terminar, o Lumen calcula de novo a inatividade.','warn'),'Repouso e festas')

page('alerta','Alerta térmico visual',
 'O alerta troca a aparência do LCD e dos LEDs quando a condição de temperatura persiste. Alterar esses limites não modifica a curva de rotação do Núcleo.',
 '<div class="alertdemo"><div><b>CPU</b><strong>85 °C</strong></div><span>ou</span><div><b>GPU</b><strong>90 °C</strong></div><span>por</span><div><b>Tempo</b><strong>3 s</strong></div></div>'+
 '<p class="fine">Exemplo configurável com vermelho pulsando intensamente. Confira os valores salvos neste PC antes de ajustar o aviso.</p>'+
 steps('Abra <b>Sistema → Alerta térmico</b>. Escolha CPU, GPU ou qualquer uma das duas. Defina as temperaturas separadamente.',
 'Ajuste o atraso, a cor, o efeito, a intensidade e a condição de retorno. Decida se o aviso pode acender as saídas durante o repouso.',
 'Use a simulação de seis segundos para conferir o aviso sem provocar aquecimento. Se for sensível a luz pulsante, prefira uma apresentação mais suave.',
 'Mantenha o plugin ativo no Artemis para alcançar a fita e as memórias. O teclado depende de estar conectado e do controle habilitado.')+
 rows('O que você vê|Como interpretar',
 'O limite foi atingido por um instante|O atraso evita ativação por picos muito curtos. Uma leitura em falta pode cancelar a contagem pendente.',
 'A temperatura começou a cair|A margem e o tempo de retorno evitam alternância constante. Com margem de 4 °C, um limite de 85 °C exige voltar à faixa de 81 °C.',
 'Fim do aviso|A cena aplicável volta. Uma saída encerrada manualmente não é aberta à força.')+
 note('Verifique o resfriamento separadamente',
 'Um alerta apagado não assegura que o sensor está disponível. Confira a leitura e o retorno do giro em <b>Proteção</b>.','warn'),'Alerta nos LEDs e LCD')

page('teclado','K580PRO por cabo ou rádio',
 'O mapa validado é o Redragon K580PRO VATA US, ANSI, com 104 teclas. A conexão cabeada tem preferência. O receptor Redragon de 2,4 GHz é separado do dongle da fan.',
 section('Um perfil para cada contexto',
 'Em <b>Teclado → Iluminação</b>, escolha a cena salva. <b>Excluir</b> fica junto de <b>Duplicar</b>. Confirme a remoção dos vínculos. As macros ficam na biblioteca. Para excluir a cena de uso normal, escolha outra em <b>Visão geral</b> antes.')+
 rows('Cenário|Exemplo de configuração',
 'Uso diário|Branco suave com brilho reduzido na cena.',
 'Jogo em primeiro plano|Mapa <b>Jogo</b> com as teclas que você usa. Associe-o ao executável para que vença a seleção manual.',
 'Spotify|Se um vínculo mantém a cena ativa, a luz fica estática na pausa. Em automático, o teclado volta à regra vigente.',
 'Artemis|Em <b>Jogos e perfis</b>, selecione o perfil para ver a cena salva. <b>Sem vínculo</b> indica que o perfil ainda não tem uma cena associada.',
 'Natal e outros eventos|Marque <b>Incluir o teclado</b> na ocasião. Uma regra específica para o executável em foco prevalece.')+
 section('Como evitar alternância entre dois mapas',
 'No rádio, use <b>Gravar perfis fixos em 2,4 GHz</b>. Em <b>Memória</b>, escolha <b>Mapa gravado</b> com brilho 4/4. Ajuste o brilho em cada cena. O Lumen mantém os perfis no PC e só substitui o mapa persistente quando outra cena fixa se estabiliza.')+
 note('O que permanece no teclado',
 'O último mapa gravado fica no dispositivo ao sair. Música, prévias, Artemis ao vivo e avisos são temporários. O repouso por falta de uso é do modo sem fio. No exemplo de três minutos, uma tecla acorda o teclado. Não é preciso ativar esse temporizador no cabo.'),'Teclado e iluminação')

page('macros','Teclas, macros e notificações',
 'Separe o que o firmware armazena das ações executadas pelo Lumen. Antes de gravar qualquer ajuste permanente, leia a memória e confira a lista de mudanças.',
 rows('Camada|Como usar',
 'Normal|É a atribuição comum de cada tecla. Escolha aqui o modificador se quiser acessar a Fn2.',
 'Fn1|Use a tecla Fn impressa no teclado para acessar a camada.',
 'Fn2|Camada adicional. Acesso por um modificador configurado na camada Normal. Não exige outra tecla com a inscrição Fn.',
 'Tap|Uma ação diferente para toque curto. Confira a sensibilidade e revise antes de gravar.')+
 '<h3>Criar uma macro do Lumen</h3>'+
 steps('Em <b>Teclado → Macros</b>, crie um nome e um grupo. Prepare a sequência no editor ou grave com a janela de captura em foco. Use <b>Esc</b> para encerrar.',
 'Revise pressionamentos, solturas, pausas, movimentos e repetições. Use <b>Simular um ciclo</b> antes de associar uma tecla.',
 'Em <b>Atalhos de macro</b>, vincule uma combinação ou botão G. Autorize a execução apenas no PC pretendido e confira o destino antes de executar.',
 'Use <b>.lmacro</b> para transportar uma macro revisada. As permissões de execução são locais. As funções internas de gravação por REC seguem o manual do teclado.')+
 section('Base de notificações',
 'Em <b>Notificações do teclado</b>, escolha eventos do Lumen e uma animação curta. Avisos de aplicativos do Windows exigem permissão própria e começam desligados. Ao terminar, o teclado volta à cena que vale naquele momento.')+
 note('Para voltar ao mapa anterior',
 'Em <b>Memória</b>, use <b>Voltar a uma cópia</b> e confira o horário. Essa restauração desativa a troca automática de mapas fixos para que a cópia continue no teclado.'),'Macros, teclas e avisos')

page('casa','Home Assistant via MQTT',
 'O Lumen conversa diretamente com o servidor MQTT. Depois de configurado, funciona com o HASS.Agent fechado. Mantenha o Lumen aberto na bandeja para receber comandos.',
 '<div class="mqtt"><span>Lumen</span><b>↔</b><span>Servidor MQTT</span><b>↔</b><span>Home Assistant</span></div>'+
 steps('No Home Assistant, confira a <a href="https://www.home-assistant.io/integrations/mqtt/">integração MQTT e a descoberta automática</a>. Anote o endereço e a porta do servidor, além do prefixo de descoberta, normalmente <b>homeassistant</b>.',
 'Em <b>Configurações → Home Assistant</b>, preencha os mesmos dados. Uma conta exclusiva, como <b>lumen</b>, funciona se o servidor a aceitar e permitir os tópicos necessários. O nome da conta anterior não é obrigatório.',
 'Marque <b>Usar TLS e validar o certificado</b> quando o servidor estiver configurado para TLS. Escolha as categorias dos perfis manuais que deseja expor.',
 'Clique em <b>Salvar e conectar</b>. Procure o dispositivo do Lumen na integração MQTT. Confira a seleção no Home Assistant e o retorno do estado após a troca.')+
 rows('Controle|Comportamento',
 '<b>Perfil do Artemis</b>|Troca perfis manuais nas categorias escolhidas. Jogos e outras sobreposições podem manter a prioridade.',
 '<b>Cena do LCD</b>|Escolha temporária até mudar de perfil, retomar a programação ou sair do Lumen.',
 '<b>Retomar programação do LCD</b>|Devolve o visor às regras salvas e preserva os vínculos.')+
 note('Ao trocar de PC ou servidor',
 'As credenciais ficam protegidas pelo Windows e fora do pacote de biblioteca. <b>Desconectar</b> mantém as entidades indisponíveis. Para retirar os registros antigos, use <b>Remover do HA</b> enquanto conectado ao servidor anterior.'),'Home Assistant e MQTT')
