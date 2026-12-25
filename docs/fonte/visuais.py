from livro import *
import livro
livro.group='Iluminação e LCD'

page('artemis','O mapa físico no Artemis',
 'Monte o desenho do ponto de vista de quem olha pelo vidro. Oriente as quatro fileiras da fan na vertical e alinhe a altura com os dois pentes de memória.',
 fig(physical(),'Exemplo de 84 posições no gabinete. O desenho ilustra o trajeto da fita. A dobra deve seguir o mapa real.')+
 steps('<b>Feche o Artemis pela bandeja.</b> Use <b>Exit</b> ou <b>Sair</b>. No menu Iniciar, abra <b>Lumen · Conexões</b> e copie o plugin da SL. Instale o do K580PRO se usar esse teclado.',
 '<b>Reabra e habilite os dispositivos.</b> A distribuição inclui <b>Lumen · SL LCD 120</b> 1.3.1 e <b>Lumen · Redragon K580PRO</b> 1.0.0. Os dois manifestos pedem Artemis 1.2026.1127.3 ou posterior.',
 '<b>Preserve a geometria existente.</b> Posicione a SL à esquerda da RAM. A fileira externa de cada lado tem oito pontos e a interna, doze. Mantenha a fita contornando a base até a frente.',
 '<b>Confira a abrangência.</b> Inclua o dispositivo nas camadas desejadas do perfil. Teste um ponto em cada canto. Se o lado estiver trocado, revise a orientação antes de alterar as cores.')+
 '<p class="fine">O mapa ANSI de 104 teclas é um dispositivo separado. A luz do teclado pode seguir o Artemis ou uma cena do Lumen.</p>','Mapa da fan e do gabinete')

page('leds','Desenhar e aplicar um efeito',
 'No Editor de LEDs, escolha um dos 32 efeitos ou crie um mapa em Cores por LED. A luz fixa, a edição local e a cópia no Artemis têm comandos diferentes.',
 section('Experimente uma composição assimétrica',
 'Pinte três pontos inferiores da fileira externa direita em ciano e um ponto interno esquerdo em âmbar. Use <b>Herdar do Artemis</b> no restante. Faça a prévia de oito segundos e confira se a cor à direita aparece do lado da RAM.')+
 rows('Comando|Resultado esperado',
 '<b>Apagar</b>|Escreve preto nos pontos selecionados. Esses pontos permanecem apagados enquanto a composição estiver no controle.',
 '<b>Herdar do Artemis</b>|Devolve os pontos escolhidos à cor do perfil de origem.',
 '<b>Salvar</b>|Guarda a edição local, disponível para uso em uma regra ou perfil.',
 '<b>Salvar e usar nos LEDs</b>|Ativa a composição fixa imediatamente.',
 '<b>Retomar automático</b>|Libera a escolha fixa para a programação em vigor.',
 '<b>Repor ausentes</b>|Recupera os efeitos de fábrica apagados e preserva os existentes com o mesmo nome.')+
 section('Quero ver o efeito na lista do Artemis',
 'Abra <b>Cópia para o Artemis → Enviar ao Artemis</b>. Confira a categoria <b>Lumen</b>. A cópia editável começa desativada. Para outro PC, exporte o ZIP e importe-o no Artemis de destino. Mantenha o plugin da SL atualizado.')+
 note('Depois da exportação',
 'Editar o original no Lumen não atualiza a cópia já exportada. Para barras musicais importadas por ZIP, refaça o vínculo em <b>Perfis do Artemis</b> para receber os níveis e as cores do Lumen.'),'Editor de LEDs')

page('ambilight','Ambilight sem espelhar os lados',
 'A imagem do jogo pode alimentar cada posição da SL. A qualidade depende da camada de captura, do mapa espacial e da continuidade dos quadros enviados pelo rádio.',
 steps('<b>Artemis.</b> No perfil de tela cheia, confira se a camada de captura inclui os 40 pontos da SL, a fita e as memórias. Cada ponto precisa ocupar a posição física correspondente.',
 '<b>Lumen.</b> Em <b>Ambilight → Borda e tela cheia</b>, ajuste orientação e borda. Evite uma fonte de cor uniforme se o objetivo é reproduzir regiões diferentes da imagem.',
 '<b>Perfil.</b> Em <b>Perfis do Artemis</b>, selecione <b>DisplayLED - Fullscreen</b> se ele existir. Vincule uma cena como <b>Paleta do jogo</b> e confira os atrasos de entrada e saída.',
 '<b>Conferência.</b> Use uma cena com movimento e objetos distintos nos dois lados. Ao sair da tela cheia, confira se o perfil anterior ou a programação atual volta.')+
 section('Como desativar',
 'Desmarque <b>Criar exceção de tela cheia</b> e salve para retirar a sobreposição do Lumen. Se o próprio Artemis continuar capturando a tela, desative a camada ou a regra de ativação correspondente no Artemis. Um vínculo de LCD pode continuar independente.')+
 rows('Sintoma|O que revisar primeiro',
 'Todos os LEDs mudam juntos|Mapa espacial, fonte uniforme, efeito fixo e camadas herdadas. Verifique se a SL está no caminho dos 40 pontos.',
 'O LCD muda e a fan não|Plugin, seleção dos LEDs no perfil e dono atual da iluminação. Use <b>Retomar automático</b> se houver um efeito fixado.',
 'Perde fluidez sob carga|Compare o ritmo do perfil com o envio da SL. Aumentar o alvo do Artemis pode aumentar o uso de CPU.')+
 note('Meta de fluidez',
 'O envio busca pelo menos 30 quadros por segundo em movimento. A taxa da captura, os lotes enviados ao dongle e o que a fan exibe fisicamente são medições diferentes.'),'Ambilight e tela cheia')

