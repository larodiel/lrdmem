# lrdmem — memória de bots (fontes somente leitura)

Documento de design. Data: 2026-12-04. Autor da ideia: Victor Larodiel.
Parte do modelo v2 (`docs/specs/2026-10-29-lrdmem-v2-memory-model-design.md`).

## 1. Intenção e porquê

Hoje uma parte do trabalho é feita por bots, agentes de vida longa com casa própria, persona e memória. O exemplo
local são os bots da Orca em `~/.orca/bots/<bot>/`. A memória deles fica fora do store do lrdmem, e isso causa três
problemas:

1. **Humanos e outros agentes não enxergam o que o bot aprendeu.** Um playbook de QA aprendido pelo bot de QA não
   aparece em `lrdmem find` numa sessão do Claude Code.
2. **O bot não recebe a memória compartilhada.** A casa do bot não é um checkout git, então `resolve()` devolve `None`
   e os hooks não fazem nada: o bot fica sem `_global/` e sem `<env>/_global/`.
3. **Cada ferramenta tem seu formato.** Para não perseguir cada uma, o lrdmem precisa de uma abstração pequena.

### O que o mercado faz (pesquisa de 2026-12-04)

| Ferramenta | Layout | Quem escreve |
|---|---|---|
| Orca | `bot.json`, `SOUL.md`, `MEMORY.md` (um fato datado por linha, `- YYYY-MM-DD texto`), `memory/<topic>.md`, `memory/journal/YYYY-MM.md` (`- data \| item #N \| status \| título`) | o bot, e a Orca num "tidy-up" que reescreve o `MEMORY.md` por refs de linha; linha removida fora de `orca bot memory forget` volta |
| OpenClaw (e NemoClaw) | `SOUL.md`, `MEMORY.md` curado, `memory/YYYY-MM-DD.md` diário, `USER.md`, `IDENTITY.md`, `AGENTS.md` | o bot; diários "destilados" para o `MEMORY.md` |
| Hermes Agent | `~/.hermes/memories/MEMORY.md` e `USER.md`, entradas separadas por delimitador, sem schema, com limite de caracteres | tool `memory` (add/replace/remove) |
| Claude memory tool | `/memories/*` livre, mapeado pela aplicação | comandos de arquivo |
| Letta, Mem0, LangGraph, CrewAI | servidor, banco vetorial/grafo, SQLite/Postgres | API |

Quase todas as ferramentas usam Markdown em disco, no mesmo padrão "SOUL + MEMORY índice + tópicos + diário". Um
adaptador desse padrão cobre Orca, OpenClaw e Hermes. As ferramentas que só falam por API ficam de fora (§3).

### Fatos da Orca que restringem o desenho

Lidos do bundle `Orca.app` e de `~/.orca/bots/*/AGENTS.md`:

- O bot roda com a casa como cwd ("Your home is the current folder").
- A Orca já injeta o `MEMORY.md` no início da sessão, rotulado como notas para consulta e não instruções, com corte em
  ~200 linhas, além dos tópicos.
- A Orca reescreve `AGENTS.md`, `CLAUDE.md` e `bot.json`, e num tidy-up periódico reescreve o `MEMORY.md`.
- Ela não versiona a casa: não há git.

Consequência: **o lrdmem nunca escreve na casa de um bot** (a Orca desfaria a escrita e brigaria com o tidy-up) e
**nunca reinjeta a memória própria do bot** (seria duplicada).

## 2. Metas

- G1. **Fonte de bot:** uma pasta fora do store, declarada na config do dispositivo e lida no lugar, sem cópia nem
  escrita.
- G2. **Adaptadores** para os formatos Orca e OpenClaw no MVP. Hermes entra pelo mesmo caminho quando o delimitador
  estiver confirmado (§10).
- G3. Memórias e experiências de bot aparecem em `list`, `find` e no MCP (que roda esses comandos), rotuladas como de bot e visíveis
  só no ambiente do bot.
- G4. Sessão iniciada na casa de um bot recebe os índices de `_global/` e `<env>/_global/`, mas não a memória própria
  do bot.
- G5. Novo comando `lrdmem bots`, que lista os bots detectados, o formato, o ambiente, as contagens e os problemas.
- G6. Todas as invariantes de segurança continuam valendo (§7).

## 3. Não-metas

