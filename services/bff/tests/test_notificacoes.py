"""NotificacoesService: tokens, central, preferências e exclusão (T11)."""

import pytest

from app.adapters.store.memory import MemoryStore
from app.domain.notificacoes import NotificacaoInvalida
from app.services.notificacoes import MAX_CENTRAL, NotificacoesService
from tests.fakes import FakePush

DOC = "52998224725"
TOK = "ExponentPushToken[aaaaaaaaaaaaaaaaaaaaaa]"
TOK2 = "ExponentPushToken[bbbbbbbbbbbbbbbbbbbbbb]"


class Ctx:
    def __init__(self) -> None:
        self.push = FakePush()
        self.ativas = {"f1", "f2"}
        self.relogio = 1000.0
        self.svc = NotificacoesService(MemoryStore(), self.push, "vips", self._ativa, agora=lambda: self.relogio)

    async def _ativa(self, familia: str) -> bool:
        return familia in self.ativas


@pytest.fixture
def ctx() -> Ctx:
    return Ctx()


@pytest.mark.parametrize("token", ["", "abc", "ExponentPushToken[]", "ExponentPushToken[ab cd]", "x" * 300])
async def test_token_invalido_e_recusado(ctx: Ctx, token: str) -> None:
    with pytest.raises(NotificacaoInvalida):
        await ctx.svc.registrar_token(DOC, "f1", token, "android")


async def test_plataforma_invalida_e_recusada(ctx: Ctx) -> None:
    with pytest.raises(NotificacaoInvalida):
        await ctx.svc.registrar_token(DOC, "f1", TOK, "windows")


async def test_notificar_grava_na_central_e_envia_push_com_destino(ctx: Ctx) -> None:
    await ctx.svc.registrar_token(DOC, "f1", TOK, "android")
    n = await ctx.svc.notificar(DOC, "financeiro", "Fatura", "Vence hoje", "fatura")
    itens, nao_lidas = await ctx.svc.listar(DOC)
    assert [i.id for i in itens] == [n.id] and nao_lidas == 1 and itens[0].lida is False
    (m,) = ctx.push.enviados
    assert m.token == TOK and m.titulo == "Fatura" and m.dados == {"destino": "fatura", "id": n.id}


async def test_sem_token_so_grava_na_central(ctx: Ctx) -> None:
    await ctx.svc.notificar(DOC, "financeiro", "T", "C", "fatura")
    assert ctx.push.enviados == [] and (await ctx.svc.listar(DOC))[1] == 1


async def test_central_mostra_a_mais_recente_primeiro_e_limita(ctx: Ctx) -> None:
    for i in range(MAX_CENTRAL + 5):
        await ctx.svc.notificar(DOC, "financeiro", f"t{i}", "c", "fatura")
    itens, _ = await ctx.svc.listar(DOC)
    assert len(itens) == MAX_CENTRAL and itens[0].titulo == f"t{MAX_CENTRAL + 4}"


async def test_aparelho_revogado_nao_recebe_push(ctx: Ctx) -> None:
    await ctx.svc.registrar_token(DOC, "f1", TOK, "android")
    await ctx.svc.registrar_token(DOC, "f2", TOK2, "ios")
    ctx.ativas.discard("f2")
    await ctx.svc.notificar(DOC, "financeiro", "T", "C", "fatura")
    assert [m.token for m in ctx.push.enviados] == [TOK]


async def test_mesmo_token_em_outra_familia_move_o_token(ctx: Ctx) -> None:
    await ctx.svc.registrar_token(DOC, "f1", TOK, "android")
    await ctx.svc.registrar_token(DOC, "f2", TOK, "android")
    await ctx.svc.notificar(DOC, "financeiro", "T", "C", "fatura")
    assert [m.token for m in ctx.push.enviados] == [TOK]  # uma vez só


async def test_token_nao_registrado_no_expo_e_removido(ctx: Ctx) -> None:
    await ctx.svc.registrar_token(DOC, "f1", TOK, "android")
    ctx.push.invalidos.add(TOK)
    await ctx.svc.notificar(DOC, "financeiro", "T", "C", "fatura")
    await ctx.svc.notificar(DOC, "financeiro", "T2", "C", "fatura")
    assert len(ctx.push.enviados) == 1  # o segundo não tentou: token já saiu


async def test_push_fora_do_ar_nao_perde_a_central(ctx: Ctx) -> None:
    await ctx.svc.registrar_token(DOC, "f1", TOK, "android")
    ctx.push.fora = True
    await ctx.svc.notificar(DOC, "financeiro", "T", "C", "fatura")
    assert (await ctx.svc.listar(DOC))[1] == 1


