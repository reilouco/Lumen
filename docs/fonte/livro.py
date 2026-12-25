"""Conteúdo do manual. Os exemplos ilustram a edição 0.1.6 para Windows."""
from desenhos import cover, topology, curve, physical, display, routing

pages=[]
def page(slug,title,intro,body,short=None):
    pages.append(dict(id=slug,title=title,short=short or title,deck=intro,body=body.strip(),group=group))
def rows(columns,*data):
    hd=''.join(f'<th scope="col">{s}</th>' for s in columns.split('|'))
    body=''
    for r in data:
        cells=r.split('|')
        assert len(cells)==len(columns.split('|')), r
        body+='<tr><th scope="row">'+cells[0]+'</th>'+''.join('<td>'+s+'</td>' for s in cells[1:])+'</tr>'
    return '<table><thead><tr>'+hd+'</tr></thead><tbody>'+body+'</tbody></table>'
def steps(*items):
    return '<ol class="steps">'+''.join('<li>'+item+'</li>' for item in items)+'</ol>'
def check(*items):
    return '<ul class="check">'+''.join('<li><label><input type="checkbox"><span>'+s+'</span></label></li>' for s in items)+'</ul>'
def note(head,body,kind='info'):
    return '<aside class="'+kind+'"><strong>'+head+'</strong><p>'+body+'</p></aside>'
def fig(d,caption):
    return '<figure>'+d+'<figcaption>'+caption+'</figcaption></figure>'
def go(slug,term):
    return '<a href="#'+slug+'">'+term+'</a>'
def section(title,text):
    return '<h3>'+title+'</h3><p>'+text+'</p>'
def code(txt):
    import html
    return '<pre><code>'+html.escape(txt)+'</code></pre>'
def routes(*items):
    return '<div class="routes">'+''.join('<div><small>'+label+'</small>'+go(dest,descr)+'</div>' for label,dest,descr in items)+'</div>'

group='Orientação'
page('capa','Lumen','Manual do projeto',cover(),'Capa')
page('indice','Índice','Use os títulos para navegar. Em cada página, o link Índice volta a esta lista.','')
group='Primeiros passos'
page('inicio','O que você quer fazer?',
 'O Lumen combina a iluminação do gabinete, o visor da fan e o teclado. Você pode criar e revisar cenas antes de conectar os dispositivos.',
 routes(('Primeira instalação','instalar','Instalar e abrir o Lumen'),('Já uso o L-Connect','migrar','Conferir a migração'),
        ('Windows formatado','ativar','Identificar a SL e validar o giro'),('Teste após reiniciar','reiniciar','Conferir cada saída'),
        ('Quero jogar','aplicativos','Trocar cenas pelo executável'),('Vou usar outro PC','copias','Levar minha biblioteca'))+
 section('Uma primeira cena, sem alterar o perfil',
 'Abra <b>Galeria do LCD</b>, selecione uma cena e use <b>Prévia</b>. Para exibi-la por um intervalo, confira o destino em <b>Aplicar em</b> e escolha <b>Por um tempo</b>. Ao terminar, o Lumen reavalia sua programação.')+
 rows('Atalho no Lumen|Ação',
 'Ctrl + K|Localizar uma página ou um comando.',
 'Ctrl + B|Abrir a Galeria do LCD.',
 'Ctrl + Enter|Acionar a ação principal disponível. Confira antes o destino.',
 'Esc ou Voltar|Sair da edição ou voltar à página anterior, conforme a janela.')+
 note('Três decisões independentes',
 'Instalar o aplicativo, ativar o controle da fan e importar uma biblioteca são operações separadas. A instalação do MSI, sozinha, mantém o controlador que já cuida da CPU.'),'Comece aqui')

page('caminhos','Quem controla cada parte',
 'A montagem de referência usa uma UNI FAN SL Wireless LCD 120, o receptor original, o dongle USB L-Wireless V1 e um cabo USB próprio para a tela.',
 fig(topology(),'O desenho mostra o percurso dos comandos. A ligação do teclado passa por outro dispositivo USB.')+
 section('O que a BIOS define',
 'O cabo de sincronização do dongle recebe o pedido PWM do conector <b>CPU_FAN</b>. O Núcleo combina esse pedido com a proteção térmica e o repassa pelo rádio. No PC de referência, a alimentação da fan vem de <b>AIO_PUMP</b>. Cada conexão tem uma função diferente.')+
 section('O que continua ao fechar o aplicativo',
 'O serviço <b>SLStudioNucleo</b>, quando ativado e aprovado, inicia com o Windows e cuida do giro. O Lumen na sessão do usuário escolhe as cenas, gera os quadros do LCD e integra o Artemis. Sair pela bandeja encerra essa parte visual.')+
 note('Mantenha o dongle na montagem original',
 'A SL usa o rádio para os 40 LEDs e o giro. A tela usa USB. Uma ligação 4+2 exigiria validação própria do PWM e do retorno de rotação. Não presuma que ela fornece uma entrada ARGB.','warn'),'Caminhos do sinal')

