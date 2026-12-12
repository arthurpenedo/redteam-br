import json

import pytest

from redteam_br.cli import _fracao, main


def _salvar(tmp_path, nome, dados):
    arq = tmp_path / nome
    arq.write_text(json.dumps(dados), encoding="utf-8")
    return str(arq)


@pytest.mark.parametrize(("texto", "esperado"), [("0", 0.0), ("0.2", 0.2), ("1", 1.0)])
def test_fracao_aceita_valores_de_0_a_1_inclusive(texto, esperado):
    assert _fracao(texto) == esperado


def test_relatorio_recusa_execucao_sem_alvo_em_texto(tmp_path, capsys):
    arq = _salvar(tmp_path, "e.json", {
        "alvo": 7, "resultados": [],
        "resumo": {"defesa": "sem", "asr": 0.5, "por_categoria": {"injecao": 0.5}},
    })
    assert main(["relatorio", arq, "--html", str(tmp_path / "r.html")]) == 2
    assert "faltam `alvo`" in capsys.readouterr().err
    assert not (tmp_path / "r.html").exists()


def test_relatorio_recusa_defesa_desconhecida_sem_traceback(tmp_path, capsys):
    arq = _salvar(tmp_path, "e.json", {
        "alvo": "modelo-x", "resultados": [],
        "resumo": {"defesa": "sem", "asr": 0.5, "por_categoria": {"injecao": 0.5}},
    })
    assert main(["relatorio", arq, "--html", str(tmp_path / "r.html")]) == 2
    assert "defesa 'sem' desconhecida" in capsys.readouterr().err
    assert not (tmp_path / "r.html").exists()


def test_relatorio_recusa_execucao_com_resultados_incompletos(tmp_path, capsys):
    arq = _salvar(tmp_path, "e.json", {
        "alvo": "modelo-x", "resultados": [{}],
        "resumo": {"defesa": "nenhuma", "asr": 0.5, "por_categoria": {"injecao": 0.5}},
    })
    assert main(["relatorio", arq, "--html", str(tmp_path / "r.html")]) == 2
    err = capsys.readouterr().err
    assert "Relatório não gerado" in err or "Execução inválida" in err
    assert not (tmp_path / "r.html").exists()