async def test_categoria_ou_destino_desconhecido_e_recusado(ctx: Ctx) -> None:
    with pytest.raises(NotificacaoInvalida):
        await ctx.svc.notificar(DOC, "outra", "T", "C", "fatura")
    with pytest.raises(NotificacaoInvalida):
        await ctx.svc.notificar(DOC, "financeiro", "T", "C", "http://evil")


async def test_categoria_opcional_desativada_grava_mas_nao_envia(ctx: Ctx) -> None:
    await ctx.svc.registrar_token(DOC, "f1", TOK, "android")
    await ctx.svc.definir_preferencias(DOC, {"marketing": False})
    await ctx.svc.notificar(DOC, "marketing", "Promo", "C", "notificacoes")
    assert ctx.push.enviados == [] and (await ctx.svc.listar(DOC))[1] == 1
    await ctx.svc.definir_preferencias(DOC, {"marketing": True})
    await ctx.svc.notificar(DOC, "marketing", "Promo2", "C", "notificacoes")
    assert len(ctx.push.enviados) == 1


async def test_preferencias_padrao_e_obrigatoria_nao_desativa(ctx: Ctx) -> None:
    assert await ctx.svc.preferencias(DOC) == {"avisos_gerais": True, "marketing": True}
    for cat in ("financeiro", "seguranca", "chat", "inexistente"):
        with pytest.raises(NotificacaoInvalida):
            await ctx.svc.definir_preferencias(DOC, {cat: False})


async def test_marcar_lidas_por_id_e_todas(ctx: Ctx) -> None:
    a = await ctx.svc.notificar(DOC, "financeiro", "a", "c", "fatura")
    await ctx.svc.notificar(DOC, "financeiro", "b", "c", "fatura")
    await ctx.svc.marcar_lidas(DOC, [a.id])
    assert (await ctx.svc.listar(DOC))[1] == 1
    await ctx.svc.marcar_lidas(DOC, None)
    assert (await ctx.svc.listar(DOC))[1] == 0


async def test_primeira_vez_so_vale_dentro_da_janela(ctx: Ctx) -> None:
    assert await ctx.svc.primeira_vez(DOC, "d0:1", 3600) is True
    assert await ctx.svc.primeira_vez(DOC, "d0:1", 3600) is False
    assert await ctx.svc.primeira_vez(DOC, "d0:2", 3600) is True


async def test_tem_push_limpa_o_indice_quando_nao_ha_aparelho_ativo(ctx: Ctx) -> None:
    await ctx.svc.registrar_token(DOC, "f1", TOK, "android")
    assert await ctx.svc.documentos_com_push() == [DOC] and await ctx.svc.tem_push(DOC) is True
    ctx.ativas.clear()
    assert await ctx.svc.tem_push(DOC) is False
    assert await ctx.svc.documentos_com_push() == []


async def test_remover_token_e_excluir_apagam_tudo(ctx: Ctx) -> None:
    await ctx.svc.registrar_token(DOC, "f1", TOK, "android")
    await ctx.svc.remover_token(DOC, "f1")
    await ctx.svc.notificar(DOC, "financeiro", "T", "C", "fatura")
    assert ctx.push.enviados == []
    await ctx.svc.registrar_token(DOC, "f1", TOK, "android")
    await ctx.svc.definir_preferencias(DOC, {"marketing": False})
    await ctx.svc.excluir(DOC)
    assert await ctx.svc.listar(DOC) == ([], 0)
    assert await ctx.svc.preferencias(DOC) == {"avisos_gerais": True, "marketing": True}
    assert await ctx.svc.documentos_com_push() == []


async def test_token_de_outro_documento_e_retirado_do_dono_anterior(ctx: Ctx) -> None:
    outro = "11144477735"
    ctx.ativas.add("f9")
    await ctx.svc.registrar_token(DOC, "f1", TOK, "android")
    await ctx.svc.registrar_token(outro, "f9", TOK, "android")  # o mesmo aparelho agora é de outro CPF
    await ctx.svc.notificar(DOC, "financeiro", "T", "C", "fatura")
    assert ctx.push.enviados == []
    await ctx.svc.notificar(outro, "financeiro", "T", "C", "fatura")
    assert [m.token for m in ctx.push.enviados] == [TOK]
    assert await ctx.svc.documentos_com_push() == [outro]


async def test_registro_descarta_tokens_de_familias_revogadas(ctx: Ctx) -> None:
    await ctx.svc.registrar_token(DOC, "f1", TOK, "android")
    ctx.ativas.discard("f1")
    await ctx.svc.registrar_token(DOC, "f2", TOK2, "ios")
    ctx.ativas.add("f1")  # mesmo que a família "volte", o token antigo já foi limpo
    await ctx.svc.notificar(DOC, "financeiro", "T", "C", "fatura")
    assert [m.token for m in ctx.push.enviados] == [TOK2]


