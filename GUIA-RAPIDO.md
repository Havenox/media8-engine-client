Imagina assim antes de começar (leia em 15 segundos):

- **O PC forte da casa (`192.168.18.18`) é a cozinha.** É ele que corta, legenda, tira fundo e finaliza o vídeo.
- **O seu computador/notebook é só o controle remoto.** Não pesa nada e não precisa ser um PC potente.
- **O assistente de IA é o garçom.** Você fala com ele em português normal e ele manda a cozinha trabalhar.

---

# PARTE 1 — Instalação (você faz só UMA VEZ na vida)

Antes de tudo: seu computador precisa estar **no mesmo Wi-Fi / internet da casa** que o PC forte, e ter **Python** instalado.

### Passo 1: Baixar a pasta do controle remoto
Abra o terminal do seu computador (no Windows: menu Iniciar → digite **PowerShell** e abra), cole o comando abaixo e aperte **Enter**:

```bash
git clone git@github.com:Havenox/media8-engine-client.git
cd media8-engine-client
```

### Passo 2: Ligar o controle remoto na cozinha e escolher sua pasta de projetos
Cole estes dois comandos (pode trocar `C:\Meus-Projetos-Video` pela pasta onde você gosta de guardar seus projetos):

```bash
python m8.py config --url http://192.168.18.18:8780 --projects-root "C:\Meus-Projetos-Video" --create-dirs
python m8.py check
```

- Apareceu **`"ok": true`** na tela? **Acabou a instalação!** Você nunca mais precisa fazer a Parte 1.
- **Detalhe importante:** nessa instalação você **NÃO** escolhe visual de vídeo, nem qual vídeo vai editar. Isso você escolhe **na hora de cada projeto**.

---

# PARTE 2 — Como guardar os arquivos de cada vídeo

Dentro da pasta `C:\Meus-Projetos-Video`, crie **uma pastinha para cada vídeo** que você quiser editar.

Dentro da pastinha do vídeo, o jeito mais organizado é assim:

```text
C:\Meus-Projetos-Video\
└── video-dra-maria-01\
    ├── brutos\        ← joga aqui o vídeo gravado na câmera ou celular
    ├── assets\        ← (opcional) logo, fotos, vídeos extras pra aparecerem na tela
    ├── referencias\   ← (opcional) vídeo de exemplo OU um bloco de notas com links do Instagram/YouTube
    └── prontos\       ← NÃO mexe: o vídeo pronto vai aparecer aqui sozinho!
```

> **Preguiça de criar subpastas?** Tudo bem! Se você só jogar o vídeo solto dentro de `video-dra-maria-01\` ele também entende. E se quiser deixar o projeto em **qualquer outra pasta** do seu PC (no Desktop, no HD externo, no Downloads), também funciona — é só mandar o caminho no chat.

---

# PARTE 3 — Como pedir a edição (1 vídeo ou 10 de uma vez!)

Abra a pasta `media8-engine-client` no seu aplicativo de assistente de IA (Antigravity, Cursor, Codex, Claude etc.) e **converse normal em português**.

### Opção A — Você não sabe o que escrever (deixa o assistente perguntar)
Escreva só:
> **"Quero editar um vídeo novo."**

O assistente vai olhar sua pasta sozinho e te perguntar só **3 coisas**:
1. **Qual projeto** (ou quais projetos) você quer fazer agora?
2. **Qual estilo visual usar?** Ele te mostra a lista dos estilos que já existem.
   - Já existe um que você gosta? Só falar o nome dele.
   - **Não existe ainda?** Manda um link de um Reels/YouTube que você curte e diz o que quer (*"cores bege e dourado, legenda limpa, cara de clínica chique"*). O assistente estuda o vídeo de referência e **cria um estilo novo** já salvo pro futuro!
3. **Quer ver antes de finalizar** (padrão) ou **já finalizar direto sem parar**?

---

### Opção B — Você já manda tudo pronto em uma mensagem só (exemplos pra copiar)

**1. Editar 1 vídeo usando um estilo que já existe:**
> *"Edita o projeto `video-dra-maria-01` no estilo `consultorio-elegancia`. Me mostra a prévia antes de renderizar."*

**2. Editar 1 vídeo criando um estilo NOVO com link do Instagram:**
> *"Edita o vídeo que está na pasta `D:\Clientes\joao-corte-1`. Ainda não tem estilo pronto: analisa esse Reels como referência `https://www.instagram.com/reel/XXXXX/`, quero fundo escuro, detalhe amarelo e legenda bem limpa. Salva esse estilo como `canal-do-joao` e me mostra a prévia antes de finalizar."*

