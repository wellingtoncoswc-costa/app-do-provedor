"""Conjuntos do KeyValueStore: índice dos documentos com push (T11)."""

from app.adapters.store.memory import MemoryStore


async def test_conjunto_adiciona_sem_duplicar_lista_e_remove() -> None:
    s = MemoryStore()
    await s.sadd("c", "a")
    await s.sadd("c", "a")
    await s.sadd("c", "b")
    assert await s.smembers("c") == {"a", "b"}
    await s.srem("c", "a")
    assert await s.smembers("c") == {"b"}


async def test_conjunto_inexistente_e_vazio_e_remover_ausente_nao_falha() -> None:
    s = MemoryStore()
    assert await s.smembers("nada") == frozenset()
    await s.srem("nada", "x")


async def test_lista_poe_no_comeco_limita_e_delete_apaga() -> None:
    s = MemoryStore()
    for i in range(5):
        await s.lpush("l", str(i), 3, 60)
    assert await s.lrange("l") == ["4", "3", "2"]
    await s.delete("l")
    assert await s.lrange("l") == []
    assert await s.lrange("nunca") == []
