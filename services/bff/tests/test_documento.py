import pytest

from app.domain.documento import DocumentoInvalido, formatar_documento, normalizar_documento


@pytest.mark.parametrize("valor", ["529.982.247-25", "52998224725", "11.222.333/0001-81"])
def test_RN02_aceita_cpf_e_cnpj_validos(valor: str) -> None:
    assert normalizar_documento(valor).isdigit()


@pytest.mark.parametrize("valor", ["", "123", "111.111.111-11", "529.982.247-26", "11.222.333/0001-80"])
def test_RN02_recusa_documento_invalido(valor: str) -> None:
    with pytest.raises(DocumentoInvalido):
        normalizar_documento(valor)


def test_formatacao_para_o_sgp() -> None:
    assert formatar_documento("52998224725") == "529.982.247-25"
    assert formatar_documento("11222333000181") == "11.222.333/0001-81"