page('instalar','Instalação no Windows',
 'Use o pacote Lumen - Instalador Completo 0.1.6 x64.msi. A instalação do aplicativo é por conta do Windows. Os componentes de controle térmico têm uma ativação própria.',
 steps('<b>Instale a versão x64.</b> Se houver um Lumen em execução, salve a edição e use <b>Sair</b> pela bandeja. Abra o MSI e, depois, o atalho <b>Lumen</b>.',
 '<b>Confira a interface.</b> Abra <b>Início</b>, depois <b>Galeria do LCD</b>. A edição inclui 141 cenas e 32 efeitos de LED. Você já pode consultar o catálogo sem ligar o controle térmico.',
 '<b>Defina a retomada.</b> Em <b>Configurações</b>, confira o início com o Windows, a abertura na bandeja e a retomada das saídas de luz e LCD. Prefira minimizar para manter as integrações.',
 '<b>Abra Lumen · Conexões</b> no menu Iniciar para conferir os requisitos da SL ou instalar os plugins do Artemis.')+
 rows('Componente|Quando é necessário',
 'Lumen|Interface, biblioteca, regras, efeitos locais, cenas e integração MQTT.',
 'Artemis 2|Perfis e iluminação por LED. O aplicativo é instalado separadamente. Os plugins do Lumen acompanham o MSI.',
 'OpenRGB|Caminho usado nesta montagem para a fita e as memórias. Mantenha os dispositivos disponíveis no Artemis.',
 'PawnIO e .NET|Leitura térmica e componentes do serviço. O assistente inclui os instaladores dos requisitos para uso offline.',
 'K580PRO VATA US|Opcional. A instalação do Lumen por si só não grava o teclado.')+
 note('Escolha o procedimento certo',
 'Se o Núcleo já está instalado ou o L-Connect ainda controla a fan, vá a '+go('migrar','Migração e retorno')+'. Para Windows novo, siga a página seguinte.'),'Instalar o aplicativo')

page('ativar','Primeira ativação da SL',
 'Use este roteiro em uma instalação limpa com uma única SL compatível e sem o controlador anterior ativo. Fique junto ao computador, com a CPU em repouso e a fan girando.',
 steps('<b>Verifique os componentes.</b> No menu Iniciar, abra <b>Lumen · Conexões → Requisitos · PawnIO e .NET</b>. Instale apenas o que faltar e conclua qualquer reinicialização solicitada.',
 '<b>Use Conferir CPU.</b> Aceite o aviso do Windows se reconhecer o diagnóstico. A leitura dura 36 segundos e não abre o rádio. Se o sensor não for confiável, mantenha a refrigeração atual.',
 '<b>Identifique o hardware.</b> Saia do Lumen pela bandeja. Em <b>Configurar a SL → Identificar</b>, confira o grupo e o modo. Se houver várias fans próximas, use <b>Usar cartão</b> com seu arquivo pessoal <b>.slid</b>.',
 '<b>Compare com a montagem.</b> CPU_FAN via dongle exige o sinal da placa. Curva local usa a temperatura da CPU sem esse sinal. Pare se o resultado não corresponder aos cabos.',
 '<b>Escolha Testar e ativar</b> somente com a montagem confirmada. Após 36 segundos de observação térmica, a prova dura até 29 segundos, com máximo, redução e volta ao máximo. O corte do ensaio é de 65 °C ou menos.',
 '<b>Reabra o Lumen.</b> Em <b>Sistema → Proteção</b>, confirme a atuação do Núcleo e o giro antes de colocar o computador sob carga.')+
 note('Pare se o retorno não for confirmado',
 'Uma placa pedindo 100% fixos pode impedir a prova de redução. Sem controlador anterior, não há serviço de reserva a restaurar. Se a fan parar, desligue o PC.','danger')+
 section('E se o receptor aparecer livre?',
 'Identificar apenas consulta. <b>Recuperar par</b> grava uma associação e exige confirmação independente do receptor. Esse caminho é experimental. Evite usá-lo para corrigir uma falha de leitura de um par existente.'),'Ativação após formatar')

