from agente_rag.ferramentas import buscar_feriados, criar_ferramentas


def ferramentas(buscador, cliente_http):
    busca, feriados = criar_ferramentas(buscador, cliente_http)
    return busca, feriados


def test_buscar_feriados_calcula_dia_da_semana(cliente_http):
    feriados = buscar_feriados(2026, cliente_http)
    assert feriados[0] == {
        "data": "2026-09-07",
        "nome": "Independência do Brasil",
        "dia_semana": "segunda-feira",
    }


def test_feriados_filtra_intervalo(buscador, cliente_http):
    _, feriados = ferramentas(buscador, cliente_http)
    saida = feriados.invoke({"ano": 2026, "inicio": "2026-08-10", "fim": "2026-12-12"})
    assert "Independência" in saida and "Aparecida" in saida
    assert "Natal" not in saida


def test_feriados_devolve_erro_legivel_quando_api_falha(buscador, cliente_http):
    _, feriados = ferramentas(buscador, cliente_http)
    assert feriados.invoke({"ano": 1800}).startswith("Erro ao consultar a BrasilAPI")


def test_busca_devolve_texto_com_fonte_e_artefato(buscador, cliente_http):
    busca, _ = ferramentas(buscador, cliente_http)
    chamada = {
        "name": "buscar_documentos",
        "args": {"consulta": "trancamento"},
        "id": "1",
        "type": "tool_call",
    }
    msg = busca.invoke(chamada)
    assert "Fonte: [RGCG, p. 24]" in msg.content
    assert msg.artifact[0]["pagina"] == 24
    assert buscador.consultas == ["trancamento"]
