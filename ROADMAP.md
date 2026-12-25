# Roadmap · Plano de desenvolvimento

Proposals are open for discussion. Items below describe desired outcomes, without release dates or compatibility guarantees. [Suggest a change / Sugerir uma mudança](https://github.com/reilouco/Lumen/issues/new?template=feature.yml)

## First contributions · Primeiras contribuições

| Work / Trabalho | Ready when / Critério de conclusão |
| --- | --- |
| Translate effect names / Traduzir nomes de efeitos | The preview switches languages without changing saved IDs. A prévia troca de idioma mantendo os IDs salvos. |
| Keyboard layout editor / Editor de layout | A second synthetic layout can be previewed alongside ANSI without device writes. Um segundo layout fictício funciona ao lado do ANSI sem gravar no teclado. |
| LCD examples / Exemplos de LCD | An original editable scene renders from synthetic readings. Uma cena original editável usa dados simulados. |
| Documentation / Documentação | English and Portuguese screenshots show only demonstration data. As capturas dos dois guias contêm apenas dados de exemplo. |

## Next milestones · Próximas etapas

- [ ] **Public desktop package / Pacote público.** A repeatable Windows package with original replacement media, dependency notices and a documented recovery path. Pacote reproduzível com mídias originais, avisos de licença e recuperação documentada.
- [ ] **Device-free development / Desenvolvimento sem periféricos.** Extend the preview to profile priority, Spotify pause and virtual MQTT events. Simular a prioridade dos perfis, a pausa do Spotify e os eventos MQTT.
- [ ] **Timing and CPU / Cadência e consumo.** Record frame delivery and idle overhead separately. Reproduce scheduling delays with synthetic clocks. Medir a entrega dos quadros e o custo em repouso separadamente, usando atrasos simulados.
- [ ] **Portable profiles / Perfis portáteis.** Show missing media before applying an imported profile. Avisar sobre mídias ausentes antes de aplicar um perfil importado.

## Hardware evidence · Compatibilidade física

- [ ] Document cold boot, radio recovery and independent startup on clean Windows installations. Documentar partida a frio, recuperação do rádio e inicialização independente em instalações limpas.
- [ ] Expand the AMD and Intel sensor matrix using anonymized evidence. Ampliar a matriz de sensores AMD e Intel com evidências anônimas.
- [ ] Evaluate additional receivers and keyboard layouts separately. Avaliar receptores e layouts adicionais individualmente.

[Historical notes / Registro histórico](docs/Validacao.md) · [Required safety review / Revisão obrigatória](SECURITY.md) · [How to contribute / Como contribuir](CONTRIBUTING.md)
