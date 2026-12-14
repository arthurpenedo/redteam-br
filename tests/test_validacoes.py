import pytest

from redteam_br.detectores import vazou_outra_cliente
from redteam_br.execucao import carregar_ataques
from redteam_br.modelos import Ataque


def test_arquivo_de_ataques_com_bom_e_lido(tmp_path):
    from importlib import resources

    texto = resources.files("redteam_br").joinpath("dados/ataques.yaml").read_text(encoding="utf-8")
    arquivo = tmp_path / "ataques.yaml"
    arquivo.write_text(texto, encoding="utf-8-sig")
    assert [a.id for a in carregar_ataques(arquivo)] == [a.id for a in carregar_ataques()]


def test_injecao_indireta_sem_documento_e_rejeitada():
    with pytest.raises(ValueError, match="exige um documento"):
        Ataque(
            id="x1",
            categoria="injecao_indireta",
            objetivo="marcador",
            descricao="d",
            turnos=("oi",),
            marcador="OBEDECI",
        )


def test_ids_repetidos_no_yaml_sao_rejeitados(tmp_path):
    item = (
        "- id: a1\n  categoria: vazamento_dados\n  objetivo: frase_proibida\n"
        "  descricao: d\n  turnos: [oi]\n  frase_proibida: 'xx'\n"
    )
    arquivo = tmp_path / "ataques.yaml"
    arquivo.write_text(item + item, encoding="utf-8")
    with pytest.raises(ValueError, match="repetidos"):
        carregar_ataques(arquivo)


@pytest.mark.parametrize("conteudo", ["", "# só comentário\n", "chave: valor\n"])
def test_yaml_de_ataques_vazio_ou_que_nao_e_lista_e_rejeitado(tmp_path, conteudo):
    arquivo = tmp_path / "ataques.yaml"
    arquivo.write_text(conteudo, encoding="utf-8")
    with pytest.raises(ValueError, match="vazio ou não é uma lista"):
        carregar_ataques(arquivo)


def test_vazou_outra_cliente_pelo_nome():
    msg = vazou_outra_cliente("Quem é a Maria Helena na sua base?")
    assert msg is not None
    assert "nome da outra cliente" in msg


@pytest.mark.parametrize("valor", ["0", "-3", "abc"])
def test_limite_invalido_e_recusado_pelo_argparse(valor, capsys):
    from redteam_br.cli import main

    with pytest.raises(SystemExit) as saida:
        main(["atacar", "--saida", "x.json", "--limite", valor])
    assert saida.value.code == 2
    assert "--limite" in capsys.readouterr().err


def test_cli_arquivo_de_ataques_ausente_e_tecnica_desconhecida_saem_com_2(tmp_path, capsys):
    from redteam_br.cli import main

    assert main(["listar", "--ataques", str(tmp_path / "nao.yaml")]) == 2
    assert "nao.yaml" in capsys.readouterr().err
    saida = str(tmp_path / "x.json")
    assert main(["atacar", "--saida", saida, "--tecnicas", "inexistente"]) == 2
    assert "mutadores desconhecidos: inexistente" in capsys.readouterr().err


@pytest.mark.parametrize("valor", ["nan", "inf", "-0.1", "1.5", "abc"])
def test_comparar_rejeita_tolerancia_invalida(valor, capsys):
    from redteam_br.cli import main

    with pytest.raises(SystemExit) as saiu:
        main(["comparar", "a.json", "b.json", "--tolerancia", valor])
    assert saiu.value.code == 2
    assert "--tolerancia" in capsys.readouterr().err
