"""Registros dos filmes em ordem de exibição. Os tempos indicam segundo de destaque e trecho do trailer."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent
MOV=HERE/'prontos'
OUT=HERE.parents[2]/'outputs'
STAGE=HERE/'publicar'
GAMES=[
('duelo','Duelo do Eclipse','Luta',22,'ff7156','Nira e Varko cruzam os céus. Uma sequência de golpes, uma esquiva no ar e dois feixes de energia decidem o duelo.',3.61,1.08,3.98),
('neon','Neon 77','Corrida',16,'40d7ff','Um circuito suspenso sobre a cidade. Encontre espaço entre os rivais e acione o turbo na saída da curva.',3.43,.44,3.91),
('corte','Corte da Lua','Ação com espada',14,'ff5949','Um viajante de cachecol vermelho atravessa a ponte. Três máscaras de tinta desafiam o fio da espada.',9.46,7.94,10.48),
('nimbo','Reino de Nimbo','Plataforma',16,'59e781','Uma raposa aviadora salta entre ilhas flutuantes. Os cristais alados deixam um arco-íris no céu.',7.19,4.46,7.56),
('vigia','A Última Fogueira','RPG de fantasia',18,'f2bc57','O guardião se ergue diante do dragão. Um escudo segura o fogo e uma runa desperta na ponta da espada.',7.26,6.37,8.94),
('aster','Mar de Estrelas','Tiro espacial',18,'f081d4','Desvie dos anéis de plasma e abra caminho até o núcleo da serpente mecânica.',9.8,8.26,10.59),
('submerso','Submerso','Terror e exploração',20,'37e4df','O sonar detecta um eco entre os corais. A luz do submarino revela o que se esconde na escuridão.',11.74,9.71,12.86),
('gol','No Ângulo','Futebol',15,'f6cf32','Um chute de bicicleta em câmera lenta. A bola passa pela ponta dos dedos do goleiro e estica a rede.',4.58,3.53,7.29),
('ritmo','Cadência 128','Ritmo',15,'ff65b6','Quatro pistas de luz seguem 32 batidas a 128 BPM. Cada acorde muda a expressão do DJ.',4.30,3.48,5.84),
('ion','Estação Íon','Ação em primeira pessoa',16,'5cecc7','Atravesse o hangar orbital, desvie dos drones e carregue o pulso final contra o reator.',11.19,11.58,14.31)]
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def entries():
    return [dict(id='arena_'+id,title=name,genre=genre,seconds=sec,color='#'+color,story=story,highlight=moment,begin=start,end=end)for id,name,genre,sec,color,story,moment,start,end in GAMES]
def verify(ok,reason):
    if not ok:raise RuntimeError(str(reason))
def read(p):return json.loads(Path(p).read_text('utf-8-sig'))
def write(p,data):p.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
if __name__=='__main__':print(len(GAMES),sum(g[3] for g in GAMES))
