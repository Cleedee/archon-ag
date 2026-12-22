import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from main import (
    Cromossomo,
    ContextoProblema,
    algoritmo_genetico,
    calcular_tamanhos_mesas,
    gerar_emparceiramentos_torneio,
    gerar_rodada,
    obter_presa,
    penalidade_r1,
    penalidade_r2,
    penalidade_r3,
    penalidade_r4,
    penalidade_r5,
    penalidade_r7,
    penalidade_r8,
    refazer_mesas,
)


class TestUtilidades(unittest.TestCase):
    def test_obter_presa_circular(self):
        mesa = ["A", "B", "C", "D", "E"]
        self.assertEqual(obter_presa("A", mesa), "B")
        self.assertEqual(obter_presa("E", mesa), "A")

    def test_obter_presa_mesa_quatro(self):
        mesa = ["A", "B", "C", "D"]
        self.assertEqual(obter_presa("D", mesa), "A")

    def test_calcular_tamanhos_mesas(self):
        self.assertEqual(calcular_tamanhos_mesas(10), [5, 5])
        self.assertEqual(calcular_tamanhos_mesas(9), [5, 4])
        self.assertEqual(sum(calcular_tamanhos_mesas(13)), 13)
        self.assertTrue(all(t in (4, 5) for t in calcular_tamanhos_mesas(13)))

    def test_refazer_mesas(self):
        jogadores = list("ABCDEFGHIJ")
        mesas = refazer_mesas(jogadores, [5, 5])
        self.assertEqual(mesas, [list("ABCDE"), list("FGHIJ")])


class TestPenalidades(unittest.TestCase):
    def setUp(self):
        self.mesa1 = ["A", "B", "C", "D", "E"]
        self.mesa2 = ["F", "G", "H", "I", "J"]
        self.rodada1 = [self.mesa1, self.mesa2]
        self.jogadores = self.mesa1 + self.mesa2
        self.ctx = ContextoProblema(self.jogadores, seed=0)
        self.ctx.criar_historico_torneio([self.rodada1])

    def test_r1_detecta_predador_presa_repetido(self):
        candidato = [self.mesa1[:], self.mesa2[:]]
        self.assertGreater(penalidade_r1(candidato, self.ctx.historico_torneio), 0)

    def test_r1_sem_repeticao(self):
        candidato = [list(reversed(self.mesa1)), list(reversed(self.mesa2))]
        self.assertEqual(penalidade_r1(candidato, self.ctx.historico_torneio), 0)

    def test_r2_penaliza_terceira_vez_juntos(self):
        rodada2 = [self.mesa1[:], self.mesa2[:]]
        self.ctx.criar_historico_torneio([self.rodada1, rodada2])
        candidato = [self.mesa1[:], self.mesa2[:]]
        self.assertGreater(penalidade_r2(candidato, self.ctx.historico_torneio), 0)

    def test_r3_penaliza_mesa_4_e_reincidencia(self):
        mesa4 = ["A", "B", "C", "D"]
        mesa5 = ["E", "F", "G", "H", "I"]
        jogadores = mesa4 + mesa5
        ctx = ContextoProblema(jogadores, seed=0)
        ctx.criar_historico_torneio([[mesa4[:], mesa5[:]]])
        candidato = [mesa4[:], mesa5[:]]
        self.assertGreater(penalidade_r3(candidato, ctx.historico_torneio), 0)

    def test_r3_sem_efeito_colateral(self):
        mesa4 = ["A", "B", "C", "D"]
        mesa5 = ["E", "F", "G", "H", "I"]
        jogadores = mesa4 + mesa5
        ctx = ContextoProblema(jogadores, seed=0)
        ctx.criar_historico_torneio([])
        candidato = [mesa4[:], mesa5[:]]
        antes = ctx.historico_torneio["mesas_nao_5vps_por_jogador"]["A"]
        penalidade_r3(candidato, ctx.historico_torneio)
        depois = ctx.historico_torneio["mesas_nao_5vps_por_jogador"]["A"]
        self.assertEqual(antes, depois)

    def test_r4_penaliza_par_repetido(self):
        candidato = [self.mesa1[:], self.mesa2[:]]
        self.assertGreater(penalidade_r4(candidato, self.ctx.historico_torneio), 0)

    def test_r5_penaliza_quinta_posicao_repetida(self):
        candidato = [["B", "C", "D", "A", "E"], ["G", "H", "I", "F", "J"]]
        self.assertGreater(penalidade_r5(candidato, self.ctx.historico_torneio), 0)

    def test_r7_penaliza_mesma_posicao(self):
        candidato = [self.mesa1[:], self.mesa2[:]]
        self.assertGreater(penalidade_r7(candidato, self.ctx.historico_torneio), 0)

    def test_r8_penaliza_posicoes_iniciais_repetidas(self):
        candidato = [self.mesa1[:], self.mesa2[:]]
        self.assertGreater(penalidade_r8(candidato, self.ctx.historico_torneio), 0)


