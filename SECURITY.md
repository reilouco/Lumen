# Safety and security review

[Português](#português) · [Code owners](.github/CODEOWNERS) · [Contribution guide](CONTRIBUTING.md)

## Reporting a concern

Do not post sensitive details on public issues. If **Security → Report a vulnerability** is available on this repository, use it for a private report. Otherwise, open a minimal issue requesting a private channel from @reilouco, with no confidential details or reproduction material. Never publish credentials, pairing data, raw dumps, logs containing user data or exact hardware identifiers.

## Cooling review gate

A change to sensor selection, deadlines, radio, PWM, watchdogs, service lifecycle, privileged installation or rollback must receive an explicit maintainer review before merge. This is a project rule. [CODEOWNERS](.github/CODEOWNERS) requests review on the listed paths. It does not by itself prevent a merge. See [GitHub's code owner documentation](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners).

Reviewers should request the following before approving such changes.

1. Identify the affected services and devices, the trusted CPU temperature source, input freshness limits and the behavior of competing requests.
2. Document transitions for unavailable or stale readings, radio loss, delayed frames, client loss, service restart, and recovery. Distinguish a speed request from a confirmed device response.
3. Include repeatable simulated evidence with synthetic data. Report any assumptions, timeouts, performance changes and unverified hardware combinations. Never force a real fault.
4. Preserve explicit opt-in, per-machine validation, binary integrity checks and rollback. Changes to lighting, media or keyboard controls must not take ownership of cooling.
5. Keep physical validation separate from a community build. A maintainer must assess readiness and recovery before recommending a hardware release. Record which revision and configuration were actually observed.

The reference client and a fresh build are different artifacts. Keep working cooling in place. Never replace a live service or bypass identity checks just to reproduce an issue.

## Português

Nunca coloque credenciais, vínculo de rádio, identificadores individuais, dumps ou registros privados em uma issue pública. Use **Security → Report a vulnerability** se a opção estiver disponível. Caso contrário, abra uma issue curta pedindo um canal privado a @reilouco, sem descrever os detalhes sensíveis.

Alterações no sensor, prazos, rádio, sinal PWM, proteção, serviço, instalação privilegiada ou reversão exigem **revisão explícita do mantenedor antes da mesclagem**. O [CODEOWNERS](.github/CODEOWNERS) solicita essa revisão. A regra do projeto não equivale a uma trava técnica na branch.

A revisão deve cobrir os seguintes pontos.

1. Quais dispositivos e serviços mudam, qual é a fonte de temperatura da CPU, quando uma leitura vence e qual pedido tem prioridade.
2. Como o sistema reage a leitura antiga ou ausente, perda de rádio, atraso, encerramento do cliente, reinício e recuperação. Diferencie o comando enviado da resposta confirmada.
3. Evidências simuladas com dados fictícios, limites de tempo, impacto no processamento e combinações ainda sem confirmação. Não provoque falhas reais.
4. Preservação do consentimento local, da validação por computador, da integridade dos binários e da reversão. Mudanças de iluminação, mídia ou teclado devem manter o controle térmico separado.
5. Avaliação independente antes de recomendar uma versão para hardware. Registre a revisão e a montagem observadas.

Mantenha a refrigeração funcional durante o desenvolvimento. Não substitua um serviço em operação nem desative a verificação de identidade para reproduzir um problema.
