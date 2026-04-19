# A.L.M.A — Assistente Livre Modular Aberto

Gerencie arquivos com linguagem natural. Sem internet. Sem nuvem. Sem rastreamento.

---

## Sobre o projeto

O ALMA e um assistente desktop que interpreta comandos em portugues e executa
operacoes de gerenciamento de arquivos no sistema operacional. O usuario digita
frases como `apague rascunho.txt` ou `mova relatorio.pdf para Trabalho` e o
sistema localiza, confirma e executa a acao sem que seja necessario abrir o
explorador de arquivos.

Desenvolvido como projeto de conclusao do curso Tecnico em Informatica para
Internet na ETEC Francisco Morato, SP, em 2026.

**Principios**

- Local-first: nenhum dado sai do dispositivo do usuario
- Offline: funciona sem nenhuma conexao com a internet
- Codigo aberto: licenca MIT, auditavel e modificavel por qualquer pessoa
- Sem rastreamento: nenhuma telemetria ou coleta de dados

---

## Requisitos

| Componente    | Versao minima |
|---------------|---------------|
| Python        | 3.10          |
| customtkinter | qualquer      |
| Sistema       | Linux, Windows (macOS em testes) |
| RAM           | ~80 MB em uso |

---

## Instalacao

### Linux (Ubuntu, Debian, Mint)

```bash
sudo apt update && sudo apt install python3 python3-pip -y
pip3 install customtkinter
python3 alma.py
```

### Linux (Arch, Manjaro)

```bash
sudo pacman -S python python-pip
pip install customtkinter
python alma.py
```

### Windows

```powershell
# Baixar Python em python.org
# Marcar "Add Python to PATH" durante a instalacao

pip install customtkinter
python alma.py
```

### Ambiente virtual (recomendado para desenvolvimento)

```bash
python3 -m venv .venv
source .venv/bin/activate   # Linux e macOS
# .venv\Scripts\activate    # Windows

pip install customtkinter
python alma.py
```

---

## Uso rapido

Abra o programa e digite um comando no campo inferior.

```
crie relatorio.txt
crie pasta Projetos/Python/2026
mova relatorio.pdf para Backup
renomeie rascunho.txt para rascunho_final.txt
apague foto_antiga.jpg
abra documento.pdf
liste
liste Downloads
```

O ALMA aceita multiplas tarefas em uma unica sentenca:

```
oi, crie pasta Backup e mova dados.csv para ela
crie notas.txt e abra ele
```

---

## Comandos disponiveis

### Criar arquivo

Cria um arquivo em `Documentos/A.L.M.A/`. Arquivos `.txt` abrem editor automaticamente.

```
crie relatorio.txt
gere config.json
faca backup.zip
```

Variacoes aceitas: `crie`, `criar`, `faca`, `gere`, `gera`, `adicione`

---

### Criar pasta

Cria uma pasta, incluindo subpastas, em `Documentos/A.L.M.A/`.

```
crie pasta Projetos
crie pasta Projetos/Python/2026
mkdir src/lib
```

Variacoes aceitas: `crie pasta`, `nova pasta`, `mkdir`, `novo diretorio`

---

### Mover arquivo

Localiza o arquivo e move para o destino indicado. Se o destino nao existir,
pergunta se deseja criar.

```
mova relatorio.pdf para Backup
leve foto.jpg para Imagens
transfere notas.txt para Trabalho/2026
```

Variacoes aceitas: `mova`, `move`, `transfere`, `leve`, `envie`, `coloque`

---

### Renomear arquivo

Renomeia um arquivo mantendo-o na mesma pasta.

```
renomeie rascunho.txt para relatorio_final.txt
mude o nome de foto.jpg para foto_2026.jpg
```

Variacoes aceitas: `renomeie`, `renomeia`, `mude o nome de`, `chame de`

---

### Remover arquivo

Localiza e remove o arquivo apos confirmacao.

```
apague foto_antiga.jpg
delete cache.tmp
exclua log_antigo.log
```

Variacoes aceitas: `apague`, `remova`, `delete`, `destrua`, `exclua`, `elimine`

---

### Abrir arquivo

Abre o arquivo com o programa padrao do sistema operacional.

