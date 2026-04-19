from __future__ import annotations  # Compatibilidade Python 3.9 para anotacoes de tipo

import re
import os
import shutil
import string
import platform
import threading
import subprocess   # Substituiu os.system (mais seguro contra injecao de comandos)
import json
import collections  # Para deque eficiente no historico
from pathlib import Path
import customtkinter as ctk

# =================================================================
#  A.L.M.A v1
#  Interface com abas Log / Chat / Comandos
#  Botao de desfazer ultima acao
#  Acoes: criar, mover, renomear, remover, abrir, listar
#  Parser multi-tarefa com resolucao de pronomes
# =================================================================

SISTEMA     = platform.system()
HOME        = Path.home()
CONFIG_FILE = HOME / ".alma_config.json"

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")

# =================================================================
#  PALETA DE CORES
# =================================================================
C = {
    "fundo":        "#090e09",
    "painel":       "#0f1a0f",
    "painel2":      "#131f13",
    "borda":        "#1e3a1e",
    "acento":       "#22c55e",
    "acento2":      "#16a34a",
    "acento_dim":   "#14532d",
    "erro":         "#ef4444",
    "ok":           "#22c55e",
    "aviso":        "#f59e0b",
    "texto":        "#dcfce7",
    "dim":          "#4b6b4b",
    "destaque":     "#0d2010",
    "aba_ativa":    "#0d2010",
    "aba_inativa":  "#0f1a0f",
    "chat_usuario": "#0d2233",
    "chat_alma":    "#0a1f0d",
}

FM  = ("Consolas", 12)
FMS = ("Consolas", 10)
FT  = ("Consolas", 18, "bold")
FL  = ("Consolas", 11)
FLS = ("Consolas", 9)
FB  = ("Consolas", 11, "bold")
FBB = ("Consolas", 13, "bold")

# =================================================================
#  CONFIGURACAO DE PASTAS
# =================================================================

def get_pastas_fixas() -> list[Path]:
    if SISTEMA == "Windows":
        return [HOME / "Documents", HOME / "OneDrive" / "Documents"]
    return [HOME / "Documentos", HOME / "Documents"]

def get_pastas_candidatas() -> list[Path]:
    if SISTEMA == "Windows":
        base = [HOME/"Downloads", HOME/"Desktop", HOME/"Pictures",
                HOME/"Videos", HOME/"Music", HOME/"OneDrive"]
        for letra in string.ascii_uppercase:
            d = Path(f"{letra}:\\")
            if d.exists() and str(d) not in [str(p) for p in base]:
                base.append(d)
    else:
        base = [HOME/"Downloads", HOME/"Desktop", HOME/"Pictures",
                HOME/"Videos", HOME/"Music",
                Path("/mnt"), Path("/media"), Path("/opt")]
    return [p for p in base if p.exists()]

def carregar_config() -> dict:
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except json.JSONDecodeError:
            CONFIG_FILE.rename(CONFIG_FILE.with_suffix(".json.bak"))
        except Exception:
            pass
    return {"pastas_ativas": [str(p) for p in get_pastas_candidatas()]}

def salvar_config(config: dict) -> None:
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"[ALMA] Erro ao salvar configuracao: {e}")

def get_pastas_busca_ativas() -> list[Path]:
    config = carregar_config()
    ativas = [Path(p) for p in config.get("pastas_ativas", [])]
    custom = [Path(p) for p in config.get("pastas_custom", [])]
    vistas, resultado = set(), []
    for p in get_pastas_fixas() + ativas + custom:
        k = str(p)
        if k not in vistas:
            vistas.add(k)
            resultado.append(p)
    return resultado

def get_bloqueados() -> set[str]:
    if SISTEMA == "Windows":
        return {"$Recycle.Bin", "System Volume Information", "Recovery",
                "PerfLogs", "Config.Msi", "Windows", "WindowsApps"}
    return {"proc", "sys", "dev", "run", "boot", "lost+found"}

# =================================================================
#  CATALOGO DE COMANDOS
# =================================================================
CATALOGO = [
    ("CRIAR ARQUIVO",   "crie relatorio.txt",
     "Cria um arquivo no diretorio A.L.M.A/Documentos.\n"
     "Variacoes: criar, faca, gere, novo, adicione.\n"
     "Detecta extensoes automaticamente (.txt, .py, .json, etc.)"),
    ("CRIAR PASTA",     "crie pasta Projetos/Python/2025",
     "Cria uma pasta (e subpastas) no diretorio A.L.M.A.\n"
     "Variacoes: criar pasta, faca pasta, novo diretorio, mkdir.\n"
     "Suporta hierarquia: Pasta/Subpasta/SubSubpasta"),
    ("MOVER",           "mova relatorio.txt para Downloads",
     "Localiza o arquivo e move para a pasta de destino.\n"
     "Variacoes: move, transfere, leve, envie, coloque, jogue.\n"
     "Destino pode ser nome de pasta ou caminho completo."),
    ("RENOMEAR",        "renomeie relatorio.txt para relatorio_final.txt",
     "Renomeia um arquivo mantendo-o na mesma pasta.\n"
     "Variacoes: renomeia, renomear, mude o nome, chame de.\n"
     "Sintaxe: renomeie ARQUIVO para NOVO_NOME"),
    ("REMOVER",         "apague foto.jpg",
     "Localiza e remove o arquivo apos confirmacao.\n"
     "Variacoes: remova, delete, destrua, exclua, elimine.\n"
     "Sempre pede confirmacao antes de deletar."),
    ("ABRIR",           "abra documento.pdf",
     "Abre o arquivo com o programa padrao do sistema.\n"
     "Variacoes: abrir, mostra, visualize, exiba, veja, ver.\n"
     "Funciona com qualquer tipo de arquivo."),
    ("LISTAR",          "liste",
     "Lista todos os arquivos na pasta A.L.M.A (arvore).\n"
     "Variacoes: listar, ls, dir, mostrar arquivos, exibir arquivos.\n"
     "Com nome de pasta: 'liste Downloads' lista aquela pasta."),
    ("PRONOMES",        "crie notas.txt e abra ele",
     "O ALMA resolve referencias ao ultimo item mencionado.\n"
     "Pronomes: ele, ela, isso, este, esse, o mesmo, a mesma.\n"
     "Funciona em cadeia: 'crie X, mova ele para Y, abra ele'"),
    ("MULTI-TAREFA",    "oi, crie pasta Backup e mova dados.csv para ela",
     "Varios comandos em uma unica sentenca.\n"
     "Conectores: e, e depois, em seguida, apos isso, por fim.\n"
     "O ALMA identifica e executa cada tarefa em sequencia."),
    ("DESFAZER",        "botao Desfazer (seta na barra inferior)",
     "Desfaz a ultima acao executada (mover, criar, renomear).\n"
     "Exclusao nao pode ser desfeita.\n"
     "Disponivel na barra inferior da interface."),
]

# =================================================================
#  CONTEXTO DE SENTENCA — resolucao de pronomes
# =================================================================

class ContextoSentenca:
    PRONOMES = re.compile(
        r"^(?:ele|ela|eles|elas|isso|isto|este|esta|esse|essa|aquilo|"
        r"mesmo|mesma|o\s+mesmo|a\s+mesma|o\s+arquivo|a\s+pasta|"
        r"esse\s+arquivo|essa\s+pasta|este\s+arquivo|esta\s+pasta|"
        r"o\s+que\s+(?:criei|criamos|foi\s+criado)|"
        r"a\s+que\s+(?:criei|criamos|foi\s+criada))$",
        re.IGNORECASE,
    )

    def __init__(self) -> None:
        self.ultimo_arquivo: str | None = None
        self.ultima_pasta:   str | None = None

    def registrar(self, valor: str, tipo: str) -> None:
        valor = valor.strip()
        if tipo == "arquivo":
            self.ultimo_arquivo = valor
        elif tipo == "pasta":
            self.ultima_pasta = valor

    def resolver(self, texto: str, preferencia: str = "arquivo") -> str:
        texto = texto.strip()
        if not self.PRONOMES.match(texto):
            return texto
        if preferencia == "pasta":
            return self.ultima_pasta or self.ultimo_arquivo or texto
        return self.ultimo_arquivo or self.ultima_pasta or texto