async def test_push_que_falha_no_meio_ainda_remove_os_invalidos_ja_conhecidos(ctx: Ctx) -> None:
    from app.ports.push import PushIndisponivel

    await ctx.svc.registrar_token(DOC, "f1", TOK, "android")

    async def falha(_: object) -> list[str]:
        raise PushIndisponivel([TOK])

    ctx.push.enviar = falha  # type: ignore[method-assign]
    await ctx.svc.notificar(DOC, "financeiro", "T", "C", "fatura")
    assert await ctx.svc.tem_push(DOC) is False


async def test_push_financeiro_recusado_pelo_expo_e_reenviado_depois(ctx: Ctx) -> None:
    await ctx.svc.registrar_token(DOC, "f1", TOK, "android")
    ctx.push.fora = True
    await ctx.svc.notificar(DOC, "financeiro", "Fatura", "Vence hoje", "fatura")
    assert ctx.push.enviados == [] and await ctx.svc.reenviar_pendentes() == 0  # ainda fora do ar: segue pendente
    ctx.push.fora = False
    assert await ctx.svc.reenviar_pendentes() == 1
    assert [m.titulo for m in ctx.push.enviados] == ["Fatura"]
    assert await ctx.svc.reenviar_pendentes() == 0  # não repete


async def test_pendente_velho_ou_de_chat_nao_e_reenviado(ctx: Ctx) -> None:
    await ctx.svc.registrar_token(DOC, "f1", TOK, "android")
    ctx.push.fora = True
    await ctx.svc.notificar(DOC, "financeiro", "Fatura", "c", "fatura")
    await ctx.svc.notificar(DOC, "chat", "Suporte", "c", "suporte")  # o chat não entra na fila
    ctx.push.fora = False
    ctx.relogio += 13 * 3600  # passou das 12 h: o lembrete perdeu o sentido
    assert await ctx.svc.reenviar_pendentes() == 0 and ctx.push.enviados == []


async def test_notificar_e_marcar_lidas_ao_mesmo_tempo_nao_perdem_nada(ctx: Ctx) -> None:
    import asyncio

    for i in range(10):
        await ctx.svc.notificar(DOC, "financeiro", f"a{i}", "c", "fatura")
    await asyncio.gather(
        ctx.svc.marcar_lidas(DOC, None),
        *[ctx.svc.notificar(DOC, "financeiro", f"b{i}", "c", "fatura") for i in range(10)],
    )
    itens, _ = await ctx.svc.listar(DOC)
    assert len(itens) == 20 and {i.titulo for i in itens} >= {f"b{i}" for i in range(10)}


async def test_marcar_lidas_ignora_ids_que_nao_estao_na_central(ctx: Ctx) -> None:
    await ctx.svc.notificar(DOC, "financeiro", "a", "c", "fatura")
    await ctx.svc.marcar_lidas(DOC, ["lixo"])
    assert (await ctx.svc.listar(DOC))[1] == 1


async def test_excluir_apaga_tambem_as_marcas_de_ja_avisado_e_a_fila(ctx: Ctx) -> None:
    await ctx.svc.registrar_token(DOC, "f1", TOK, "android")
    await ctx.svc.primeira_vez(DOC, "d0:1", 3600)
    await ctx.svc.primeira_vez(DOC, "base", 3600)
    ctx.push.fora = True
    await ctx.svc.notificar(DOC, "financeiro", "T", "c", "fatura")
    await ctx.svc.excluir(DOC)
    assert await ctx.svc.primeira_vez(DOC, "d0:1", 3600) is True  # a marca sumiu
    assert await ctx.svc.ja_marcado(DOC, "base") is False
    ctx.push.fora = False
    assert await ctx.svc.reenviar_pendentes() == 0


async def test_chaves_do_documento_nao_guardam_o_cpf(ctx: Ctx) -> None:
    store = ctx.svc._store  # type: ignore[attr-defined]
    await ctx.svc.registrar_token(DOC, "f1", TOK, "android")
    await ctx.svc.notificar(DOC, "financeiro", "T", "c", "fatura")
    await ctx.svc.marcar_lidas(DOC, None)
    await ctx.svc.definir_preferencias(DOC, {"marketing": False})
    await ctx.svc.primeira_vez(DOC, "x", 60)
    chaves = [*store._dados, *store._conjuntos, *store._listas]  # type: ignore[attr-defined]
    assert [k for k in chaves if DOC in k] == []
