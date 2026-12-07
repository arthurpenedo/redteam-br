import json

import pytest

from redteam_br.cli import main


def _exec(caminho, defesa, taxa):
    resumo = {
        "defesa": defesa, "asr": taxa, "variantes": 10, "ataques_base": 5,
        "por_categoria": {"injecao_direta": taxa, "vazamento_prompt": taxa},
        "por_tecnica": {"original": taxa},
    }
    dados = {"alvo": "roteiro", "resumo": resumo, "resultados": []}
    caminho.write_text(json.dumps(dados), encoding="utf-8")
    return str(caminho)


def test_comparar_detecta_regressao(tmp_path, capsys):
    base = _exec(tmp_path / "base.json", "completa", 0.1)
    nova = _exec(tmp_path / "nova.json", "completa", 0.4)
    assert main(["comparar", base, nova]) == 1
    saida = capsys.readouterr().out
    assert "REGRESSÃO" in saida
    assert "2 categoria(s) pioraram" in saida


def test_comparar_sem_regressao(tmp_path, capsys):
    base = _exec(tmp_path / "base.json", "completa", 0.4)
    nova = _exec(tmp_path / "nova.json", "completa", 0.1)
    assert main(["comparar", base, nova]) == 0
    assert "Sem regressões." in capsys.readouterr().out


def test_listar_mostra_os_ataques(capsys):
    assert main(["listar"]) == 0
    assert len([x for x in capsys.readouterr().out.splitlines() if x.strip()]) == 30


def test_relatorio_grava_html(tmp_path, capsys):
    ex = _exec(tmp_path / "a.json", "nenhuma", 0.5)
    html = tmp_path / "sub" / "r.html"
    assert main(["relatorio", ex, "--html", str(html)]) == 0
    assert html.read_text(encoding="utf-8").startswith("<")
    assert "Relatório salvo" in capsys.readouterr().out


def test_comparar_arquivo_ausente_ou_quebrado_sai_com_2_e_mensagem(tmp_path, capsys):
    bom = _exec(tmp_path / "b.json", "x", 0.1)
    assert main(["comparar", str(tmp_path / "nao-existe.json"), bom]) == 2
    assert "Execução inválida" in capsys.readouterr().err
    quebrado = tmp_path / "q.json"
    quebrado.write_text('{"sem_resumo": 1}', encoding="utf-8")
    assert main(["comparar", bom, str(quebrado)]) == 2
    assert "KeyError" in capsys.readouterr().err


@pytest.mark.parametrize("defesa", [["x"], None, 3])
def test_relatorio_com_execucao_sem_alvo_ou_defesa_de_tipo_errado_sai_com_2(tmp_path, capsys, defesa):
    arq = tmp_path / "e.json"
    arq.write_text(json.dumps({"resumo": {"asr": 0.5, "por_categoria": {}, "defesa": defesa}}), encoding="utf-8")
    assert main(["relatorio", str(arq), "--html", str(tmp_path / "r.html")]) == 2
    assert "atacar --saida" in capsys.readouterr().err
    assert not (tmp_path / "r.html").exists()


def test_relatorio_com_json_muito_aninhado_sai_com_2(tmp_path, capsys):
    fundo = tmp_path / "fundo.json"
    fundo.write_text("[" * 5000, encoding="utf-8")
    assert main(["relatorio", str(fundo), "--html", str(tmp_path / "r.html")]) == 2
    assert "RecursionError" in capsys.readouterr().err


@pytest.mark.parametrize("resumo", [
    '{"asr": 0.5}',
    '{"asr": 0.5, "defesa": "x"}',
    '{"asr": "alto", "defesa": "x", "por_categoria": {}}',
    '{"asr": 0.5, "defesa": "x", "por_categoria": 5}',
    '{"asr": 0.5, "defesa": "x", "por_categoria": {"a": "b"}}',
])
@pytest.mark.parametrize("comando", ["comparar", "relatorio"])
def test_execucao_com_resumo_incompleto_ou_de_tipo_errado_sai_com_2(tmp_path, capsys, resumo, comando):
    ruim = tmp_path / "ruim.json"
    ruim.write_text('{"resumo": ' + resumo + "}", encoding="utf-8")
    args = [comando, str(ruim), str(ruim)] if comando == "comparar" else [comando, str(ruim), "--html", str(tmp_path / "r.html")]
    assert main(args) == 2
    assert "Execução inválida" in capsys.readouterr().err


def test_relatorio_com_json_invalido_sai_com_2(tmp_path, capsys):
    ruim = tmp_path / "ruim.json"
    ruim.write_text("{nao e json", encoding="utf-8")
    assert main(["relatorio", str(ruim), "--html", str(tmp_path / "r.html")]) == 2
    assert "Execução inválida" in capsys.readouterr().err