# =================================================================
#  PARSER MULTI-TAREFA
# =================================================================

SAUDACOES = re.compile(
    r"^(oi|ol[aá]|bom\s+dia|boa\s+tarde|boa\s+noite|hey|ei|ola|hello|"
    r"e\s+a[ií]|tudo\s+bem|tudo\s+bom|como\s+vai|como\s+estas|"
    r"boas|ol[aá]\s+tudo\s+bem|boa)"
    r"[\s,!.?]*",
    re.IGNORECASE,
)

RESPOSTAS_SAUDACAO = {
    "bom dia":   "Bom dia! Executando suas instrucoes...",
    "boa tarde": "Boa tarde! Executando suas instrucoes...",
    "boa noite": "Boa noite! Executando suas instrucoes...",
    "oi":        "Oi! Vamos la...",
    "ola":       "Ola! Vamos la...",
    "hey":       "Hey! Pronto para ajudar.",
    "ei":        "Ei! Vamos la...",
    "hello":     "Hello! Let's go...",
}

VERBOS_ACAO = (
    r"crie?|criar?|cria|fa[cç]a?|fazer|gere?|gerar?|adicione?|adicionar|"
    r"mova?|mover?|mude?|mudar?|transfira?|transfere?|transferir|"
    r"leve?|levar?|envie?|enviar|jogue?|jogar|coloque?|colocar|"
    r"apague?|apagar|remova?|remover|delete?|deletar|destrua?|destruir|"
    r"exclua?|excluir|elimine?|eliminar|"
    r"abra?|abrir|abre?|open|mostre?|mostrar?|mostra?|visualize?|visualizar|"
    r"exiba?|exibir|veja?|ver|"
    r"renomeie?|renomeia?|renomear?|"
    r"liste?|listar?|ls|dir|"
    r"mkdir"
)

CONECTORES = re.compile(
    rf"(?:\s*,\s*|\s+)"
    rf"(?:e\s+depois|depois\s+disso|depois|e\s+em\s+seguida|em\s+seguida|"
    rf"e\s+apos\s+isso|apos\s+isso|posteriormente|na\s+sequencia|"
    rf"e\s+ent[aã]o|ent[aã]o|e\s+tamb[eé]m|tamb[eé]m|e\s+por\s+fim|"
    rf"por\s+fim|e)"
    rf"(?=\s+(?:{VERBOS_ACAO})\b)"
    rf"|,\s*(?=(?:{VERBOS_ACAO})\b)",
    re.IGNORECASE,
)

RUIDO_INICIAL = re.compile(
    r"^(?:quero\s+que\s+|preciso\s+que\s+|por\s+favor\s*,?\s*|"
    r"por\s+gentileza\s*,?\s*|se\s+poss[ií]vel\s*,?\s*|"
    r"me\s+ajude\s+a\s+|me\s+ajuda\s+a\s+|voc[eê]\s+pode\s+|"
    r"poderia\s+|gostaria\s+que\s+|gostaria\s+de\s+|tem\s+como\s+|"
    r"pode\s+|consegue\s+|eh\s+poss[ií]vel\s+|teria\s+como\s+)",
    re.IGNORECASE,
)

ARTIGOS       = re.compile(r"^(?:o|a|os|as|um|uma)\s+", re.IGNORECASE)
PREFIXO_PASTA = re.compile(r"^(?:a\s+)?(?:pasta|diret[oó]rio|diretorio|dir|folder)\s+", re.IGNORECASE)
PREFIXO_ARQ   = re.compile(r"^(?:o\s+)?(?:arquivo|file)\s+", re.IGNORECASE)

EXTENSOES = (
    r"txt|pdf|docx?|xlsx?|pptx?|odt|ods|odp|"
    r"csv|json|xml|yaml|yml|toml|ini|cfg|conf|env|"
    r"py|js|ts|jsx|tsx|html?|css|scss|sass|php|rb|rs|go|c|cpp|h|hpp|"
    r"sh|bash|bat|ps1|cmd|"
    r"md|rst|tex|"
    r"jpg|jpeg|png|gif|bmp|svg|webp|ico|tiff?|"
    r"mp3|mp4|wav|ogg|flac|avi|mkv|mov|webm|"
    r"zip|tar|gz|bz2|xz|7z|rar|"
    r"log|tmp|bak|old|sql|db|sqlite"
)

# CORRECAO: renomeada de _limpar para _strip_frag para nao colidir
# com o metodo AlmaApp._limpar (que limpa o log da interface).
def _strip_frag(t: str) -> str:
    t = t.strip(" ,.;:")
    t = RUIDO_INICIAL.sub("", t).strip(" ,.;:")
    return t

def _norm(nome: str, tipo: str) -> str:
    nome = nome.strip(" ,.;:")
    nome = ARTIGOS.sub("", nome)
    if tipo == "pasta":
        nome = PREFIXO_PASTA.sub("", nome)
    else:
        nome = PREFIXO_ARQ.sub("", nome)
    return nome.strip(" ,.;:")


class Regra:
    """
    Encapsula um padrao regex com o nome da acao e os tipos dos grupos capturados.
    O metodo tentar() aplica a regex ao fragmento e retorna (acao, (arg1, arg2, ...))
    ou None se nao houver match.
    """
    def __init__(self, nome: str, padrao: str, grupos: tuple) -> None:
        self.nome   = nome
        self.regex  = re.compile(padrao, re.IGNORECASE | re.DOTALL)
        self.grupos = grupos

    def tentar(self, frag: str, ctx: ContextoSentenca) -> tuple | None:
        m = self.regex.search(frag)
        if not m:
            return None
        grupos_capturados = m.groups()
        # Garante que o numero de grupos capturados bate com os tipos declarados
        if len(grupos_capturados) != len(self.grupos):
            return None
        valores = []
        for bruto, tipo in zip(grupos_capturados, self.grupos):
            v = _norm(bruto or "", tipo)
            v = ctx.resolver(v, preferencia="pasta" if tipo == "pasta" else "arquivo")
            valores.append(v)
        for v, tipo in zip(valores, self.grupos):
            if tipo in ("arquivo", "pasta"):
                ctx.registrar(v, tipo)
        return self.nome, tuple(valores)