**3. Mandar 10 vídeos de uma vez (lote):**
> *"Edita todos os 10 projetos que estão dentro de `C:\Meus-Projetos-Video` usando o estilo `canal-do-joao`. Pode preparar os 10 ao mesmo tempo e me manda os links das prévias quando estiverem prontos."*

**4. Mandar vários vídeos no piloto automático (ir dormir e acordar com tudo pronto):**
> *"Edita os 8 projetos em `C:\Meus-Projetos-Video` no estilo `consultorio-elegancia`. Pode fazer tudo no automático, sem parar pra aprovação, e salvar os vídeos finais na pasta `prontos` de cada projeto."*

---

# PARTE 4 — O que acontece depois que você manda o pedido (2 Fases)

Para você não ficar esperando tempão à toa e só depois descobrir que queria mudar uma palavra, o processo funciona em **2 passos**:

### Passo 1 — Montagem e Prévia (você assiste antes!)
O assistente sobe seus vídeos, corta silêncios e erros de fala, gera legendas, recorta o fundo onde precisa, coloca os efeitos e **PARA**.

Ele vai te mandar um link assim no chat:
`http://192.168.18.18:3010/#project/video-dra-maria-01`

Você clica nesse link, abre no navegador e **assiste na hora** (sem ter perdido tempo esperando o vídeo final renderizar).

### Passo 2 — Ajustes + Aprovação + Vídeo Final
Assistiu e quer mudar alguma coisa? Só falar no chat:

- **Mudança só nesse vídeo:**
  > *"Aos 15 segundos troca a foto de fundo por algo de consultório e corrige a palavra 'fôrma' pra 'Forma'."*
- **Mudança que você quer pra SEMPRE nesse cliente:**
  > *"Gostei, mas a partir de agora no estilo `canal-do-joao` deixa a legenda sempre um pouco menor e nunca dê zoom nos primeiros 5 segundos."*
  → O assistente anota essa regra **dentro do estilo `canal-do-joao`** (vira versão 2, versão 3...). Da próxima vez que você editar outro vídeo do João, ele **já nasce do jeito que você gosta** sem você precisar repetir!
- **Dica:** se você quiser mexer alguma cena direto com o mouse dentro daquele link da prévia, também pode — o assistente respeita e não desmancha o que você travou lá.

Ficou bonito? Só falar no chat:
> **"Aprovado! Pode renderizar."** (ou *"Aprovado os projetos 1, 2 e 3, pode renderizar todos!"*)