```
abra relatorio.pdf
veja foto.jpg
open readme.txt
```

Variacoes aceitas: `abra`, `abrir`, `abre`, `veja`, `mostra`, `visualize`, `open`

---

### Listar arquivos

Exibe a arvore de arquivos de uma pasta.

```
liste
liste Downloads
ls Projetos
```

Sem argumento: lista a pasta `A.L.M.A`. Com argumento: busca e lista a pasta indicada.

---

### Desfazer

O botao `desfazer` na barra inferior desfaz a ultima acao executada.
Acoes reversiveis: mover, criar, renomear.
Exclusao nao pode ser desfeita nesta versao.

---

## Interface

O programa tem tres abas:

- **Log** — historico completo de todas as operacoes executadas
- **Chat** — interface conversacional com bolhas de mensagem
- **Comandos** — catalogo completo com todos os comandos clicaveis

---

## Estrutura do projeto

```
alma/
├── alma.py       Codigo principal (unico arquivo)
├── README.md     Este documento
└── LICENSE       Licenca MIT
```

O arquivo `alma.py` esta organizado em secoes marcadas por comentarios:

| Secao                | Conteudo                                        |
|----------------------|-------------------------------------------------|
| PALETA DE CORES      | Dicionario C{} — editar aqui para mudar cores   |
| CONFIGURACAO         | Pastas de busca, leitura e escrita de config    |
| CATALOGO             | Textos exibidos na aba Comandos                 |
| CONTEXTO DE SENTENCA | Resolucao de pronomes (ele, ela, isso)          |
| PARSER MULTI-TAREFA  | Divisao da entrada em tarefas e lista de REGRAS |
| HISTORICO DE ACOES   | Pilha para o botao desfazer                     |
| BUSCA NO FS          | Varredura recursiva de arquivos e pastas        |
| JANELAS SECUNDARIAS  | Selecao, Confirmacao, Conteudo, Config          |
| JANELA PRINCIPAL     | AlmaApp — interface e despacho de acoes         |

---

## Como adicionar um novo comando

**1. Adicionar a regra no parser** (em REGRAS[])

```python
Regra("meu_comando",
    r"(?:minha_palavra|variacao)\s+(.+)$",
    ("arquivo",),
),
```

**2. Registrar no despachante** (em `_despachar()`)

```python
acoes = {
    # ...
    "meu_comando": lambda: self._meu_comando(grupos[0]),
}
```

**3. Implementar o metodo** (em `AlmaApp`)

```python
def _meu_comando(self, nome: str):
    nome = nome.strip()
    # logica aqui
```

---

## Modificar as cores

Todas as cores estao no dicionario `C` no inicio do arquivo.
Para mudar o tema inteiro, edite apenas esse dicionario.

```python
C = {
    "acento":  "#22c55e",   # cor principal
    "acento2": "#16a34a",   # hover
    # ...
}
```

---

## Problemas conhecidos

| Problema | Causa | Solucao |
|----------|-------|---------|
| ModuleNotFoundError: customtkinter | Dependencia nao instalada | `pip install customtkinter` |
| Arquivo nao encontrado | Pasta nao esta ativa | Abrir configuracoes e ativar a pasta |
| PermissionError ao deletar | Sem permissao de escrita | Windows: executar como Administrador |
| Config corrompida ao iniciar | JSON editado com erro | Deletar `~/.alma_config.json` |
| Busca lenta | Muitas pastas ativas | Desativar pastas nao usadas |

---

## Equipe

| Nome                  | Papel         |
|-----------------------|---------------|
| Augusto Luz de Morais | Desenvolvimento |
| Guilherme Augusto     | Desenvolvimento |
| Nicolas Jose          | Desenvolvimento |

ETEC Francisco Morato — Informatica para Internet — SP — 2026

---

## Contribuindo

```bash
git clone https://github.com/seu-usuario/alma.git
cd alma
python -m venv .venv
source .venv/bin/activate
pip install customtkinter
python alma.py
```

Padrao de commits:

```
feat: adiciona comando pesquisar
fix: corrige encoding de nomes com acentos no Windows
docs: atualiza README com instrucoes de instalacao
style: aplica paleta de cores verde oficial
```