REGRAS = [
    Regra("renomear",
        r"(?:renomeie?|renomeia?|renomear?|mude\s+o\s+nome\s+(?:de|do|da)|"
        r"chame\s+(?:de|o|a)\s+|altere\s+o\s+nome\s+(?:de|do|da))\s+"
        r"(?:o\s+|a\s+)?(?:arquivo\s+)?(.+?)\s+"
        r"(?:para|pra|como|por)\s+(.+)$",
        ("arquivo", "texto"),
    ),
    Regra("mover",
        r"(?:mova?|mover?|mude?|mudar?|transfira?|transfere?|transferir|"
        r"leve?|levar?|envie?|enviar|jogue?|jogar|coloque?|colocar)\s+"
        r"(?:(?:o\s+|a\s+|os\s+|as\s+)?(?:arquivo\s+|pasta\s+|diret[oó]rio\s+)?)?"
        r"(.+?)\s+(?:para|pra|->|>|at[eé]|dentro\s+de|para\s+dentro\s+de)\s+"
        r"(?:a\s+pasta\s+|o\s+diret[oó]rio\s+|a\s+|o\s+)?(.+)$",
        ("arquivo", "pasta"),
    ),
    Regra("criar_arquivo",
        rf"(?:crie?|criar?|cria|fa[cç]a?|fazer|gere?|gerar?|adicione?|adicionar|"
        rf"novo?|nova?)\s+"
        rf"(?:um\s+|uma\s+)?(?:o\s+|a\s+)?(?:novo\s+|nova\s+)?(?:arquivo\s+|file\s+)"
        rf"(.+?\.(?:{EXTENSOES}))$",
        ("arquivo",),
    ),
    Regra("criar_arquivo",
        rf"(?:crie?|criar?|cria|fa[cç]a?|fazer|gere?|gerar?|adicione?|adicionar)\s+"
        rf"(?:um\s+|uma\s+)?(?:o\s+|a\s+)?"
        rf"(.+?\.(?:{EXTENSOES}))$",
        ("arquivo",),
    ),
    Regra("criar_pasta",
        r"(?:crie?|criar?|cria|fa[cç]a?|fazer|gere?|gerar?|adicione?|adicionar|"
        r"novo?|nova?|mkdir)\s+"
        r"(?:um\s+|uma\s+)?(?:a\s+|o\s+)?(?:nova?\s+|novo?\s+)?"
        r"(?:pasta|diret[oó]rio|diretorio|dir|folder)\s+(.+)$",
        ("pasta",),
    ),
    Regra("listar",
        r"(?:liste?|listar?|ls|dir|mostrar?\s+(?:arquivos|conteudo)|"
        r"exibir?\s+(?:arquivos|conteudo)|ver\s+(?:arquivos|conteudo))\s+"
        r"(?:a\s+pasta\s+|o\s+diretorio\s+|a\s+|o\s+)?(.+)$",
        ("pasta",),
    ),
    Regra("listar",
        r"^(?:liste?|listar?|ls|dir|mostrar?\s+(?:arquivos|conteudo|tudo)|"
        r"exibir?\s+(?:arquivos|conteudo|tudo)|ver\s+(?:arquivos|conteudo|tudo))$",
        (),
    ),
    Regra("remover",
        r"(?:apague?|apagar|remova?|remover|delete?|deletar|destrua?|destruir|"
        r"exclua?|excluir|elimine?|eliminar|sum[ae]\s+com|jogue?\s+fora|"
        r"descarte?|descartar)\s+"
        r"(?:o\s+|a\s+|os\s+|as\s+)?(?:arquivo\s+|pasta\s+|diret[oó]rio\s+)?(.+)$",
        ("arquivo",),
    ),
    Regra("abrir",
        r"(?:abra?|abrir|abre?|open|mostre?|mostrar?|mostra?|visualize?|"
        r"visualizar|exiba?|exibir|veja?|ver|inicie?|iniciar|execute?|executar|"
        r"rode?|rodar|leia?|ler)\s+"
        r"(?:o\s+|a\s+|os\s+|as\s+)?(?:arquivo\s+|pasta\s+)?(.+)$",
        ("arquivo",),
    ),
]


def extrair_saudacao(texto: str) -> tuple[str | None, str]:
    m = SAUDACOES.match(texto)
    if not m:
        return None, texto
    chave = m.group(1).lower().strip()
    resp  = next((r for k, r in RESPOSTAS_SAUDACAO.items() if k in chave),
                 "Ola! Executando suas instrucoes...")
    return resp, texto[m.end():].strip(" ,.")


def parsear_entrada(texto: str) -> tuple[str | None, list]:
    texto    = texto.strip()
    saudacao, texto = extrair_saudacao(texto)
    # CORRECAO: usa _strip_frag (era _limpar, que colide com metodo da classe)
    partes   = [_strip_frag(p) for p in CONECTORES.split(texto) if _strip_frag(p)]
    ctx      = ContextoSentenca()
    tarefas  = []
    for frag in partes:
        for regra in REGRAS:
            res = regra.tentar(frag, ctx)
            if res:
                tarefas.append(res)
                break
    return saudacao, tarefas

# =================================================================
#  HISTORICO DE ACOES — botao Desfazer
#
#  CORRECAO: usa collections.deque(maxlen=N) em vez de list com pop(0).
#  list.pop(0) e O(n); deque com maxlen descarta automaticamente o item
#  mais antigo quando cheia, sem custo adicional.
# =================================================================

class HistoricoAcoes:
    def __init__(self, max_itens: int = 30) -> None:
        self._pilha: collections.deque = collections.deque(maxlen=max_itens)

    def registrar_mover(self, origem: Path, destino: Path) -> None:
        self._pilha.append(("mover", origem, destino))

    def registrar_criar(self, caminho: Path) -> None:
        self._pilha.append(("criar", caminho))

    def registrar_renomear(self, antigo: Path, novo: Path) -> None:
        self._pilha.append(("renomear", antigo, novo))

    def pop(self) -> tuple | None:
        return self._pilha.pop() if self._pilha else None

    def vazio(self) -> bool:
        return not self._pilha

# =================================================================
#  BUSCA NO SISTEMA DE ARQUIVOS
# =================================================================

def buscar_arquivos(nome: str, log_cb=None) -> list[Path]:
    encontrados, vistos, bloqueados = [], set(), get_bloqueados()
    for base in get_pastas_busca_ativas():
        if not base.exists():
            continue
        if log_cb:
            log_cb(f"Buscando em {base}...", "dim")
        try:
            for arq in base.rglob("*"):
                if any(b.lower() in [p.lower() for p in arq.parts] for b in bloqueados):
                    continue
                if arq.is_file() and re.search(re.escape(nome), arq.name, re.IGNORECASE):
                    try:
                        real = arq.resolve()
                        if real not in vistos:
                            vistos.add(real)
                            encontrados.append(arq)
                    except OSError:
                        pass
        except (PermissionError, OSError):
            pass
    return encontrados


def buscar_pastas_fs(nome: str, log_cb=None) -> list[Path]:
    encontradas, vistos, bloqueados = [], set(), get_bloqueados()
    for base in get_pastas_busca_ativas():
        if not base.exists():
            continue
        try:
            for p in base.rglob("*"):
                if any(b.lower() in [x.lower() for x in p.parts] for b in bloqueados):
                    continue
                if p.is_dir() and re.search(re.escape(nome), p.name, re.IGNORECASE):
                    try:
                        real = p.resolve()
                        if real not in vistos:
                            vistos.add(real)
                            encontradas.append(p)
                    except OSError:
                        pass
        except (PermissionError, OSError):
            pass
    return encontradas


def arvore_pasta(pasta: Path, prefixo: str = "", max_prof: int = 4, prof: int = 0) -> list[str]:
    if prof > max_prof or not pasta.exists():
        return []
    linhas = []
    try:
        itens = sorted(pasta.iterdir(), key=lambda p: (p.is_file(), p.name.lower()))
    except PermissionError:
        return [prefixo + "  [sem permissao]"]
    for i, item in enumerate(itens):
        ultimo   = i == len(itens) - 1
        conector = "└── " if ultimo else "├── "
        if item.is_dir():
            linhas.append(prefixo + conector + item.name + "/")
            ext = "    " if ultimo else "│   "
            linhas += arvore_pasta(item, prefixo + ext, max_prof, prof + 1)
        else:
            try:
                kb = item.stat().st_size / 1024
                linhas.append(prefixo + conector + item.name + f"  ({kb:.1f} KB)")
            except OSError:
                linhas.append(prefixo + conector + item.name)
    return linhas


def abrir_arquivo_so(caminho: Path) -> bool | str:
    """
    Abre o arquivo com o programa padrao do sistema operacional.

    CORRECAO: substituido os.system() por subprocess.run() com lista de argumentos.
    os.system() interpreta a string no shell, o que permite injecao de comandos
    se o caminho contiver caracteres especiais (espacos, aspas, $, etc.).
    subprocess.run() com lista nao passa por shell, sendo imune a esse problema.
    """
    try:
        if SISTEMA == "Windows":
            os.startfile(str(caminho))  # Unico no Windows; nao tem alternativa segura
        elif SISTEMA == "Darwin":
            subprocess.run(["open", str(caminho)], check=False)
        else:
            subprocess.run(["xdg-open", str(caminho)], check=False)
        return True
    except Exception as e:
        return str(e)

# =================================================================
#  UTILITARIOS DE INTERFACE
# =================================================================

def _safe_grab(janela: ctk.CTkToplevel) -> None:
    try:
        janela.update()
        janela.grab_set()
    except Exception:
        pass

# =================================================================
#  JANELAS SECUNDARIAS
# =================================================================