A cozinha finaliza os vídeos, confere sozinha se o áudio ficou bom e se nenhuma legenda ficou cortada na borda, e **baixa o `final.mp4` automaticamente dentro da pasta `prontos\` de cada projeto**.

---

# PARTE 5 — Dúvidas rápidas ("E se...?")

- **Se eu mandar 10 projetos de uma vez, vai travar o computador?**
  A fila admite até dois renders leves em paralelo e um render WebGL pesado por vez. Os vídeos são processados no servidor Media8.
- **Ele apaga meus vídeos originais do meu computador?**
  **Nunca.** Tudo o que está no seu PC continua intacto. Ele só apaga alguma coisa no servidor se você mandar explicitamente e confirmar o nome do projeto.
- **Posso mandar um vídeo direto por link (Instagram, YouTube, TikTok) sem baixar no meu PC?**
  Sim! Só colar o link no chat (ou colocar num `.txt` dentro de `referencias\`) e dizer se é **vídeo de referência** ou **vídeo pra usar na edição**. A cozinha baixa direto lá e não suja seu PC.
- **Deu erro na hora de conectar, o que faço?**
  Confira se o PC forte está ligado, se os dois estão na mesma internet e — se você estiver usando o **Codex, Claude Code ou Cursor** — verifique se o chat tem **permissão de acesso à rede/Full Access** (em modo sandbox restrito, o agente não enxerga a rede local `192.168.18.18:8780` nem o GitHub). Depois diga ao assistente: *"Roda o teste de conexão fora do sandbox pra mim"*.

*(Se algum dia quiser ver a cola dos comandos completos, eles ficam em [README.md](./README.md)).*

## Aplicar um estilo de edição

Consulte `m8.py edit-presets` e escolha `edit_preset` na spec. Se o cliente tiver identidade cadastrada, informe `brand_kit`. Use `overrides` para mudanças explícitas do projeto e informe `override_reason` ao alterar identidade de marca ou um campo travado.

Para reaproveitar uma análise, consulte `m8.py ref-profiles ID --revision N --breakdown`. Se o recorte pedir revisão da máscara, inspecione as imagens e registre o parecer antes de repetir o recorte. Ao compilar, gere a folha com `m8.py visual-qa PROJETO --capture`.

Para uma técnica específica, use `python m8.py skills-list` e consulte só o manual pertinente com `python m8.py skills-read ID@1.0.1`. O [playbook do agente](.agents/skills/editar-video-m8/SKILL.md) detalha como posicionar efeitos na fala ou música e aprovar a revisão antes do Studio.

## Baixar uma lista de vídeos

Use `python m8.py download-batch --urls-file links.txt --out episodios`. O padrão é Full HD. Para arquivos mais leves, acrescente `--resolution 720p --mode light`. Peça `--resolution 4k` explicitamente para baixar até 4K. Se o lote parar, repita o mesmo comando com a mesma lista. [Exemplos e opções](README.md#download-de-episódios-em-lote)

## Engenharia reversa de séries

- Quando o usuário fornecer vários vídeos da mesma série ou estilo, use `m8_rea_analyze_series` ou `python m8.py rea-series` para obter um único `ref-profile` consolidado. Para mais de 8 episódios, proponha e confirme antes de iniciar uma amostra estratificada de 6 a 10 episódios do início, meio e fim ou a série completa.
- Declare `rea_coverage: N/M` em todo dossiê, resumo ou entrega que use REA. Informe separadamente os episódios examinados por transcrição ou por quadros. Identifique análises parciais ou por amostra explicitamente.
- A primeira resposta contém o identificador do job e do lote. Acompanhe com `m8.py batch-wait <batch_id>`. Use `m8.py job-episodes <job_id>` para ver os episódios, `m8.py cancel <job_id> --episode <episode_id>` para cancelar um episódio, `m8.py cancel <job_id>` para cancelar a série e `m8.py cancel-batch <batch_id>` para cancelar o lote. Use `rea-series --series-id <id> --resume` para retomar com reaproveitamento das evidências.

## Escopo do pedido e aprovação

Em workspaces e projetos da Media8, aplique as regras deste repositório e da skill `editar-video-m8` antes do modo automático da skill genérica `editor-video`.

1. **Investigar ou diagnosticar.** Trabalhe em leitura. Entregue o diagnóstico e aguarde a decisão do editor. Preserve a receita e o HTML, sem compilar ou renderizar.
2. **Editar, corrigir ou ajustar.** Atualize a receita, use `scene-compile` para recompilar, rode Visual QA e entregue o link do HyperFrames Studio com a revisão e o `composition_hash`. Pare até o editor se pronunciar. As edições passam pela receita e pelo compilador.
3. **Aprovar após revisão.** Quando o editor disser “aprovado, pode renderizar”, registre a nota do aval com `m8_project_approve` ou `m8.py approve <slug> --hash <hash-revisado> --note "Aval do editor"` e só então execute o render `delivery`. Reconheça alertas de QA explícitos com `--acknowledge-qa-warnings` apenas quando o editor os aceitar.
4. **Editar e renderizar no mesmo pedido.** Com autorização explícita do editor no prompt inicial, use `visual_qa_mode=autopilot`, `autopilot_authorized=true` e `authorization_note` registrando o aval. Conclua Visual QA para o hash atual antes de renderizar.

## SemVer e publicação

Use `PATCH` para correções, documentação e ajustes internos. Use `MINOR` para rotas ou funcionalidades retrocompatíveis. Use `MAJOR` para quebras de contrato. Publique a engine primeiro. O `min_server_version` do cliente deve ser menor ou igual ao `engine_version` que já responde em `GET http://localhost:8780/health` antes de publicar o cliente em `main`.