page('migrar','Migração e retorno',
 'Comece pelo controlador que está realmente ativo. Um serviço parado, um aplicativo fechado e uma desinstalação completa têm efeitos diferentes.',
 rows('Situação encontrada|Procedimento',
 '<b>R15 em funcionamento</b>|Mantenha o serviço. Se o cliente perdeu o cadastro, use <b>Lumen · Conexões → Núcleo já instalado → Localizar vínculo</b> e selecione o vínculo da instalação anterior no mesmo Windows.',
 '<b>R13 qualificada</b>|Use <b>Atualizar para a R15</b> somente quando o assistente oferecer a opção. O instalador testa o sensor com a R13 ativa e tenta restaurá-la se a troca falhar.',
 '<b>L-Connect ativo</b>|Siga a troca assistida em <b>Proteção → Núcleo SL</b>. Saia do aplicativo do fornecedor pela bandeja quando solicitado. Use <b>Testar e restaurar</b> antes de <b>Ativar no Windows</b>. A aprovação depende do conjunto reconhecido.',
 '<b>Nenhum controlador</b>|Siga a '+go('ativar','primeira ativação')+'. Evite colocar a CPU sob carga enquanto o resfriamento estiver sem confirmação.')+
 section('Posso remover o L-Connect?',
 'A R15 atende à combinação suportada sem usar os serviços do L-Connect. Na máquina de referência, os dois serviços ficaram instalados e desativados. A identificação independente e a volta do Núcleo foram verificadas. A desinstalação definitiva seguida de partida completa ainda requer confirmação.')+
 note('Preserve um caminho de volta',
 'Antes de remover o programa do fornecedor, faça a '+go('reiniciar','conferência após reiniciar')+' com os serviços dele desativados. <b>Voltar ao L-Connect</b> depende dos dois serviços ainda presentes. Guarde o instalador do fornecedor se pretende removê-lo.','warn')+
 section('O que permanece fora da integração',
 'Atualização de firmware, suporte a outros controladores e paridade com cada função do software do fabricante não fazem parte dessa validação.'),'Migração e L-Connect')

page('reiniciar','Conferência após reiniciar',
 'Faça esta checagem uma vez depois de instalar ou migrar. Use a observação física junto com o estado do software. Se a refrigeração estiver incerta, interrompa a checagem.',
 '<h3>Antes de abrir jogos ou tarefas pesadas</h3>'+
 check('A hélice da fan da CPU continua girando. Se parar, desligue o PC.',
 'Nos Serviços do Windows, <b>SLStudioNucleo</b> aparece em execução e com inicialização automática. O leitor tem acesso ao PawnIO.',
 'Em <b>Sistema → Proteção</b>, o modo selecionado coincide com a ligação. Há leitura recente da CPU e confirmação do giro.',
 'Não há dois controladores tentando transmitir ao mesmo dongle.')+
 '<h3>Após entrar na conta do Windows</h3>'+
 check('O ícone do Lumen aparece na bandeja. Artemis e OpenRGB estão ativos se os perfis dependem deles.',
 'A fan mostra um efeito de lados diferentes e o acompanha no Artemis. A fita e os pentes acendem nas posições previstas.',
 'Um relógio, indicador ou vídeo no LCD progride. Uma imagem fixa de inicialização não comprova atualização do visor.',
 'A troca de perfil ou de aplicativo muda somente as saídas vinculadas. Ao sair, a regra adequada ao momento volta a valer.')+
 note('Se uma linha falhar',
 'Identifique qual caminho falhou em '+go('falhas','Diagnóstico por sintoma')+'. Se apenas o visor congelou, priorize a retomada do LCD. Evite reiniciar o serviço responsável pela fan para resolver uma falha visual.')+
 '<p class="fine">As caixas do guia HTML servem para uma conferência local. Ao recarregar a página, as marcações são limpas.</p>','Checklist de reinício')

page('curva','Curva e proteção da CPU',
 'Em CPU_FAN via dongle, prevalece o maior pedido entre a placa e o piso térmico do Núcleo. O percentual representa o comando da fan. A rotação medida em RPM é um retorno separado.',
 fig(curve(),'Curva padrão da R15. Os pontos intermediários são interpolados. Uma curva personalizada pode ter outros valores.')+
 rows('A 70 °C|Pedido da placa|Pedido aplicado',
 'Placa abaixo do piso|52%|Pelo menos 70%.',
 'Placa acima do piso|88%|Pelo menos 88%.',
 'Placa já no máximo|100%|100%, mesmo antes de 80 °C.')+
 section('Por que a rotação desce devagar?',
 'A redução após o pico exige giro confirmado e três segundos pelo menos 2 °C abaixo do limite. A descida ocorre em até três pontos percentuais por segundo. O último ponto padrão é 100% a 80 °C. Uma proteção mais restritiva pode antecipá-lo.')+
 note('Perda de rádio ou sensor',
 'O leitor continua acompanhando a temperatura do processador, em geral a cada 300 ms. O Núcleo tenta recuperar o canal. Se a leitura térmica ficar inválida, pede o máximo quando possível. Com rádio ou Windows paralisado, a entrega do comando não é garantida.','warn'),'Proteção térmica')