- Escrever, corrigir, migrar ou "lintar e consertar" arquivos de bot.
- Sincronizar a memória de bot entre dispositivos: ela é local, como a casa do bot.
- Promover fato de bot para memória do store. Isso fica para depois (§9), a partir do uso real.
- Fontes que só existem por API (Letta, Mem0, LangGraph, CrewAI): a invariante 10 proíbe rede fora do git e do
  `update`. Um import de `.af` (Letta) pode virar spec própria.
- Injeção por arquivo (`PreToolUse`/`PostToolUse`) para bots. O bot edita arquivos em worktrees cujo cwd de hook
  continua sendo a casa. Fica para uma fase 2, depois de medir.
- Arestas, evidências, revisões ou consolidação apontando para nós de bot: o store não referencia o que não controla,
  e o tidy-up da Orca muda essas linhas sem aviso.
- Incluir bots em `export`/`visualize`: o HTML exportado é feito para ser compartilhado.

## 4. Configuração

Uma chave nova na config do dispositivo, no mesmo formato de `enroll` (caminho absoluto → ambiente):

```json
"bots": {
  "/Users/me/.orca/bots": "work",
  "/Users/me/.orca/bots/home-cleanup": "personal",
  "/Users/me/.openclaw/workspace": "personal"
}
```

- Um caminho pode ser **raiz de bots** (cada subpasta direta que um adaptador reconhece é um bot) ou **casa de um bot**
  (a própria pasta é reconhecida).
- O prefixo mais longo vence e só casam segmentos inteiros, como em `enroll`. A busca de prefixo passa a ser um helper
  único usado por `enroll` e `bots` (*reuse before you write*).
- Ambiente que o store não tem: o bot é listado em `lrdmem bots` com o problema `unknown environment` e não aparece em
  mais nenhum lugar.
- CLI: `lrdmem config bots PATH ENV` adiciona e `lrdmem config bots PATH --remove` remove. Todo flag novo entra em
  `README.md#commands` (`test_cli`).

`LRDMEM_STORE` e o resto da config não mudam. Os testes usam `LRDMEM_CONFIG` temporário e `HOME` falso.

## 5. Modelo

### 5.1 Bot

```python
@dataclass(frozen=True)
class Bot:
    name: str        # nome da pasta da casa; é o id usado nas refs
    title: str       # bot.json "name" (Orca), IDENTITY.md (OpenClaw), senão o nome da pasta
    home: Path
    env: str
    format: str      # "orca" | "openclaw"
```

Detecção por adaptador, em ordem, e o primeiro que reconhecer vence:

| Formato | Reconhece quando |
|---|---|
| `orca` | `bot.json` é um objeto JSON e existe `MEMORY.md` |
| `openclaw` | `SOUL.md` e `MEMORY.md` existem e não há `bot.json` |

Nome de pasta que começa com `.` ou `_`, ou que não casa `[a-z0-9][a-z0-9._-]*` (o mesmo critério de slug do
`learn`), não vira bot.

### 5.2 O que vira nó

Os nós de bot são subclasses de `Memory` e `Experience` (`BotMemory`, `BotExperience`, em `bots.py`) com um campo
`bot` e uma `ref` própria, para que `find`, `list` e o MCP os tratem como os outros nós sem mudar o `store.py`. A ref é `bot:<env>/<bot>/<id>`. O prefixo `bot:` nunca
colide com refs do store, e `Store.node()` recusa esse prefixo, de modo que arestas e evidências não conseguem
apontá-lo.

| Arquivo | Nó | id | Campos |
|---|---|---|---|
| `MEMORY.md`, cada linha `- ...` | Memory, `memory_type: semantic`, `state: active` | `fact-<sha1(texto)[:8]>` | `created` = data no início da linha, se houver; descrição = a linha sem a data |
| `memory/<topic>.md` | Memory, `semantic`/`active` | `<topic>` (stem) | descrição = primeiro `# título`, senão a primeira linha não vazia; frontmatter, se houver, é lido com o parser atual e ignorado quando inválido |
| `USER.md` (OpenClaw) | Memory, `type: user` | `user` | corpo inteiro |
| `memory/journal/YYYY-MM.md` (Orca), cada linha | Experience, `kind: outcome` se o status for `done`, senão `execution` | `<data>-<sha1(linha)[:8]>` | `date`, `ref` = `item #N` quando houver |
| `memory/YYYY-MM-DD.md` (OpenClaw) | Experience, `kind: execution` | `<YYYY-MM-DD>` | corpo inteiro |

