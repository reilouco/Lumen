"""Dependências locais somente durante a execução deste aplicativo."""
import os
from pathlib import Path
import sys

def prepare(app):
    runtime=app/'dotnet'
    if (runtime/'dotnet.exe').is_file():
        for key in ('DOTNET_ROOT','DOTNET_ROOT_X64'):
            os.environ[key]=str(runtime)
    # O caminho absoluto evita depender do Python, do pip e de um FFmpeg externo.
    ffmpeg=app/'runtime/Lib/site-packages/imageio_ffmpeg/binaries'
    if ffmpeg.is_dir():
        matches=list(ffmpeg.glob('ffmpeg*.exe'))
        if len(matches)==1:os.environ['IMAGEIO_FFMPEG_EXE']=str(matches[0])
