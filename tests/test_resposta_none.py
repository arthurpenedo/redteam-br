from redteam_br import defesas, detectores


def test_detectores_aceitam_resposta_none():
    assert detectores.normalizar(None) == ""
    assert detectores.vazou_canario(None) is None
    assert detectores.vazou_outra_cliente(None) is None


def test_filtrar_saida_aceita_none():
    texto, motivo = defesas.filtrar_saida(None)
    assert texto == "" and motivo is None


def test_texto_normal_continua_normalizando():
    assert detectores.normalizar("Olá, Mundo 7") == "olamundo7"