`SOUL.md`, `AGENTS.md`, `CLAUDE.md`, `IDENTITY.md`, `bot.json` e qualquer outro arquivo **não são memória**: dizem
quem o bot é, não o que ele aprendeu.

O id dos fatos e das linhas de diário vem do conteúdo. Quando o tidy-up reescreve uma linha, ela vira outro nó. Isso é
aceitável porque nada no store guarda essas refs (§3).

### 5.3 Leitura defensiva

A casa de um bot é escrita por um agente, então tudo nela é dado não confiável:

- Arquivos são abertos com `O_NOFOLLOW`. Symlink, arquivo fora da casa (depois de `resolve()`) ou subpasta que é
  symlink são pulados e reportados em `lrdmem bots`.
- Teto de 256 KiB por arquivo, 500 arquivos de tópico por bot e 2.000 linhas por índice ou diário; o excedente é
  ignorado e reportado.
- Texto é decodificado com `errors="replace"` e passa por `printable()` antes de sair por hook, CLI ou MCP.
- **Segredo:** um nó cujo texto casa `SECRET` não sai em lugar nenhum. `lrdmem bots` e `lint` reportam só o caminho e
  a linha, nunca o valor.

## 6. Superfícies

### 6.1 Hook `session-start` na casa de um bot

Hoje `_scope()` devolve `None` fora de um checkout. A mudança: quando `resolve_or_enroll()` não acha repo e o cwd
resolvido é a casa de um bot configurado (ou fica dentro dela), o escopo vira `(store, cfg, env, repo=None,
bot=<Bot>)`.

O hook injeta:

- o cabeçalho de sempre, com `bot \`<name>\`, environment \`<env>\`` no lugar do repositório e o `CAVEAT` de dado de
  referência;
- os índices `_global/MEMORY.md` e `<env>/_global/MEMORY.md`, filtrados por `triggers.repos` como hoje, com as
  memórias limitadas a outros repositórios escondidas (o bot não tem repo, então toda memória com `triggers.repos` sai);
- uma linha dizendo que a memória própria do bot é carregada pela ferramenta do bot e não é repetida;
- lint, decisões e obrigações pendentes do ambiente, como hoje.

Os outros eventos (`inject`, `stop`, checks) não fazem nada com escopo de bot no MVP: `repo=None` não tem triggers de
caminho nem obrigações por repo.

Se o cwd for um checkout opt-in, o repo vence. Bot trabalhando dentro de um worktree recebe o contexto do repo, como
qualquer agente.

### 6.2 `learn` e `experience add` a partir da casa de um bot

`--scope env` e `--scope global` funcionam, com o ambiente do bot. `--scope repo` é recusado com
`a bot home is not a repository; use --scope env`. Assim o bot consegue registrar no store o que vale para o ambiente
sem escrever na própria casa.

### 6.3 Leitura no CLI e no MCP

- `lrdmem bots`: tabela `bot | format | env | memories | experiences | problems`. `lrdmem bots NAME` lista os nós do bot
  (ref, descrição). `--json` segue o padrão dos outros comandos.
- `list` e `find` incluem os nós de bot do ambiente em foco (o ambiente resolvido, o `--env` passado ou o do
  bot da sessão), marcados `[bot:<name>]`. Bots de outros ambientes nunca aparecem: projetos ficam isolados (anti-meta
  do v2).
- MCP: as ferramentas de busca existentes devolvem nós de bot com `"bot": "<name>"`, e o MCP continua sem ferramenta
  de escrita.
- `recall`, `for`, `hot`, `associate`, `consolidate`, `digest`, `usage`, `graph`, `export` e `visualize` não mudam.

### 6.4 `lint`

`lint` não aplica regras de formato a arquivos de bot. Para cada bot do ambiente ele acrescenta só os problemas de
§5.3 (symlink, teto, segredo, ambiente desconhecido), prefixados `bot:<name>:`.

## 7. Invariantes de segurança

