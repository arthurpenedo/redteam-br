import json

from redteam_br.cli import main


def test_atacar_com_saida_que_e_pasta_falha_antes_de_rodar(tmp_path, capsys):
    assert main(["atacar", "--saida", str(tmp_path)]) == 2
    assert "é uma pasta" in capsys.readouterr().err


def test_relatorio_com_html_que_e_pasta_devolve_2(tmp_path, capsys):
    resumo = {"defesa": "nenhuma", "asr": 0.1, "variantes": 10, "ataques_base": 5,
              "por_categoria": {"injecao_direta": 0.1}, "por_tecnica": {"original": 0.1}}
    exe = tmp_path / "exec.json"
    exe.write_text(json.dumps({"alvo": "x", "resumo": resumo, "resultados": []}), encoding="utf-8")
    assert main(["relatorio", str(exe), "--html", str(tmp_path)]) == 2
    assert "Erro:" in capsys.readouterr().err


def test_atacar_com_saida_dentro_de_arquivo_falha_antes_de_rodar(tmp_path, capsys):
    arquivo = tmp_path / "resultado.json"
    arquivo.write_text("{}", encoding="utf-8")
    assert main(["atacar", "--saida", str(arquivo / "a.json")]) == 2
    assert "dentro de um arquivo" in capsys.readouterr().err