## Atualizar o cliente

Execute `python m8.py update` ou `.\update.ps1` na branch `main` com acesso à LAN e ao Git remoto. O atualizador verifica as versões mínimas dos dois lados antes de aplicar fast-forward e convive normalmente com pastas locais de trabalho (`projetos/`, `.production/`). Em `.env`, defina `M8_AUTO_UPDATE=off|notify|on` (o padrão é **`on`**): `off` exibe apenas a compatibilidade no `check`, `notify` avisa sobre versão disponível com cache de cinco minutos e `on` aplica a atualização compatível automaticamente ao executar `check` (com timeout de `15s` no `check` e `30s` no `update`, configurável via `M8_UPDATE_TIMEOUT`).

**Pare imediatamente** se o JSON de `check` ou `update` trouxer `reload_required: true` ou `reload_skills: true`. Antes de responder ao usuário, citar comandos ou executar qualquer outro comando, releia do disco cada arquivo em `reload_files`. Se a lista estiver ausente ou vazia, releia `AGENTS.md` e `.agents/skills/editar-video-m8/SKILL.md`. Se um caminho tiver sido removido pela atualização, confirme a ausência e descarte as instruções antigas. Na resposta, confirme em uma linha quais arquivos foram atualizados e relidos, mesmo quando o pedido for apenas uma pergunta ou diagnóstico.


## Projetos e fila de mídia

`python m8.py projects` lista o catálogo sem calcular tamanhos. Use `--tier hot`, `--tier warm` ou `--tier cold` para filtrar e `--sizes` para ver os MBs. Confira no terminal os avisos de tamanhos parciais e tiers indisponíveis.

Os comandos pesados já enfileiram e aguardam o resultado. Em paralelo, use `--batch <lote>` com `batch-wait <lote>` ou `--no-wait` para receber o ticket. Ctrl+C encerra sua espera e mantém o job. Use `python m8.py job <id>` para acompanhar ou `python m8.py cancel <id>` para solicitar o cancelamento.

## Voz, narração e dublagem (`m8.py voice`)

Use `python m8.py voice generate --project <slug> --brand-kit <kit> --text "..."` para gerar narração aplicando voz, efeitos e glossário fonético do Brand Kit. Use `voice dub` para dublar vídeos do projeto e `voice stories` para montar diálogos multi-track. Comandos pesados aceitam `--request-id`, `--batch` e `--no-wait`. [Comandos completos no README](README.md#alterações-da-versão-160).

## Asset Library, Overlay Profiles e Lip-Sync (`m8.py` 1.7.0+)

```powershell
# Descobrir assets e perfis complementares disponíveis (incluindo aliases)
python m8.py assets list
python m8.py overlay-profiles list
python m8.py overlay-profiles resolve popcine_ciclope

# Promover um apresentador/recurso de um projeto HOT para a biblioteca central
python m8.py assets promote --from-project meu-projeto --id ciclope-professor --version 1.0.0 --type character_25d --name "Ciclope Professor" --entrypoint character.svg --file hf/assets/character.svg=character.svg --file hf/assets/rig.json=rig.json

# Compilar já aplicando um overlay-profile e extrair envelope vocal
python m8.py compile meu-projeto --spec spec.json --overlay-profile popcine_ciclope
python m8.py voice-envelope meu-projeto
```