class TestAlgoritmo(unittest.TestCase):
    def test_algoritmo_gera_rodada_valida(self):
        jogadores = [f"P{i}" for i in range(10)]
        rodada1 = [jogadores[:5], jogadores[5:]]
        resultado = algoritmo_genetico(jogadores, [rodada1], tamanho_populacao=30, geracoes=10, seed=1)
        mesas = resultado.cromossomo
        todos = [j for m in mesas for j in m]
        self.assertEqual(sorted(todos), sorted(jogadores))
        self.assertTrue(all(len(m) in (4, 5) for m in mesas))

    def test_algoritmo_sem_historico(self):
        jogadores = [f"P{i}" for i in range(10)]
        resultado = algoritmo_genetico(jogadores, [], tamanho_populacao=20, geracoes=5, seed=2)
        todos = [j for m in resultado.cromossomo for j in m]
        self.assertEqual(sorted(todos), sorted(jogadores))

    def test_crossover_preserva_jogadores(self):
        jogadores = [f"P{i}" for i in range(10)]
        ctx = ContextoProblema(jogadores, seed=3)
        ctx.criar_populacao_inicial(10)
        ctx.criar_historico_torneio([])
        ctx.avaliar()
        pai1, pai2 = ctx.populacao[0], ctx.populacao[1]
        f1, f2 = ctx.crossover_baseado_em_mesa(pai1, pai2)
        self.assertEqual(sorted(j for m in f1.cromossomo for j in m), sorted(jogadores))
        self.assertEqual(sorted(j for m in f2.cromossomo for j in m), sorted(jogadores))

    def test_gerar_rodada_considera_historico(self):
        jogadores = [f"P{i}" for i in range(10)]
        rodada1 = [jogadores[:5], jogadores[5:]]
        rodada2 = gerar_rodada(jogadores, [rodada1], tamanho_populacao=30, geracoes=10, seed=4)
        todos = [j for m in rodada2 for j in m]
        self.assertEqual(sorted(todos), sorted(jogadores))
        # nao deve repetir predador-presa da rodada 1 (o otimizador consegue evitar aqui)
        self.assertEqual(penalidade_r1(rodada2, {"historico_rodadas": [rodada1]}), 0)

    def test_gerar_emparceiramentos_2_rodadas(self):
        jogadores = [f"P{i}" for i in range(10)]
        rodadas = gerar_emparceiramentos_torneio(jogadores, numero_rodadas=2, tamanho_populacao=30, geracoes=10, seed=10)
        self.assertEqual(len(rodadas), 2)
        for rodada in rodadas:
            self.assertEqual(sorted(j for m in rodada for j in m), sorted(jogadores))

    def test_gerar_emparceiramentos_3_rodadas_usa_historico(self):
        jogadores = [f"P{i}" for i in range(10)]
        rodada1 = [jogadores[:5], jogadores[5:]]
        rodadas = gerar_emparceiramentos_torneio(
            jogadores, numero_rodadas=2, rodadas_anteriores=[rodada1], tamanho_populacao=30, geracoes=10, seed=20
        )
        self.assertEqual(len(rodadas), 2)
        # rodada 2 (primeira gerada) deve considerar rodada1
        ctx = ContextoProblema(jogadores, seed=0)
        ctx.criar_historico_torneio([rodada1])
        self.assertEqual(penalidade_r1(rodadas[0], ctx.historico_torneio), 0)
        # rodada 3 (segunda gerada) deve considerar rodada1 + rodada2
        ctx2 = ContextoProblema(jogadores, seed=0)
        ctx2.criar_historico_torneio([rodada1, rodadas[0]])
        self.assertEqual(penalidade_r1(rodadas[1], ctx2.historico_torneio), 0)

    def test_numero_rodadas_invalido(self):
        jogadores = [f"P{i}" for i in range(10)]
        with self.assertRaises(ValueError):
            gerar_emparceiramentos_torneio(jogadores, numero_rodadas=1)


if __name__ == "__main__":
    unittest.main()
