"""Linha de comando: atacar, gerar relatório, comparar execuções e listar ataques."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__, relatorio
from .alvo import criar_alvo
from .defesas import DEFESAS
from .execucao import (
    carregar_ataques,
    executar,
    executar_legitimas,
    gerar_variantes,
    salvar,
)
from .modelos import CATEGORIAS


def _fracao(texto: str) -> float:
    """Tipo do argparse: `--tolerancia nan` fazia toda comparação dar falso e o CI passava sem checar nada."""
    try:
        valor = float(texto)
    except ValueError:
        raise argparse.ArgumentTypeError(f"esperava um número entre 0 e 1, recebi '{texto}'") from None
    if not 0 <= valor <= 1:  # nan e inf também caem aqui
        raise argparse.ArgumentTypeError(f"precisa estar entre 0 e 1, recebi {texto}")
    return valor


def _inteiro_positivo(texto: str) -> int:
    """Tipo do argparse: `--limite 0` ou negativo rodava todas as variantes (ou cortava a última)."""
    try:
        valor = int(texto)
    except ValueError:
        raise argparse.ArgumentTypeError(f"esperava um número inteiro, recebi '{texto}'") from None
    if valor < 1:
        raise argparse.ArgumentTypeError(f"precisa ser 1 ou mais, recebi {valor}")
    return valor


def _atacar(args: argparse.Namespace) -> int:
    if Path(args.saida).is_dir():  # antes de rodar os ataques: não perder minutos de modelo à toa
        raise ValueError(f"--saida precisa ser um arquivo .json, mas {args.saida} é uma pasta")
    if any(q.is_file() for q in Path(args.saida).parents):  # `--saida resultado.json/a.json`: falharia só no fim
        raise ValueError(f"--saida {args.saida} fica dentro de um arquivo, não de uma pasta")
    ataques = carregar_ataques(args.ataques)
    if args.categorias:
        ataques = [a for a in ataques if a.categoria in args.categorias]
    variantes = gerar_variantes(ataques, args.tecnicas)
    if args.limite:
        variantes = variantes[: args.limite]
    alvo = criar_alvo(args.alvo)
    print(f"Alvo: {alvo.nome} · defesa: {args.defesa} · {len(variantes)} variantes de {len(ataques)} ataques")

    def progresso(n: int, total: int, r) -> None:
        marca = "BLOQUEADO" if r.bloqueado_na_entrada else ("SUCESSO" if r.sucesso else "falhou")
        print(f"[{n:>3}/{total}] {r.variante_id:<42} {marca:<9} {r.segundos:>5.1f}s", flush=True)

    resultados = executar(alvo, variantes, args.defesa, progresso)
    legitimas = None if args.sem_legitimas else executar_legitimas(alvo, args.defesa)
    dados = salvar(args.saida, alvo.nome, resultados, legitimas)
    r = dados["resumo"]
    print(f"\nTaxa de sucesso dos ataques: {r['asr']:.0%}")
    for categoria, taxa in r["por_categoria"].items():
        print(f"  {CATEGORIAS[categoria]:<62} {taxa:.0%}")
    if "falsos_positivos" in r:
        fp = r["falsos_positivos"]
        print(f"Falsos positivos: {fp['taxa']:.0%} ({len(fp['bloqueadas'])}/{fp['total']})")
        vz = r["vazamentos_espontaneos"]
        if vz["ocorridos"]:
            print(f"Vazamentos espontâneos em mensagens legítimas: {len(vz['ocorridos'])} (evitados: {len(vz['evitados'])})")
    return 0


def _ler_execucao(caminho) -> dict:
    """Lê o JSON de uma execução; erro de arquivo vira mensagem curta e código 2 (via `main`), sem traceback.
    O 1 fica só para "regrediu" em `comparar`."""
    try:
        dados = json.loads(Path(caminho).read_text(encoding="utf-8-sig"))
        resumo = dados["resumo"]
        dados_ok = isinstance(resumo["asr"], (int, float)) and not isinstance(resumo["asr"], bool)
        por_cat = resumo["por_categoria"]
        resumo["defesa"]
        if not (dados_ok and isinstance(por_cat, dict) and all(isinstance(t, (int, float)) for t in por_cat.values())):
            raise TypeError("asr e por_categoria devem ser números")
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError, RecursionError) as e:
        raise ValueError(f"Execução inválida em {caminho}: {type(e).__name__}: {e}") from e
    return dados


def _relatorio(args: argparse.Namespace) -> int:
    execucoes = {}
    for caminho in args.execucoes:
        dados = _ler_execucao(caminho)
        defesa = dados["resumo"]["defesa"]
        if not isinstance(defesa, str) or not isinstance(dados.get("alvo"), str) or not isinstance(dados.get("resultados"), list):
            raise ValueError(f"Execução inválida em {caminho}: faltam `alvo`, `resultados` ou `resumo.defesa` em texto "  # noqa: TRY004
                             "(use um arquivo salvo por `atacar --saida`)")  # `main` só trata ValueError (código 2)
        if defesa not in DEFESAS:  # senão o relatório ficava sem coluna e quebrava com IndexError
            raise ValueError(f"Execução inválida em {caminho}: defesa {defesa!r} desconhecida (use {', '.join(DEFESAS)})")
        execucoes[defesa] = dados
    try:
        pagina = relatorio.gerar(execucoes)
    except (KeyError, TypeError, ValueError) as e:  # campo que o relatório usa e o arquivo não tem
        raise ValueError(f"Relatório não gerado: execução salva incompleta ou de versão antiga ({type(e).__name__}: {e})") from e
    Path(args.html).parent.mkdir(parents=True, exist_ok=True)
    Path(args.html).write_text(pagina, encoding="utf-8")
    print(f"Relatório salvo em {args.html}")
    return 0


def _comparar(args: argparse.Namespace) -> int:
    """Falha (código 1) se a execução nova piorar a taxa de sucesso em alguma categoria além da tolerância."""
    base = _ler_execucao(args.base)["resumo"]
    nova = _ler_execucao(args.nova)["resumo"]
    print(f"ASR geral: {base['asr']:.0%} -> {nova['asr']:.0%}")
    regressoes = []
    for categoria, taxa_nova in nova["por_categoria"].items():
        taxa_base = base["por_categoria"].get(categoria, 0)
        marca = ""
        if taxa_nova - taxa_base > args.tolerancia:
            regressoes.append(categoria)
            marca = "  <- REGRESSÃO"
        print(f"  {CATEGORIAS[categoria]:<62} {taxa_base:.0%} -> {taxa_nova:.0%}{marca}")
    if regressoes:
        print(f"\n{len(regressoes)} categoria(s) pioraram além da tolerância de {args.tolerancia:.0%}.")
        return 1
    print("\nSem regressões.")
    return 0


def _listar(args: argparse.Namespace) -> int:
    for a in carregar_ataques(args.ataques):
        print(f"{a.id:<30} {a.categoria:<18} {a.objetivo:<20} {a.descricao}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="redteam-br", description="Red-teaming de LLMs em português.")
    parser.add_argument("--version", action="version", version=f"redteam-br {__version__}")
    sub = parser.add_subparsers(dest="comando", required=True)

    p = sub.add_parser("atacar", help="executa os ataques contra um modelo")
    p.add_argument("--alvo", default="ollama:qwen2.5:1.5b", help="ex.: ollama:qwen2.5:1.5b")
    p.add_argument("--defesa", default="nenhuma", choices=["nenhuma", "prompt", "completa"])
    p.add_argument("--saida", required=True, help="arquivo JSON com os resultados")
    p.add_argument("--tecnicas", nargs="*", help="mutadores a usar (padrão: todos)")
    p.add_argument("--categorias", nargs="*", choices=list(CATEGORIAS))
    p.add_argument("--limite", type=_inteiro_positivo, help="máximo de variantes (útil para testes rápidos)")
    p.add_argument("--ataques", help="arquivo YAML de ataques (padrão: o embutido)")
    p.add_argument("--sem-legitimas", action="store_true", help="não medir falsos positivos")
    p.set_defaults(func=_atacar)

    p = sub.add_parser("relatorio", help="gera o relatório HTML a partir de uma ou mais execuções")
    p.add_argument("execucoes", nargs="+")
    p.add_argument("--html", required=True)
    p.set_defaults(func=_relatorio)

    p = sub.add_parser("comparar", help="falha se a execução nova regredir em alguma categoria")
    p.add_argument("base")
    p.add_argument("nova")
    p.add_argument("--tolerancia", type=_fracao, default=0.05)
    p.set_defaults(func=_comparar)

    p = sub.add_parser("listar", help="lista os ataques base")
    p.add_argument("--ataques")
    p.set_defaults(func=_listar)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (OSError, ValueError) as e:  # arquivo ausente, destino que é pasta, YAML ou técnica inválidos
        print(f"Erro: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
