"""Emite um único evento nomeado para uma regra já configurada no SL Studio."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from slstudio.sinais import send
if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit('Uso  python "Sinal SL.py" nome-do-sinal')
    try:ok=send(sys.argv[1])
    except ValueError as exc:raise SystemExit(str(exc))
    if not ok:raise SystemExit('Abra o Studio e habilite a regra de sinal local com esse nome.')
    print('Sinal entregue ao Studio.')