def _truncar_caminho(caminho: Path, max_chars: int = 55) -> str:
    """
    Exibe o caminho completo se couber; caso contrario, mostra
    '.../<ultimas partes>' para que o utilizador ainda consiga
    identificar onde o item esta sem partir o layout.
    """
    s = str(caminho)
    if len(s) <= max_chars:
        return s
    partes = caminho.parts
    # Vai juntando partes da direita ate atingir o limite
    acumulado = ""
    for parte in reversed(partes):
        candidato = parte + ("/" if acumulado else "") + acumulado
        if len(".../" + candidato) > max_chars:
            break
        acumulado = candidato
    return ".../" + acumulado if acumulado else s[-max_chars:]


class JanelaSelecao(ctk.CTkToplevel):
    def __init__(self, parent, itens: list, tipo: str = "arquivo") -> None:
        super().__init__(parent)
        self.title("Selecionar " + tipo)
        self.geometry("740x480")          # ligeiramente mais larga
        self.minsize(600, 300)
        self.configure(fg_color=C["fundo"])
        self.resizable(True, True)        # permite redimensionar se o caminho for longo
        self.escolha = None
        self.after(10, lambda: _safe_grab(self))

        ctk.CTkLabel(self, text=f"  {len(itens)} {tipo}(s) encontrado(s)",
                     font=FL, text_color=C["acento"],
                     fg_color=C["painel"]).pack(fill="x", pady=(0, 1))

        lista = ctk.CTkScrollableFrame(self, fg_color=C["painel"],
                                       scrollbar_button_color=C["borda"],
                                       border_width=1, border_color=C["borda"])
        lista.pack(fill="both", expand=True, padx=12, pady=8)

        for item in itens:
            info = ""
            if item.is_file():
                try:
                    info = f"  {item.stat().st_size / 1024:.1f} KB"
                except OSError:
                    pass

            row = ctk.CTkFrame(lista, fg_color=C["destaque"],
                               corner_radius=4, border_width=1, border_color=C["borda"])
            row.pack(fill="x", pady=3, padx=2)

            # CORRECAO: o botao e empacotado PRIMEIRO (side="right") para que o
            # pack manager lhe reserve espaco antes de distribuir o resto ao col.
            # Se o col for empacotado primeiro com expand=True, ele ocupa tudo
            # e o botao fica espremido ou invisivel — era o bug original.
            ctk.CTkButton(row, text="Selecionar", width=110,
                          font=FL, fg_color=C["acento"], hover_color=C["acento2"],
                          text_color="#000000", corner_radius=4, height=44,
                          command=lambda it=item: self._escolher(it)
                          ).pack(side="right", padx=10, pady=8)

            col = ctk.CTkFrame(row, fg_color="transparent")
            col.pack(side="left", fill="x", expand=True, padx=10, pady=8)

            ctk.CTkLabel(col, text=item.name + info,
                         font=FM, text_color=C["texto"],
                         anchor="w", justify="left").pack(fill="x")
            ctk.CTkLabel(col, text=_truncar_caminho(item.parent),
                         font=FMS, text_color=C["dim"],
                         anchor="w", justify="left").pack(fill="x")

        ctk.CTkButton(self, text="Cancelar", font=FL,
                      fg_color=C["borda"], hover_color=C["acento_dim"],
                      text_color=C["texto"], corner_radius=4, height=34,
                      command=self.destroy).pack(pady=8)

    def _escolher(self, item) -> None:
        self.escolha = item
        self.destroy()


class JanelaConfirm(ctk.CTkToplevel):
    def __init__(self, parent, mensagem: str) -> None:
        super().__init__(parent)
        self.title("Confirmar")
        self.geometry("460x190")
        self.configure(fg_color=C["fundo"])
        self.resizable(False, False)
        self.resultado = False
        self.after(10, lambda: _safe_grab(self))

        ctk.CTkLabel(self, text=mensagem, font=FL,
                     text_color=C["texto"], wraplength=420,
                     justify="center").pack(expand=True, padx=20)
        frame_btn = ctk.CTkFrame(self, fg_color="transparent")
        frame_btn.pack(pady=14)
        ctk.CTkButton(frame_btn, text="Confirmar", width=130, font=FL,
                      fg_color=C["acento"], hover_color=C["acento2"],
                      text_color="#000000", corner_radius=4,
                      command=self._sim).pack(side="left", padx=8)
        ctk.CTkButton(frame_btn, text="Cancelar", width=130, font=FL,
                      fg_color=C["borda"], hover_color=C["acento_dim"],
                      text_color=C["texto"], corner_radius=4,
                      command=self.destroy).pack(side="left", padx=8)

    def _sim(self) -> None:
        self.resultado = True
        self.destroy()


class JanelaConteudo(ctk.CTkToplevel):
    def __init__(self, parent, destino: Path, on_salvar) -> None:
        super().__init__(parent)
        self.title(f"Escrever — {destino.name}")
        self.geometry("580x380")
        self.configure(fg_color=C["fundo"])
        self.after(10, lambda: _safe_grab(self))

        ctk.CTkLabel(self, text=f"Conteudo para: {destino.name}",
                     font=FL, text_color=C["acento"]
                     ).pack(pady=(14, 2), padx=16, anchor="w")
        ctk.CTkLabel(self, text=str(destino.parent),
                     font=FMS, text_color=C["dim"]
                     ).pack(padx=16, anchor="w", pady=(0, 6))
        self.txt = ctk.CTkTextbox(self, font=FM, fg_color=C["painel"],
                                  text_color=C["texto"],
                                  border_color=C["borda"], border_width=1,
                                  corner_radius=4)
        self.txt.pack(fill="both", expand=True, padx=16, pady=4)
        f = ctk.CTkFrame(self, fg_color="transparent")
        f.pack(pady=10)
        ctk.CTkButton(f, text="Salvar", width=120, font=FL,
                      fg_color=C["acento"], hover_color=C["acento2"],
                      text_color="#000000", corner_radius=4,
                      command=lambda: on_salvar(self.txt.get("1.0", "end").strip(), self)
                      ).pack(side="left", padx=6)
        ctk.CTkButton(f, text="Pular", width=120, font=FL,
                      fg_color=C["borda"], hover_color=C["acento_dim"],
                      text_color=C["texto"], corner_radius=4,
                      command=self.destroy).pack(side="left", padx=6)