page('galeria','Galeria e destino da cena',
 'Antes de aplicar, leia o destino mostrado abaixo da prévia. Esse campo indica se a escolha vai substituir um vínculo, alterar o padrão ou durar apenas alguns instantes.',
 rows('Escolha em Aplicar em|Quando usar',
 '<b>Perfil ativo</b>|É a primeira opção quando há um perfil disponível. Salva o novo vínculo e exibe a cena agora, respeitando intervenções prioritárias.',
 '<b>Só agora</b> ou <b>Por um tempo</b>|Experimente uma cena sem substituir a programação salva. Use <b>Retomar LCD</b> para liberar o visor.',
 '<b>Padrão geral</b>|Defina a cena usada quando não há uma associação mais específica.',
 '<b>Todos os perfis</b>|Atualize os perfis do Artemis. O padrão geral, as exceções de aplicativos e as regras locais são preservados.',
 '<b>Escolher perfis e regras</b>|Marque destinos individuais, inclusive situações especiais disponíveis. Use <b>Só marcados</b> para rever itens ocultos pelo filtro.')+
 section('Exemplo de uso diário',
 'Escolha <b>Forja 93</b> como padrão geral. Depois, em <b>Perfis do Artemis</b>, selecione um perfil de jogo e clique em <b>Trocar cena na Galeria</b>. Vincule <b>Paleta do jogo</b>. Selecionar uma linha no editor serve para editar o vínculo. A ativação continua no Artemis.')+
 section('Luzes sincronizadas ou independentes',
 'Use <b>Só LCD</b> para preservar os LEDs. Se a cena permitir, <b>LCD + LEDs</b> inclui a iluminação associada. Para estender o efeito ao teclado, confira a opção <b>Incluir o teclado</b> e as permissões de efeitos compartilhados.')+
 note('Escolheu o destino errado?',
 'Use <b>Desfazer</b> antes da próxima alteração, quando o comando estiver disponível. <b>Retomar LCD</b> libera uma cena temporária. Ele não restaura um vínculo permanente sobrescrito.'),'Galeria e destinos')

page('criar','Criar para um visor circular',
 'Arquivos, modelos e sequências entram na biblioteca. A imagem que aparece logo ao ligar o computador é uma gravação separada na memória da tela.',
 section('1   ·   Importar e organizar',
 'Em <b>Galeria do LCD → Importar mídia</b>, escolha seus GIFs, imagens ou vídeos aceitos. Dê nomes distintos e organize por tema. Confira o recorte circular, especialmente texto, olhos e números perto da borda.')+
 section('2   ·   Montar a cena',
 'Use <b>Criar no LCD → Compositor do LCD</b> para posicionar elementos. O traço indica a margem. Em <b>Cores e tipografia</b>, salve o estilo para reutilizar em outros modelos. Em <b>Emenda de vídeo</b>, ajuste os pontos de início e fim numa cópia.')+
 section('3   ·   Automatizar a troca',
 'Em <b>Sequências</b>, reúna as cenas, escolha a ordem e dê tempo para cada transição terminar. Antes de salvar no perfil, veja se o primeiro e o último quadro formam um ciclo natural.')+
 '<hr><h3>Imagem de inicialização do LCD</h3>'+
 steps('Em <b>Configurações → Tela de inicialização</b>, escolha uma imagem. Salvar o recorte local ainda mantém a imagem anterior no dispositivo.',
 'Confira o JPEG de <b>400 × 400 px</b> e o limite de <b>100.000 bytes</b>. Com o LCD ativo, use <b>Aplicar no boot…</b> e confirme somente se quiser substituir a gravação.',
 'Mantenha o equipamento ligado durante o envio. Aguarde a volta da cena e confira o resultado na próxima partida a frio.')+
 note('Uma gravação por escolha explícita',
 'A tela de boot é estática. Uma prévia no programa não comprova o conteúdo da memória do LCD. A opção do logotipo, quando disponível, usa uma imagem de referência. Guarde seu próprio original.','warn'),'Criar cenas e boot')

page('dados','Indicadores e música',
 'Nos modelos compatíveis, alterne separadamente entre a temperatura e o uso de CPU ou GPU. Assim você mantém o desenho e escolhe o dado mais útil para cada situação.',
 fig(display(),'Indicadores ilustrativos. A unidade identifica o dado escolhido, mesmo num visor pequeno.')+
 section('Para jogos',
 'Abra a edição do modelo, selecione a métrica de cada indicador e confira a unidade na prévia. Um exemplo é <b>CPU em °C, GPU em % e FPS</b>. Salve a cena no perfil de tela cheia. A métrica visual escolhida não altera a proteção térmica.')+
 section('Quando os FPS não aparecem',
 'O painel de fluidez desta edição procura o PresentMon compatível fornecido pelo driver AMD. Sem uma fonte reconhecida, o indicador pode ficar indisponível. Isso independe do sensor de temperatura do processador.')+
 section('Para ouvir música',
 'Em <b>Música e Spotify</b>, escolha a fonte das barras e decida se elas devem entrar também em tela cheia. Uma sessão de mídia do Windows pode fornecer capa, artista, título e progresso. A análise do áudio de saída alimenta o espectro de 32 bandas.')+
 note('Cores do LCD e do gabinete',
 'Escolha <b>Espectro</b>, <b>Ciclo de cores</b>, <b>Cor fixa</b>, degradê ou cores da capa. Configure uma alternativa para faixas sem capa. Use <b>Igualar as cores</b> para combinar os dois conjuntos.'),'Indicadores e música')
