"""Somente arquivos sintéticos e consultas simuladas. Nenhum acesso à BIOS."""
from pathlib import Path
import tempfile,sys,unittest
from unittest.mock import Mock,patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'Aplicativo'))
from slguard import xpert as x

MAX=((0,255),(100,255),(100,255),(100,255))
OK=((40,153),(55,191),(70,255),(100,255))
def xml(points=MAX,*,board=x.MODEL,mode=1,rpm=0):
    data=''.join(f'<point key="{i}"><x>{t}</x><y>{p}</y></point>' for i,(t,p) in enumerate(points))
    return (f'<root><checkmodelname><modelname>{board}</modelname></checkmodelname>'
            f'<fan key="0"><curvedata>{data}</curvedata><manualmode>{mode}</manualmode>'
            f'<rpmmode>{rpm}</rpmmode></fan></root>').encode()

class FanStore(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base=Path(folder.name)
        self.new=self.base/'2.03.43'
        self.old=self.base/'2.03.35'
        self.new.mkdir()
        self.old.mkdir()
        self.store=self.new/'FanStore.xml'
        self.store.write_bytes(xml())
        (self.old/'FanStore.xml').write_bytes(xml(OK))
        self.service=Mock(return_value='ativo')
        self.image=Mock(return_value='"'+str(self.new/(x.SERVICE+'.exe'))+'"')
    def info(self):
        return x.inspect(base=self.base,status=self.service,command=self.image)
    def test_selects_configured_cpu_not_newest_file(self):
        import os
        os.utime(self.old/'FanStore.xml',(1_800_000_000,1_800_000_000))
        os.utime(self.store,(1_500_000_000,1_500_000_000))
        report=self.info()
        self.assertEqual((report.version,report.kind),('2.03.43','máximo salvo'))
        self.assertTrue(report.caution)
        self.assertIn('100%',report.advice)
        self.assertFalse(report.summary()['RPM_medidas'])
        self.assertFalse(report.summary()['perfil_efetivo_comprovado'])
        self.assertNotIn(str(self.base),str(report.summary()))
        self.store.unlink()
        self.assertEqual(self.info().kind,'desconhecido')
    def test_never_uses_another_header_for_cpu(self):
        self.store.write_bytes(xml().replace(b'<fan key="0"',b'<fan key="1"'))
        self.assertFalse(self.info().points)
        self.store.write_bytes(xml().replace(b'</root>',b'<fan key="0"></fan></root>'))
        self.assertFalse(self.info().points)
        self.store.write_bytes(xml().replace(b'</root>',b'<fan key="1"></fan></root>'))
        self.assertEqual(self.info().points,MAX)
    def test_no_service_or_stop_is_distinct_from_current_profile(self):
        self.service.return_value='ausente'
        self.assertEqual(self.info().service,'ausente')
        self.image.assert_not_called()
        self.service.return_value='parado'
        self.assertFalse(self.info().caution)
        self.assertNotIn('ativo',self.info().advice)
        self.service.side_effect=PermissionError()
        self.assertEqual(self.info().service,'desconhecido')
    def test_rejects_malformed_file_or_other_board(self):
        for data in [b'',b'<root>',b' '*100001,xml(board='Other'),xml(MAX[:2]),xml(((30,256),*OK)),
                     xml(((30,-2),*OK)),xml(OK[::-1]),b'<!DOCTYPE test>'+xml(),
                     xml().replace(b'<x>0</x>',b'<x>0</x><x>7</x>')]:
            self.store.write_bytes(data)
            self.assertEqual(self.info().kind,'desconhecido')
    def test_routing_is_confined_to_installation(self):
        for path in [str(self.base/'2.03.43'/'other.exe'),str(self.new/'a'/'AsusFanControlService.exe'),
                     str(self.base/'temp'/'AsusFanControlService.exe'),self.image.return_value+' --test',
                     str(self.base.parent/'2.03.43'/'AsusFanControlService.exe'),None]:
            self.image.return_value=path
            with patch.object(Path,'open',side_effect=AssertionError):
                self.assertEqual(self.info().kind,'desconhecido')
    def test_transition_cannot_reuse_old_points(self):
        self.image.side_effect=[self.image.return_value,str(self.old/'AsusFanControlService.exe')]
        self.assertEqual(self.info(),x.Xpert('transição'))
        self.image.side_effect=None
        self.service.side_effect=['ativo','parado']
        self.assertEqual(self.info(),x.Xpert('transição'))
    def test_agreement_only_when_all_command_points_match(self):
        for points,kind in [(OK,'curva compatível'),(MAX,'máximo salvo'),(OK[:3],'curva compatível'),
                (((40,120),*OK[1:]),'curva diferente'),(((35,153),*OK[1:]),'curva diferente'),
                (((40,153),(50,180),*OK[1:]),'curva diferente')]:
            self.store.write_bytes(xml(points))
            self.assertEqual(self.info().kind,kind)
        for cfg in [xml(OK,rpm=1),xml(OK,mode=0),xml(MAX,rpm=1),xml(MAX,mode=-1)]:
            self.store.write_bytes(cfg)
            self.assertTrue(self.info().caution)
            self.assertNotIn(self.info().kind,('curva compatível','máximo salvo'))

if __name__=='__main__':unittest.main()
