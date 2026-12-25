"""Monta o filme a partir da cena. Não abre nenhuma saída física."""
from pathlib import Path
import subprocess as sp
import os,sys
import imageio_ffmpeg
ROOT=Path(__file__).resolve().parent
MOV=ROOT/'prontos'
FLAGS=sp.CREATE_NO_WINDOW|sp.BELOW_NORMAL_PRIORITY_CLASS
ff=imageio_ffmpeg.get_ffmpeg_exe()

def criar(limpo):
    MOV.mkdir(exist_ok=True)
    tag='Forja 93 - Sem painel' if limpo else 'arena_forja'
    temp=MOV/(tag+'.part.mp4')
    final=MOV/(tag+'.mp4')
    args=['dotnet',str(ROOT/'bin/Release/net10.0-windows/Forja.dll'),'raw']
    enc=[ff,'-v','error','-y','-nostdin','-f','rawvideo','-s','400x400','-framerate','30','-pix_fmt','bgr0','-i','pipe:0','-an','-filter_threads','1','-c:v','libx264','-preset','veryfast','-threads','2','-pix_fmt','yuv420p','-crf','15','-maxrate','5000k','-bufsize','6500k','-g','60','-movflags','+faststart','-metadata','title=Forja 93 · FPS retrô',str(temp)]
    with sp.Popen(args,stdout=sp.PIPE,cwd=ROOT,creationflags=FLAGS,env=dict(os.environ,FORJA_LIMPA=str(int(limpo)))) as src:
        with sp.Popen(enc,stdin=src.stdout,creationflags=FLAGS) as dest:
            src.stdout.close()
            try:
                if dest.wait(timeout=200)!=0 or src.wait(timeout=35)!=0:raise RuntimeError('Falha ao renderizar')
            except BaseException:
                if dest.poll() is None:dest.terminate()
                if src.poll() is None:src.terminate()
                raise
    if imageio_ffmpeg.count_frames_and_secs(str(temp))!=(1080,36.0):raise RuntimeError('Formato incompleto')
    temp.replace(final)
    if not limpo:poster(.93)
    else:
        sp.run([ff,'-v','error','-y','-ss','8.78','-i',str(final),'-frames:v','1','-filter_threads','1','-vf','scale=210:210:flags=lanczos','-threads','1',str(MOV/(tag+'.png'))],creationflags=FLAGS,check=True)
    print(tag,final.stat().st_size,flush=True)

def poster(at):
    sp.run([ff,'-loglevel','error','-y','-ss',str(at),'-i',str(MOV/'arena_forja.mp4'),'-frames:v','1','-filter_threads','1','-vf','scale=210:210:flags=lanczos','-threads','1',str(MOV/'arena_forja.png')],creationflags=FLAGS,check=True)
if __name__=='__main__':criar('--sem-painel' in sys.argv)
