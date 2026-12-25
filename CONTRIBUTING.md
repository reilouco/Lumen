# Contributing to Lumen

[Português](#português) · [Roadmap](ROADMAP.md) · [Build guide](docs/BUILD.md) · [Safety](SECURITY.md)

You can contribute in English or Portuguese. A PC with a fan or a keyboard is optional. Start with a [bug](https://github.com/reilouco/Lumen/issues/new?template=bug.yml) or [a proposal](https://github.com/reilouco/Lumen/issues/new?template=feature.yml). For an existing issue, add useful details there. One small, reviewable change is a good first contribution.

1. Fork the repository on GitHub. Clone your fork and create a topic branch.
2. Run `python simulator.py` to see how the RGB data reaches each light. For a documentation change, preview the Markdown locally.
3. Edit the appropriate source files. Keep persistent device writes separate from visual changes. Explain limitations and provide a synthetic example or a regression check when useful.
4. Stage only the intended paths. Read `git diff --cached` for private paths, device IDs, local settings, assets and unintended changes.
5. Push your branch and open a pull request targeting `reilouco/Lumen:main`. Describe what you could and could not verify. A maintainer reviews the change before incorporating it.

```sh
git clone https://github.com/YOUR-USERNAME/Lumen.git
cd Lumen
git switch -c docs/first-preview
# Edit a file, then stage that file by name.
git add docs/BUILD.md
git diff --cached
git commit -m "Clarify the first preview"
git push -u origin HEAD
```

### What belongs in a contribution

- Use the existing style of the module. Prefer small changes. Preserve stable scene IDs, translations and stored profile compatibility. Keep idle CPU use low.
- Use fabricated data. Do not send `.slid`, `.slpack`, macros, USB dumps, MQTT settings, user folders, installers, licensed music, logos or private screenshots.
- Supply the editable source and origin of new art. Preserve all third-party notices. Submit only material you can contribute under the [project terms](COPYING.md).
- For changes to cooling, device writes, the installer or privileged helpers, follow [the review policy](SECURITY.md). No one needs to experiment with live cooling to contribute.

## Português

[Plano de desenvolvimento](ROADMAP.md) · [Como compilar](docs/Compilar.md) · [Revisão de segurança](SECURITY.md#português)

Aceitamos contribuições em português e inglês. Mesmo sem os dispositivos, você pode melhorar traduções, documentação, animações ou a lógica de seleção de cenas. Antes de começar uma mudança grande, procure uma [issue](https://github.com/reilouco/Lumen/issues) ou proponha a ideia.

1. Clique em **Fork** no GitHub para criar uma cópia na sua conta. No exemplo acima, troque `YOUR-USERNAME` pelo seu usuário.
2. Crie uma branch e abra `python simulator.py --lang pt`. Se estiver trabalhando em documentação, confira a prévia do Markdown.
3. Faça uma alteração por vez. Preserve os identificadores das cenas, os dados já salvos, as traduções e o baixo consumo em repouso. Quando couber, use um exemplo fictício para mostrar o resultado.
4. Adicione somente os arquivos desejados. Confira `git diff --cached` antes do commit. Não envie dados reais, macros, caminhos pessoais, configurações MQTT, capturas privadas, arquivos de pareamento, instaladores ou mídias sem autorização.
5. Envie a branch para o seu fork e abra um **pull request** para `reilouco/Lumen:main`. Diga o que foi possível conferir e o que ficou pendente. Um responsável revisa a proposta antes de incorporá-la.

Para artes, envie os materiais editáveis e a origem. Preserve as licenças de terceiros. Envie somente conteúdo que você possa disponibilizar sob os [termos do projeto](COPYING.md). Mudanças em refrigeração, escrita nos dispositivos ou instalação passam pela [revisão de segurança](SECURITY.md#português). Você não precisa assumir o controle de uma fan real para contribuir.