class JanelaConfig(ctk.CTkToplevel):
    def __init__(self, parent) -> None:
        super().__init__(parent)
        self.title("Configurar pastas de busca")
        self.geometry("640x580")
        self.configure(fg_color=C["fundo"])
        self.resizable(False, True)
        self.after(10, lambda: _safe_grab(self))
        self.config_data = carregar_config()
        self.checks: dict = {}
        self._build()

    def _build(self) -> None:
        ctk.CTkLabel(self, text="Pastas de busca", font=FT,
                     text_color=C["acento"]).pack(padx=20, pady=(16, 2), anchor="w")
        ctk.CTkLabel(self, text="Menos pastas ativas = busca mais rapida.",
                     font=FLS, text_color=C["dim"]).pack(padx=20, pady=(0, 10), anchor="w")

        scroll = ctk.CTkScrollableFrame(self, fg_color=C["painel"],
                                        border_width=1, border_color=C["borda"],
                                        corner_radius=6)
        scroll.pack(fill="both", expand=True, padx=16, pady=(0, 8))

        ctk.CTkLabel(scroll, text="  Sempre ativas",
                     font=FB, text_color=C["acento"],
                     fg_color=C["acento_dim"], corner_radius=4
                     ).pack(fill="x", pady=(6, 4), padx=4)
        for pasta in get_pastas_fixas():
            row = ctk.CTkFrame(scroll, fg_color="transparent")
            row.pack(fill="x", padx=8, pady=2)
            cb = ctk.CTkCheckBox(row, text=str(pasta), font=FMS,
                                 text_color=C["dim"], fg_color=C["acento"],
                                 checkmark_color="#000000", border_color=C["borda"],
                                 state="disabled")
            cb.select()
            cb.pack(side="left")

        ctk.CTkLabel(scroll, text="  Pastas opcionais",
                     font=FB, text_color=C["acento"],
                     fg_color=C["acento_dim"], corner_radius=4
                     ).pack(fill="x", pady=(14, 4), padx=4)
        ativas_str = set(self.config_data.get("pastas_ativas", []))
        for pasta in get_pastas_candidatas():
            row = ctk.CTkFrame(scroll, fg_color="transparent")
            row.pack(fill="x", padx=8, pady=2)
            var = ctk.BooleanVar(value=str(pasta) in ativas_str)
            cb = ctk.CTkCheckBox(row, text=str(pasta), font=FMS,
                                 text_color=C["texto"], fg_color=C["acento"],
                                 hover_color=C["acento2"],
                                 checkmark_color="#000000", border_color=C["borda"],
                                 variable=var)
            cb.pack(side="left")
            self.checks[str(pasta)] = var

        ctk.CTkLabel(scroll, text="  Caminhos personalizados",
                     font=FB, text_color=C["acento"],
                     fg_color=C["acento_dim"], corner_radius=4
                     ).pack(fill="x", pady=(14, 4), padx=4)
        self.frame_custom = ctk.CTkFrame(scroll, fg_color="transparent")
        self.frame_custom.pack(fill="x", padx=8)
        for caminho in self.config_data.get("pastas_custom", []):
            self._add_row(caminho)

        add_row = ctk.CTkFrame(scroll, fg_color="transparent")
        add_row.pack(fill="x", padx=8, pady=6)
        self.entry_custom = ctk.CTkEntry(add_row, font=FMS,
                                         placeholder_text="Ex: /home/user/Projetos",
                                         placeholder_text_color=C["dim"],
                                         fg_color=C["painel"], text_color=C["texto"],
                                         border_color=C["borda"])
        self.entry_custom.pack(side="left", fill="x", expand=True, padx=(0, 6))
        ctk.CTkButton(add_row, text="Adicionar", width=90, font=FLS,
                      fg_color=C["acento"], hover_color=C["acento2"],
                      text_color="#000000", corner_radius=4,
                      command=self._adicionar).pack(side="left")

        f = ctk.CTkFrame(self, fg_color="transparent")
        f.pack(fill="x", padx=16, pady=10)
        ctk.CTkButton(f, text="Salvar", width=130, font=FL,
                      fg_color=C["acento"], hover_color=C["acento2"],
                      text_color="#000000", corner_radius=4, height=36,
                      command=self._salvar).pack(side="left", padx=(0, 8))
        ctk.CTkButton(f, text="Cancelar", width=130, font=FL,
                      fg_color=C["borda"], hover_color=C["acento_dim"],
                      text_color=C["texto"], corner_radius=4, height=36,
                      command=self.destroy).pack(side="left")

    def _add_row(self, caminho: str) -> None:
        row = ctk.CTkFrame(self.frame_custom, fg_color="transparent")
        row.pack(fill="x", pady=2)
        var = ctk.BooleanVar(value=True)
        cb = ctk.CTkCheckBox(row, text=caminho, font=FMS,
                             text_color=C["texto"], fg_color=C["acento"],
                             hover_color=C["acento2"],
                             checkmark_color="#000000", border_color=C["borda"],
                             variable=var)
        cb.select()
        cb.pack(side="left", expand=True, fill="x")
        self.checks[caminho] = var
        ctk.CTkButton(row, text="X", width=28, height=28, font=FLS,
                      fg_color=C["erro"], hover_color="#dc2626",
                      text_color="#ffffff", corner_radius=4,
                      command=lambda r=row, c=caminho: self._remover_row(r, c)
                      ).pack(side="right", padx=(4, 0))

    def _adicionar(self) -> None:
        caminho = self.entry_custom.get().strip()
        if not caminho:
            return
        p = Path(caminho).expanduser()
        if not p.exists() or not p.is_dir():
            self.entry_custom.configure(border_color=C["erro"])
            self.entry_custom.delete(0, "end")
            self.entry_custom.insert(0, "Pasta nao encontrada!")
            self.after(2000, lambda: self.entry_custom.configure(border_color=C["borda"]))
            return
        self._add_row(str(p))
        self.entry_custom.delete(0, "end")

    def _remover_row(self, row, caminho: str) -> None:
        self.checks.pop(caminho, None)
        row.destroy()

    def _salvar(self) -> None:
        cand_str = {str(p) for p in get_pastas_candidatas()}
        ativas, custom = [], []
        for cam, var in self.checks.items():
            if var.get():
                (ativas if cam in cand_str else custom).append(cam)
        salvar_config({"pastas_ativas": ativas, "pastas_custom": custom})
        self.destroy()

# =================================================================
#  JANELA PRINCIPAL
# =================================================================

class AlmaApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        self.title("A.L.M.A v1")
        self.geometry("960x720")
        self.minsize(760, 560)
        self.configure(fg_color=C["fundo"])
        self.historico   = HistoricoAcoes()
        self._aba_atual  = "log"
        self._chat_entries: list = []
        self._build_ui()
        self.after(400, self._inicializar)

    # ------------------------------------------------------------------
    #  CONSTRUCAO DA INTERFACE
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        header = ctk.CTkFrame(self, fg_color=C["painel"], corner_radius=0)
        header.pack(fill="x")
        ctk.CTkLabel(header, text="A.L.M.A", font=FT,
                     text_color=C["acento"]).pack(side="left", padx=20, pady=12)
        ctk.CTkButton(header, text="configurar", width=90, height=30,
                      font=FLS, fg_color=C["borda"], hover_color=C["acento_dim"],
                      text_color=C["acento"], corner_radius=4,
                      command=self._abrir_config
                      ).pack(side="right", padx=14, pady=14)
        ctk.CTkLabel(header, text=f"  {SISTEMA}  ",
                     font=FLS, text_color=C["dim"],
                     fg_color=C["borda"], corner_radius=4
                     ).pack(side="right", padx=(0, 6), pady=14)

        aba_bar = ctk.CTkFrame(self, fg_color=C["painel2"], corner_radius=0, height=40)
        aba_bar.pack(fill="x")
        aba_bar.pack_propagate(False)

        self.btn_log = ctk.CTkButton(
            aba_bar, text="Log", width=110, height=40,
            font=FB, corner_radius=0,
            fg_color=C["aba_ativa"], hover_color=C["aba_ativa"],
            text_color=C["acento"],
            command=lambda: self._mudar_aba("log"))
        self.btn_log.pack(side="left")

        self.btn_chat = ctk.CTkButton(
            aba_bar, text="Chat", width=110, height=40,
            font=FB, corner_radius=0,
            fg_color=C["aba_inativa"], hover_color=C["aba_ativa"],
            text_color=C["dim"],
            command=lambda: self._mudar_aba("chat"))
        self.btn_chat.pack(side="left")

        self.btn_cmds = ctk.CTkButton(
            aba_bar, text="Comandos", width=130, height=40,
            font=FB, corner_radius=0,
            fg_color=C["aba_inativa"], hover_color=C["aba_ativa"],
            text_color=C["dim"],
            command=lambda: self._mudar_aba("comandos"))
        self.btn_cmds.pack(side="left")

        self.area = ctk.CTkFrame(self, fg_color=C["fundo"], corner_radius=0)
        self.area.pack(fill="both", expand=True)

        self.painel_log = ctk.CTkFrame(
            self.area, fg_color=C["painel"],
            corner_radius=6, border_width=1, border_color=C["borda"])
        self.painel_log.place(relx=0, rely=0, relwidth=1, relheight=1)

        self.log_box = ctk.CTkTextbox(
            self.painel_log, font=FM,
            fg_color=C["painel"], text_color=C["texto"],
            border_width=0, activate_scrollbars=True,
            wrap="word", state="disabled")
        self.log_box.pack(fill="both", expand=True, padx=8, pady=8)

        for tag, cor in [
            ("acento", C["acento"]), ("ok", C["ok"]),
            ("erro",   C["erro"]),   ("aviso", C["aviso"]),
            ("dim",    C["dim"]),    ("normal", C["texto"]),
        ]:
            self.log_box.tag_config(tag, foreground=cor)

        self.painel_chat = ctk.CTkScrollableFrame(
            self.area, fg_color=C["fundo"],
            scrollbar_button_color=C["borda"], corner_radius=0)
        self.painel_chat.place(relx=0, rely=0, relwidth=1, relheight=1)

        self.painel_cmds = ctk.CTkScrollableFrame(
            self.area, fg_color=C["fundo"],
            scrollbar_button_color=C["borda"], corner_radius=0)
        self.painel_cmds.place(relx=0, rely=0, relwidth=1, relheight=1)

        self.painel_log.lift()

        barra = ctk.CTkFrame(self, fg_color=C["painel"], corner_radius=0,
                             border_width=1, border_color=C["borda"])
        barra.pack(fill="x")
        ctk.CTkLabel(barra, text=">>>",
                     font=FM, text_color=C["acento"]
                     ).pack(side="left", padx=12)
        self.entry = ctk.CTkEntry(
            barra, font=FM,
            fg_color="transparent", border_width=0,
            text_color=C["texto"],
            placeholder_text="Digite um comando...",
            placeholder_text_color=C["dim"])
        self.entry.pack(side="left", fill="x", expand=True, pady=12)
        self.entry.bind("<Return>", lambda e: self._executar())

        self.btn_undo = ctk.CTkButton(
            barra, text="desfazer", width=80, height=38,
            font=FLS,
            fg_color=C["borda"], hover_color=C["acento_dim"],
            text_color=C["aviso"], corner_radius=6,
            command=self._desfazer)
        self.btn_undo.pack(side="right", padx=(0, 6), pady=8)

        ctk.CTkButton(
            barra, text="executar", width=90, height=38,
            font=FL, fg_color=C["acento"], hover_color=C["acento2"],
            text_color="#000000", corner_radius=6,
            command=self._executar
        ).pack(side="right", padx=(0, 4), pady=8)

        ctk.CTkButton(
            barra, text="limpar", width=72, height=38,
            font=FL, fg_color=C["borda"], hover_color=C["acento_dim"],
            text_color=C["dim"], corner_radius=6,
            command=self._limpar
        ).pack(side="right", padx=(0, 4), pady=8)

        self._build_painel_comandos()

    def _build_painel_comandos(self) -> None:
        ctk.CTkLabel(self.painel_cmds, text="Comandos disponiveis",
                     font=FT, text_color=C["acento"]
                     ).pack(anchor="w", padx=20, pady=(16, 2))
        ctk.CTkLabel(self.painel_cmds,
                     text="Clique no exemplo para inserir no campo de entrada.",
                     font=FLS, text_color=C["dim"]
                     ).pack(anchor="w", padx=20, pady=(0, 10))
        for titulo, exemplo, descricao in CATALOGO:
            card = ctk.CTkFrame(self.painel_cmds, fg_color=C["painel"],
                                corner_radius=6, border_width=1, border_color=C["borda"])
            card.pack(fill="x", padx=14, pady=4)
            top = ctk.CTkFrame(card, fg_color="transparent")
            top.pack(fill="x", padx=12, pady=(10, 4))
            ctk.CTkLabel(top, text=titulo, font=FB,
                         text_color=C["acento"]).pack(side="left")

            def _cmd(ex=exemplo):
                self.after(10, lambda: self._usar_exemplo(ex))

            ctk.CTkButton(top, text=exemplo, font=FMS,
                          fg_color=C["destaque"], hover_color=C["borda"],
                          text_color=C["acento2"], corner_radius=4,
                          height=28, border_width=1, border_color=C["borda"],
                          command=_cmd).pack(side="right")
            ctk.CTkLabel(card, text=descricao, font=FLS,
                         text_color=C["dim"], justify="left",
                         anchor="w", wraplength=680
                         ).pack(fill="x", padx=12, pady=(0, 10), anchor="w")

    # ------------------------------------------------------------------
    #  ABAS
    # ------------------------------------------------------------------

    def _mudar_aba(self, aba: str) -> None:
        self._aba_atual = aba
        mapa = {
            "log":      (self.btn_log,  self.painel_log),
            "chat":     (self.btn_chat, self.painel_chat),
            "comandos": (self.btn_cmds, self.painel_cmds),
        }
        for nome, (btn, painel) in mapa.items():
            if nome == aba:
                btn.configure(fg_color=C["aba_ativa"], text_color=C["acento"])
                painel.lift()
            else:
                btn.configure(fg_color=C["aba_inativa"], text_color=C["dim"])

    def _usar_exemplo(self, texto: str) -> None:
        self._mudar_aba("log")
        self.entry.delete(0, "end")
        self.entry.insert(0, texto)
        self.entry.focus()

    # ------------------------------------------------------------------
    #  LOG — thread-safe
    #
    #  CORRECAO CRITICA: tkinter nao e thread-safe. Qualquer atualizacao de
    #  widget a partir de uma thread de background pode causar crashes ou
    #  comportamento indefinido. Agora _log e _chat detectam se estao rodando
    #  na thread principal ou nao e, se nao, agendam a atualizacao com
    #  self.after(0, ...) — que sempre executa na thread principal do tkinter.
    # ------------------------------------------------------------------

    def _log(self, texto: str, tag: str = "normal") -> None:
        if threading.current_thread() is threading.main_thread():
            self._log_impl(texto, tag)
        else:
            self.after(0, lambda t=texto, g=tag: self._log_impl(t, g))

    def _log_impl(self, texto: str, tag: str) -> None:
        self.log_box.configure(state="normal")
        self.log_box.insert("end", texto + "\n", tag)
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def _limpar(self) -> None:
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.configure(state="disabled")
        for w in self.painel_chat.winfo_children():
            w.destroy()
        self._chat_entries.clear()

    # ------------------------------------------------------------------
    #  CHAT — thread-safe
    # ------------------------------------------------------------------

    def _chat(self, texto: str, remetente: str = "alma") -> None:
        if threading.current_thread() is threading.main_thread():
            self._chat_impl(texto, remetente)
        else:
            self.after(0, lambda t=texto, r=remetente: self._chat_impl(t, r))

    def _chat_impl(self, texto: str, remetente: str) -> None:
        eh_usuario = remetente == "usuario"
        cor_fundo  = C["chat_usuario"] if eh_usuario else C["chat_alma"]
        cor_titulo = C["acento"]       if eh_usuario else C["ok"]
        titulo     = "Voce"            if eh_usuario else "A.L.M.A"

        outer = ctk.CTkFrame(self.painel_chat, fg_color="transparent")
        outer.pack(fill="x", padx=16, pady=4,
                   anchor="e" if eh_usuario else "w")
        bolha = ctk.CTkFrame(outer, fg_color=cor_fundo,
                             corner_radius=8, border_width=1, border_color=C["borda"])
        bolha.pack(side="right" if eh_usuario else "left")
        ctk.CTkLabel(bolha, text=titulo, font=FLS,
                     text_color=cor_titulo).pack(anchor="w", padx=10, pady=(6, 0))
        ctk.CTkLabel(bolha, text=texto, font=FM, text_color=C["texto"],
                     wraplength=600, justify="left"
                     ).pack(anchor="w", padx=10, pady=(2, 8))
        # Scroll para o final usando a API publica do CTkScrollableFrame
        try:
            self.painel_chat.after(
                50, lambda: self.painel_chat._parent_canvas.yview_moveto(1.0)
            )
        except Exception:
            pass

    # ------------------------------------------------------------------
    #  INICIALIZACAO
    # ------------------------------------------------------------------

    def _inicializar(self) -> None:
        self._log("A.L.M.A v1", "acento")
        self._log(f"Sistema: {SISTEMA}", "dim")
        pastas = get_pastas_busca_ativas()
        self._log(f"Pastas ativas ({len(pastas)}):", "acento")
        for p in pastas:
            self._log(f"  {p}", "dim")
        self._log("Pronto.", "ok")
        self._log("", "normal")
        self._chat("A.L.M.A v1 iniciado. Como posso ajudar?", "alma")

    # ------------------------------------------------------------------
    #  EXECUCAO DE COMANDOS
    # ------------------------------------------------------------------

    def _executar(self) -> None:
        comando = self.entry.get().strip()
        if not comando:
            return
        self.entry.delete(0, "end")
        self._log(f"\n>>> {comando}", "acento")
        self._chat(comando, "usuario")

        saudacao, tarefas = parsear_entrada(comando)
        if saudacao:
            self._log(saudacao, "ok")
            self._chat(saudacao, "alma")

        if not tarefas:
            msg = ("Nao entendi. Tente: crie / crie pasta / apague / "
                   "mova...para / abra / liste / renomeie")
            self._log(msg, "erro")
            self._chat(msg, "alma")
            return

        if len(tarefas) > 1:
            plano = f"{len(tarefas)} tarefas identificadas:\n"
            for i, (acao, grupos) in enumerate(tarefas, 1):
                plano += f"  {i}. {acao}: {' | '.join(grupos) if grupos else '-'}\n"
            self._log(plano.rstrip(), "acento")
            self._chat(plano.rstrip(), "alma")

        def sequencial() -> None:
            for acao, grupos in tarefas:
                self._despachar(acao, grupos)

        threading.Thread(target=sequencial, daemon=True).start()

    def _despachar(self, acao: str, grupos: tuple) -> None:
        acoes = {
            "criar_arquivo": lambda: self._criar_arquivo(grupos[0]),
            "criar_pasta":   lambda: self._criar_pasta(grupos[0]),
            "mover":         lambda: self._mover(grupos[0], grupos[1]),
            "renomear":      lambda: self._renomear(grupos[0], grupos[1]),
            "remover":       lambda: self._remover(grupos[0]),
            "abrir":         lambda: self._abrir(grupos[0]),
            "listar":        lambda: self._listar(grupos[0] if grupos else None),
        }
        fn = acoes.get(acao)
        if fn:
            try:
                fn()
            except (IndexError, TypeError) as e:
                # CORRECAO: captura erros de grupos insuficientes em vez de crashar
                self._log(f"Erro interno ao executar '{acao}': {e}", "erro")
        else:
            self._log(f"Acao desconhecida: {acao}", "erro")

    def _responder(self, msg: str, tag: str = "normal") -> None:
        self._log(msg, tag)
        self._chat(msg, "alma")

    # ------------------------------------------------------------------
    #  ACOES
    # ------------------------------------------------------------------

    def _get_alma_dir(self) -> Path:
        """Retorna (e cria se necessario) o diretorio A.L.M.A nos Documentos."""
        pasta_docs = next((p for p in get_pastas_fixas() if p.exists()), HOME)
        alma_dir   = pasta_docs / "A.L.M.A"
        alma_dir.mkdir(parents=True, exist_ok=True)
        return alma_dir

    def _criar_arquivo(self, nome: str) -> None:
        nome     = nome.strip()
        alma_dir = self._get_alma_dir()
        destino  = alma_dir / nome

        # CORRECAO: previne path traversal (ex: nome = "../../etc/passwd")
        try:
            destino.resolve().relative_to(alma_dir.resolve())
        except ValueError:
            self._responder(f"Nome de arquivo invalido: '{nome}'.", "erro")
            return

        try:
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.touch()
            self.historico.registrar_criar(destino)
            self._log(f"Arquivo criado: {destino}", "ok")
            self._chat(f"Arquivo criado: {nome}", "alma")
        except Exception as e:
            self._responder(f"ERRO ao criar '{nome}': {e}", "erro")
            return

        if nome.lower().endswith(".txt"):
            self.after(0, lambda: self._pedir_conteudo(destino))

    def _pedir_conteudo(self, destino: Path) -> None:
        def on_salvar(conteudo: str, janela) -> None:
            try:
                destino.write_text(conteudo, encoding="utf-8")
                self._log("Conteudo salvo.", "ok")
            except Exception as e:
                self._log(f"ERRO ao salvar: {e}", "erro")
            janela.destroy()
        JanelaConteudo(self, destino, on_salvar)

    def _criar_pasta(self, caminho_rel: str) -> None:
        caminho_rel = caminho_rel.strip().replace("\\", "/")
        alma_dir    = self._get_alma_dir()
        destino     = alma_dir / Path(caminho_rel)

        # CORRECAO: previne path traversal
        try:
            destino.resolve().relative_to(alma_dir.resolve())
        except ValueError:
            self._responder(f"Caminho de pasta invalido: '{caminho_rel}'.", "erro")
            return

        try:
            destino.mkdir(parents=True, exist_ok=True)
            self.historico.registrar_criar(destino)
            self._log(f"Pasta criada: {destino}", "ok")
            self._chat(f"Pasta criada: {caminho_rel}", "alma")
        except Exception as e:
            self._responder(f"ERRO ao criar pasta '{caminho_rel}': {e}", "erro")

    def _renomear(self, nome_antigo: str, nome_novo: str) -> None:
        nome_antigo = nome_antigo.strip()
        nome_novo   = nome_novo.strip()
        self._log(f"Buscando '{nome_antigo}'...", "dim")
        candidatos = buscar_arquivos(nome_antigo, self._log)
        if not candidatos:
            self._responder(f"Arquivo nao encontrado: '{nome_antigo}'.", "erro")
            return
        if len(candidatos) == 1:
            self.after(0, lambda: self._executar_renomear(candidatos[0], nome_novo))
        else:
            self.after(0, lambda: self._selecionar_e_renomear(candidatos, nome_novo))

    def _selecionar_e_renomear(self, candidatos: list, nome_novo: str) -> None:
        j = JanelaSelecao(self, candidatos, "arquivo")
        self.wait_window(j)
        if j.escolha:
            self._executar_renomear(j.escolha, nome_novo)
        else:
            self._log("Operacao cancelada.", "aviso")

    def _executar_renomear(self, arq: Path, nome_novo: str) -> None:
        novo_caminho = arq.parent / nome_novo
        if novo_caminho.exists():
            j = JanelaConfirm(self, f"Ja existe '{nome_novo}'. Substituir?")
            self.wait_window(j)
            if not j.resultado:
                self._log("Operacao cancelada.", "aviso")
                return
        try:
            arq.rename(novo_caminho)
            self.historico.registrar_renomear(arq, novo_caminho)
            self._log(f"Renomeado: {arq.name}  ->  {nome_novo}", "ok")
            self._log(f"  Em: {arq.parent}", "dim")
            self._chat(f"Arquivo renomeado:\n  {arq.name}  ->  {nome_novo}", "alma")
        except Exception as e:
            self._responder(f"ERRO ao renomear: {e}", "erro")

    def _remover(self, nome: str) -> None:
        nome = nome.strip()
        self._log(f"Buscando '{nome}'...", "dim")
        candidatos = buscar_arquivos(nome, self._log)
        if not candidatos:
            self._responder(f"Arquivo nao encontrado: '{nome}'.", "erro")
            return
        if len(candidatos) == 1:
            arq = candidatos[0]
            self._log(f"Encontrado: {arq.name}  ({arq.parent})", "normal")
            self.after(0, lambda: self._confirmar_remocao(arq))
        else:
            self.after(0, lambda: self._selecionar_e_remover(candidatos))

    def _confirmar_remocao(self, arq: Path) -> None:
        j = JanelaConfirm(self, f"Confirma a exclusao de:\n{arq.name}\n\n{arq.parent}")
        self.wait_window(j)
        if j.resultado:
            try:
                arq.unlink(missing_ok=True)
                self._log("Arquivo removido.", "ok")
                self._chat(f"Arquivo removido: {arq.name}", "alma")
            except PermissionError:
                self._responder("ERRO: sem permissao. Execute como Administrador.", "erro")
            except Exception as e:
                self._responder(f"ERRO: {e}", "erro")
        else:
            self._log("Operacao cancelada.", "aviso")

    def _selecionar_e_remover(self, candidatos: list) -> None:
        j = JanelaSelecao(self, candidatos, "arquivo")
        self.wait_window(j)
        if j.escolha:
            self._confirmar_remocao(j.escolha)
        else:
            self._log("Operacao cancelada.", "aviso")

    def _mover(self, nome_arquivo: str, nome_destino: str) -> None:
        nome_arquivo = nome_arquivo.strip()
        nome_destino = nome_destino.strip()
        self._log(f"Buscando '{nome_arquivo}'...", "dim")
        candidatos = buscar_arquivos(nome_arquivo, self._log)
        if not candidatos:
            self._responder(f"Arquivo nao encontrado: '{nome_arquivo}'.", "erro")
            return
        if len(candidatos) == 1:
            origem = candidatos[0]
            self._log(f"Arquivo: {origem.name}  ({origem.parent})", "normal")
            self.after(0, lambda: self._resolver_destino(origem, nome_destino))
        else:
            self.after(0, lambda: self._selecionar_origem_mover(candidatos, nome_destino))

    def _selecionar_origem_mover(self, candidatos: list, nome_destino: str) -> None:
        j = JanelaSelecao(self, candidatos, "arquivo")
        self.wait_window(j)
        if j.escolha:
            self._resolver_destino(j.escolha, nome_destino)
        else:
            self._log("Operacao cancelada.", "aviso")

    def _resolver_destino(self, origem: Path, nome_destino: str) -> None:
        direto = Path(nome_destino).expanduser()
        if direto.exists() and direto.is_dir():
            self._executar_mover(origem, direto)
            return
        self._log(f"Buscando pasta '{nome_destino}'...", "dim")

        def buscar() -> None:
            cands = buscar_pastas_fs(nome_destino)
            self.after(0, lambda: self._tratar_destino(origem, nome_destino, cands))

        threading.Thread(target=buscar, daemon=True).start()

    def _tratar_destino(self, origem: Path, nome_destino: str, cands: list) -> None:
        if not cands:
            j = JanelaConfirm(self, f"Pasta '{nome_destino}' nao encontrada.\nCriar em {HOME}?")
            self.wait_window(j)
            if j.resultado:
                nova = HOME / nome_destino
                try:
                    nova.mkdir(parents=True, exist_ok=True)
                    self._log(f"Pasta criada: {nova}", "ok")
                    self._executar_mover(origem, nova)
                except Exception as e:
                    self._responder(f"ERRO ao criar pasta: {e}", "erro")
            else:
                self._log("Operacao cancelada.", "aviso")
        elif len(cands) == 1:
            self._executar_mover(origem, cands[0])
        else:
            j = JanelaSelecao(self, cands, "pasta")
            self.wait_window(j)
            if j.escolha:
                self._executar_mover(origem, j.escolha)
            else:
                self._log("Operacao cancelada.", "aviso")

    def _executar_mover(self, origem: Path, pasta_destino: Path) -> None:
        novo = pasta_destino / origem.name
        if novo.exists():
            j = JanelaConfirm(self, f"Ja existe '{novo.name}' no destino.\nSubstituir?")
            self.wait_window(j)
            if not j.resultado:
                self._log("Operacao cancelada.", "aviso")
                return
        try:
            shutil.move(str(origem), str(novo))
            self.historico.registrar_mover(origem, novo)
            self._log(f"Movido: {origem.name}", "ok")
            self._log(f"  De:   {origem.parent}", "dim")
            self._log(f"  Para: {pasta_destino}", "dim")
            self._chat(f"Arquivo movido:\n  {origem.name}\n  -> {pasta_destino}", "alma")
        except PermissionError:
            self._responder("ERRO: sem permissao. Execute como Administrador.", "erro")
        except Exception as e:
            self._responder(f"ERRO ao mover: {e}", "erro")

    def _abrir(self, nome: str) -> None:
        nome = nome.strip()
        self._log(f"Buscando '{nome}'...", "dim")
        candidatos = buscar_arquivos(nome, self._log)
        if not candidatos:
            self._responder(f"Arquivo nao encontrado: '{nome}'.", "erro")
            return
        if len(candidatos) == 1:
            arq = candidatos[0]
            self._log(f"Abrindo: {arq}", "normal")
            res = abrir_arquivo_so(arq)
            if res is True:
                self._chat(f"Arquivo aberto: {arq.name}", "alma")
            else:
                self._responder(f"ERRO ao abrir: {res}", "erro")
        else:
            self.after(0, lambda: self._selecionar_e_abrir(candidatos))

    def _selecionar_e_abrir(self, candidatos: list) -> None:
        j = JanelaSelecao(self, candidatos, "arquivo")
        self.wait_window(j)
        if j.escolha:
            res = abrir_arquivo_so(j.escolha)
            if res is True:
                self._chat(f"Arquivo aberto: {j.escolha.name}", "alma")
            else:
                self._responder(f"ERRO ao abrir: {res}", "erro")
        else:
            self._log("Operacao cancelada.", "aviso")

    def _listar(self, nome_pasta: str | None = None) -> None:
        if nome_pasta is None:
            alvo = self._get_alma_dir()
            if not any(alvo.iterdir()):
                self._responder("Pasta A.L.M.A ainda nao tem arquivos.", "aviso")
                return
            self._exibir_arvore(alvo)
        else:
            self._log(f"Buscando pasta '{nome_pasta}'...", "dim")
            candidatos = buscar_pastas_fs(nome_pasta, self._log)
            if not candidatos:
                self._responder(f"Pasta nao encontrada: '{nome_pasta}'.", "erro")
                return
            if len(candidatos) == 1:
                self._exibir_arvore(candidatos[0])
            else:
                self.after(0, lambda: self._selecionar_e_listar(candidatos))

    def _selecionar_e_listar(self, candidatos: list) -> None:
        j = JanelaSelecao(self, candidatos, "pasta")
        self.wait_window(j)
        if j.escolha:
            self._exibir_arvore(j.escolha)

    def _exibir_arvore(self, pasta: Path) -> None:
        linhas = arvore_pasta(pasta)
        self._log(f"\n{pasta}", "acento")
        for linha in linhas:
            self._log(linha, "normal")
        if not linhas:
            self._log("  (pasta vazia)", "dim")
        self._chat(f"Listagem de: {pasta.name} — {len(linhas)} itens", "alma")

    # ------------------------------------------------------------------
    #  DESFAZER
    # ------------------------------------------------------------------

    def _desfazer(self) -> None:
        if self.historico.vazio():
            self._responder("Nada para desfazer.", "aviso")
            return
        acao = self.historico.pop()
        if acao[0] == "mover":
            _, origem_original, destino_final = acao
            if not destino_final.exists():
                self._responder("Arquivo nao encontrado para desfazer mover.", "erro")
                return
            try:
                shutil.move(str(destino_final), str(origem_original))
                self._log(f"Desfeito: arquivo retornou para {origem_original.parent}", "ok")
                self._chat(f"Acao desfeita:\n  {destino_final.name} -> {origem_original.parent}", "alma")
            except Exception as e:
                self._responder(f"ERRO ao desfazer mover: {e}", "erro")

        elif acao[0] == "criar":
            _, caminho = acao
            if not caminho.exists():
                self._responder("Arquivo/pasta ja nao existe.", "aviso")
                return
            try:
                if caminho.is_dir():
                    shutil.rmtree(str(caminho))
                else:
                    caminho.unlink()
                self._log(f"Desfeito: '{caminho.name}' removido.", "ok")
                self._chat(f"Criacao desfeita: {caminho.name}", "alma")
            except Exception as e:
                self._responder(f"ERRO ao desfazer criacao: {e}", "erro")

        elif acao[0] == "renomear":
            _, caminho_antigo, caminho_novo = acao
            if not caminho_novo.exists():
                self._responder("Arquivo nao encontrado para desfazer renomear.", "erro")
                return
            try:
                caminho_novo.rename(caminho_antigo)
                self._log(f"Desfeito: '{caminho_novo.name}' -> '{caminho_antigo.name}'", "ok")
                self._chat(f"Renomear desfeito:\n  {caminho_novo.name} -> {caminho_antigo.name}", "alma")
            except Exception as e:
                self._responder(f"ERRO ao desfazer renomear: {e}", "erro")

    # ------------------------------------------------------------------
    #  CONFIGURACOES
    # ------------------------------------------------------------------

    def _abrir_config(self) -> None:
        j = JanelaConfig(self)
        self.wait_window(j)
        self._log("\nPastas de busca atualizadas.", "acento")
        for p in get_pastas_busca_ativas():
            self._log(f"  {p}", "dim")

# =================================================================
#  ENTRY POINT
# =================================================================

if __name__ == "__main__":
    app = AlmaApp()
    app.mainloop()