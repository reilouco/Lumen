"""Transporte local só para consultas periódicas. Uma conexão por consumidor."""
from __future__ import annotations

import http.client
import json
from urllib.parse import urlencode


class Loopback:
    """Não guarda respostas de hardware. Uma nova consulta sempre pede os dados ao serviço."""
    def __init__(self):
        self.address=None
        self.conn=None

    def close(self):
        if self.conn is not None:
            self.conn.close()
            self.conn=None

    def _read(self,address,method,path,limit,timeout):
        if self.address!=address:
            self.close()
            self.address=address
        # A sessão HTTP local pode ter expirado. Uma única reconexão para
        # consultas sem efeito colateral, jamais para uma alteração da fan.
        reuse=self.conn is not None and self.conn.sock is not None
        for retry in (False,True):
            if self.conn is None:
                self.conn=http.client.HTTPConnection(*address,timeout=timeout)
            try:
                if method=='GET':
                    self.conn.request('GET',path,headers={'Accept':'application/json'})
                else:
                    self.conn.request('POST',path,b'{}',{'Content-Type':'application/json'})
                reply=self.conn.getresponse()
                if reply.status!=200:raise ValueError('O serviço local recusou a leitura.')
                raw=reply.read(limit+1)
                if len(raw)>limit:raise ValueError('Resposta local muito grande.')
                return raw
            except ConnectionError:
                self.close()
                if retry or not reuse:raise
            except Exception:
                self.close()
                raise

    def profiles(self,url):
        if (url.scheme!='http' or url.hostname not in ('localhost','127.0.0.1','::1')
                or url.username is not None or not url.port or url.path not in ('','/')
                or url.query or url.fragment):
            raise ValueError('Confira o servidor local do Artemis.')
        return self._read((url.hostname,url.port),'GET','/profiles',1_048_576,1.1)

    def fan(self,params,key):
        if params.keys()=={'action'} and params['action'] in (
                'SystemResource','GetMotherboardRPMSync','GetThermalAlertSettings'):
            query={'action':params['action']}
        elif key and params==dict(action='Device',devicePath=key,type='FanGroupStatus'):
            query=dict(action='Device',devicePath=key,type='FanGroupStatus')
        else:raise ValueError('Somente consultas de estado do L-Connect.')
        return json.loads(self._read(('localhost',11021),'POST','/?'+urlencode(query),2_000_000,3))