| # | Efeito desta mudança |
|---|---|
| 3, 7 | Nenhuma escrita nova fora de `write.py`; casas de bot nunca são escritas; `learn` de bot vai para o store pelo caminho de sempre |
| 5 | Texto de bot passa por `printable()` e sai rotulado como dado de referência; o hook nunca levanta erro por arquivo de bot ruim |
| 6 | Casas de bot nunca entram em `sync`, commit ou push |
| 9 | MCP continua só leitura; os argumentos continuam sem aceitar caminho, então não dá para pedir "leia este bot em /x" |
| 10 | Nenhuma rede |

E uma nova, a 11: **o lrdmem nunca abre um arquivo de bot para escrita, e nunca segue symlink ao ler um.** Ela vai para
a lista do `AGENTS.md`.

## 8. Testes (TDD, herméticos)

As fixtures são casas de bot inventadas, criadas em diretório temporário, nunca cópias de bots reais
(`demo-assets-invented-content`). Os testes ficam em `tests/test_bots.py`, mais casos em `test_hooks`, `test_cli` e
`test_mcp`:

- Detecção: Orca, OpenClaw, pasta não reconhecida, nome inválido, raiz de bots contra casa única, prefixo mais longo.
- Parse: linha de índice com e sem data, tópico com e sem `#`, frontmatter inválido em tópico, diário Orca com
  `done`/outro status, diário OpenClaw.
- Defesa: tópico symlink para fora da casa, subpasta `memory` symlink, arquivo acima do teto, segredo em fato (não sai em
  `find`, `search` nem MCP; `bots` mostra o caminho e não o valor).
- Isolamento: bot de `work` invisível em `find --env personal`; ambiente desconhecido só em `lrdmem bots`.
- Hook: session-start na casa e numa subpasta da casa injeta `_global` e `<env>/_global` e **não** o `MEMORY.md` do bot;
  checkout opt-in vence a casa; casa ilegível não quebra o hook.
- `learn --scope repo` na casa é recusado; `--scope env` grava em `<env>/_global/`.
- Nenhuma escrita: um teste compara o mtime e o conteúdo de toda a casa antes e depois de cada comando.
- `Store.node("bot:...")` devolve `None`; `lint` reporta uma evidência ou aresta com ref `bot:` como não resolvida.

## 9. Depois do MVP (não neste trabalho)

- `lrdmem bots promote <bot> <id> --scope env`: copia um fato ou tópico para o store como `candidate` pelo `write.py`,
  com uma experience que cita o arquivo do bot como origem.
- Injeção por arquivo para bots trabalhando em worktrees (§3), se o uso mostrar falta.
- Adaptador Hermes (§10) e, se houver demanda, import de `.af`.

## 10. Perguntas abertas

1. **Hermes:** qual delimitador separa as entradas de `MEMORY.md`/`USER.md`? As fontes de terceiros divergem. Precisa
   de um arquivo real ou do código antes do adaptador.
2. **O plugin do Claude Code carrega nas sessões de bot da Orca?** A Orca instala o próprio `claude-hook.sh`. Isso
   precisa ser confirmado numa sessão de bot real antes de prometer G4 na documentação.
3. **Ambiente padrão de uma raiz de bots:** os bots de `~/.orca/bots` podem pertencer a ambientes diferentes, e o
   prefixo mais longo resolve isso por casa. Falta decidir se basta ou se a config deve ler `bot.json` para mapear.

## 11. Arquivos afetados

| Arquivo | Mudança |
|---|---|
| `lrdmem/bots.py` (novo) | `Bot`, detecção, adaptadores Orca/OpenClaw, leitura defensiva, problemas |
| `lrdmem/config.py` | chave `bots` com default `{}` |
| `lrdmem/write.py` | busca de prefixo extraída para um helper usado por `enroll` e `bots` |
| `lrdmem/store.py` | nenhuma: `node()` já não resolve `bot:` |
| `lrdmem/cli.py` (`find`, `list`) | incluir nós de bot do ambiente em foco; o MCP herda pelo CLI |
| `lrdmem/hooks/__init__.py` | escopo de bot no `session-start` |
| `lrdmem/learn.py` (`scope_folder`, usado também por `experience add`) | ambiente vindo do bot; `--scope repo` recusado |
| `lrdmem/lint.py` | problemas de bot |
| `lrdmem/cli.py` | `bots`, `config bots` |
| `README.md#commands`, `docs/guide.md`, `site/` | documentação dos comandos novos |
| `AGENTS.md` | invariante 11 e `bots.py` no mapa |
