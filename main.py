"""
Regras de emparceiramento VTES.

 * R1 No pair of players repeat their predator-prey relationship. This is mandatory.
 * R2 No pair of players share a table through all three rounds, when possible.
 * R3 Available VPs are equitably distributed.
 * R4 No pair of players share a table more often than necessary.
 * R5 A player doesn't sit in the fifth seat more than once.
 * R6 No pair of players repeat the same relative position[*], when possible.
 * R7 A player doesn't play in the same seat position, if possible.
 * R8 Starting transfers are equitably distributed.
 * R9 No pair of players repeat the same relative position group[^], when possible.
"""

from __future__ import annotations

import collections
import copy
import itertools
import random
from dataclasses import dataclass, field
from typing import Any

MAX_SCORE = 1000
PENALTY_R1 = 500
PENALTY_R2 = 250
PENALTY_R3 = 150  # Penalidade para uma mesa ter 4 jogadores
PENALTY_R3_INDIV = 75  # Penalidade para um jogador individual participar de mesas nao-5VPs
PENALTY_R4 = 40
PENALTY_R5_R9 = 50
PENALTY_R7 = 20

Mesa = list[str]
Rodada = list[Mesa]


def obter_presa(jogador: str, mesa: Mesa) -> str:
    posicao = mesa.index(jogador)
    numero_jogadores = len(mesa)
    if numero_jogadores < 2:
        return jogador
    if posicao == numero_jogadores - 1:
        return mesa[0]
    return mesa[posicao + 1]


def calcular_tamanhos_mesas(num_jogadores: int) -> list[int]:
    if num_jogadores < 0:
        raise ValueError("num_jogadores deve ser >= 0")
    if num_jogadores == 0:
        return []
    if num_jogadores < 4:
        return [num_jogadores]
    num_mesas = (num_jogadores + 4) // 5  # ceil(num_jogadores/5)
    base = num_jogadores // num_mesas
    resto = num_jogadores % num_mesas
    # distribui tamanhos o mais proximo possivel (4s e 5s quando possivel)
    tamanhos = [base] * num_mesas
    for i in range(resto):
        tamanhos[i] += 1
    # garante minimo 4 quando ha mais de uma mesa (evita mesas 3/2 por divisao estranha)
    tamanhos.sort()
    i = 0
    j = len(tamanhos) - 1
    while i < j and tamanhos[i] < 4:
        delta = min(4 - tamanhos[i], tamanhos[j] - 4)
        if delta <= 0:
            j -= 1
            continue
        tamanhos[i] += delta
        tamanhos[j] -= delta
        if tamanhos[j] <= 4:
            j -= 1
        if tamanhos[i] >= 4:
            i += 1
    tamanhos.sort(reverse=True)
    return tamanhos


def refazer_mesas(lista_jogadores: list[str], tamanhos_mesas: list[int]) -> Rodada:
    index = 0
    mesas: Rodada = []
    for tamanho in tamanhos_mesas:
        mesas.append(lista_jogadores[index:index + tamanho])
        index += tamanho
    return mesas


def pares_da_mesa(mesa: Mesa) -> list[tuple[str, str]]:
    return [tuple(sorted(par)) for par in itertools.combinations(mesa, 2)]


@dataclass
class Cromossomo:
    contexto: "ContextoProblema"
    cromossomo: Rodada
    aptidao: int | None = None

    def avaliar(self) -> int:
        self.aptidao = self.contexto.fitness_function(self.cromossomo)
        return self.aptidao

    def __lt__(self, outro: "Cromossomo") -> bool:
        return (self.aptidao or 0) < (outro.aptidao or 0)

    def __eq__(self, outro: object) -> bool:
        if not isinstance(outro, Cromossomo):
            return NotImplemented
        return self.aptidao == outro.aptidao

    def __repr__(self) -> str:
        return f"<Cromossomo aptidao={self.aptidao} mesas={self.cromossomo}>"


class ContextoProblema:
    def __init__(self, jogadores: list[str], seed: int | None = None) -> None:
        self.jogadores = list(jogadores)
        self.populacao: list[Cromossomo] = []
        self.historico_torneio: dict[str, Any] = {}
        self.rng = random.Random(seed)
        self.fitness_function = self.calcular_aptidao

    @property
    def tamanho_populacao(self) -> int:
        return len(self.populacao)

    def selecionar(self) -> Cromossomo:
        # torneio binario
        a = self.rng.choice(self.populacao)
        b = self.rng.choice(self.populacao)
        return a if (a.aptidao or 0) >= (b.aptidao or 0) else b

    def avaliar(self) -> None:
        for ind in self.populacao:
            ind.avaliar()

    def encontrar_filho_mais_apto(self) -> Cromossomo:
        return max(self.populacao, key=lambda c: c.aptidao if c.aptidao is not None else -10**9)

    def criar_populacao_inicial(self, tamanho_populacao: int) -> None:
        tamanhos = calcular_tamanhos_mesas(len(self.jogadores))
        self.populacao = []
        for _ in range(tamanho_populacao):
            embaralhados = self.jogadores[:]
            self.rng.shuffle(embaralhados)
            mesas = refazer_mesas(embaralhados, tamanhos)
            self.populacao.append(Cromossomo(self, mesas))

    def inicializar_historico_posicoes_baixas(self) -> None:
        posicoes = {j: {"pos1_count": 0, "pos2_count": 0, "pos3_count": 0} for j in self.jogadores}
        for rodada in self.historico_torneio.get("historico_rodadas", []):
            for mesa in rodada:
                for i, jogador_id in enumerate(mesa):
                    posicao_atual = i + 1
                    if posicao_atual == 1:
                        posicoes[jogador_id]["pos1_count"] += 1
                    elif posicao_atual == 2:
                        posicoes[jogador_id]["pos2_count"] += 1
                    elif posicao_atual == 3:
                        posicoes[jogador_id]["pos3_count"] += 1
        self.historico_torneio["historico_posicoes_baixas"] = posicoes

    def inicializar_contagem_vezes_juntos(self) -> None:
        contagem: dict[tuple[str, str], int] = collections.defaultdict(int)
        for rodada in self.historico_torneio.get("historico_rodadas", []):
            for mesa in rodada:
                for par in pares_da_mesa(mesa):
                    contagem[par] += 1
        self.historico_torneio["pares_em_mesa_contagem"] = dict(contagem)

    def criar_historico_torneio(self, rodadas_anteriores: list[Rodada]) -> None:
        self.historico_torneio["jogadores"] = list(self.jogadores)
        self.historico_torneio["historico_rodadas"] = copy.deepcopy(rodadas_anteriores)
        contagem_mesas_nao_5vps_jogador = {jogador: 0 for jogador in self.jogadores}
        for rodada in self.historico_torneio.get("historico_rodadas", []):
            for mesa in rodada:
                if len(mesa) == 4:
                    for jogador in mesa:
                        if jogador in contagem_mesas_nao_5vps_jogador:
                            contagem_mesas_nao_5vps_jogador[jogador] += 1
        self.historico_torneio["mesas_nao_5vps_por_jogador"] = contagem_mesas_nao_5vps_jogador
        self.inicializar_historico_posicoes_baixas()
        self.inicializar_contagem_vezes_juntos()

    def crossover_baseado_em_mesa(self, pai1: Cromossomo, pai2: Cromossomo) -> tuple[Cromossomo, Cromossomo]:
        tamanhos_mesas_pai1 = [len(m) for m in pai1.cromossomo]
        tamanhos_mesas_pai2 = [len(m) for m in pai2.cromossomo]
        mesao1 = list(itertools.chain.from_iterable(pai1.cromossomo))
        mesao2 = list(itertools.chain.from_iterable(pai2.cromossomo))
        size = len(mesao1)
        if size < 2:
            c1 = Cromossomo(self, copy.deepcopy(pai1.cromossomo))
            c2 = Cromossomo(self, copy.deepcopy(pai2.cromossomo))
            c1.avaliar(); c2.avaliar()
            return c1, c2

        mesao_crianca1: list[str | None] = [None] * size
        mesao_crianca2: list[str | None] = [None] * size
        ponto_corte1, ponto_corte2 = sorted(self.rng.sample(range(size), 2))

        for i in range(ponto_corte1, ponto_corte2):
            mesao_crianca1[i] = mesao2[i]
            mesao_crianca2[i] = mesao1[i]

        mapeamento1 = {mesao2[i]: mesao1[i] for i in range(ponto_corte1, ponto_corte2)}
        mapeamento2 = {mesao1[i]: mesao2[i] for i in range(ponto_corte1, ponto_corte2)}

        def preencher(mesao_base: list[str], filho: list[str | None], mapeamento: dict[str, str]) -> None:
            segmento = set(filho[ponto_corte1:ponto_corte2])
            for i in range(size):
                if filho[i] is not None:
                    continue
                valor_corrente = mesao_base[i]
                # evita loop infinito em caso de ciclo degenerado
                visto: set[str] = set()
                while valor_corrente in segmento and valor_corrente not in visto:
                    visto.add(valor_corrente)
                    valor_corrente = mapeamento.get(valor_corrente, valor_corrente)
                if valor_corrente in segmento:
                    # fallback: pega primeiro valor nao usado
                    usados = {v for v in filho if v is not None}
                    for cand in mesao_base:
                        if cand not in usados:
                            valor_corrente = cand
                            break
                filho[i] = valor_corrente

        preencher(mesao1, mesao_crianca1, mapeamento1)
        preencher(mesao2, mesao_crianca2, mapeamento2)

        # sanity check: garante permutacao valida
        def validar_mesao(mesao: list[str | None], base: list[str]) -> list[str]:
            faltando = [x for x in base if x not in mesao]
            usados: set[str] = set()
            resultado: list[str] = []
            for v in mesao:
                if v is None or v in usados:
                    resultado.append(faltando.pop(0) if faltando else base[0])
                else:
                    resultado.append(v)
                    usados.add(v)
            # completa se algo ficou estranho
            if sorted(resultado) != sorted(base):
                resultado = base[:]
            return resultado

        m1 = validar_mesao(mesao_crianca1, mesao1)
        m2 = validar_mesao(mesao_crianca2, mesao2)

        crianca1 = Cromossomo(self, refazer_mesas(m1, tamanhos_mesas_pai1))
        crianca2 = Cromossomo(self, refazer_mesas(m2, tamanhos_mesas_pai2))
        crianca1.avaliar()
        crianca2.avaliar()
        return crianca1, crianca2

    def mutacao_troca_interna(self, cromossomo: Cromossomo, taxa_mutacao: float) -> Cromossomo:
        novo = [mesa[:] for mesa in cromossomo.cromossomo]
        if self.rng.random() < taxa_mutacao:
            mesas_candidatas = [m for m in novo if len(m) >= 2]
            if mesas_candidatas:
                mesa = self.rng.choice(mesas_candidatas)
                i, j = self.rng.sample(range(len(mesa)), 2)
                mesa[i], mesa[j] = mesa[j], mesa[i]
        filho = Cromossomo(self, novo)
        filho.avaliar()
        return filho

    def mutacao_troca_inter_mesas(self, cromossomo: Cromossomo, taxa_mutacao: float) -> Cromossomo:
        novo = [mesa[:] for mesa in cromossomo.cromossomo]
        if self.rng.random() < taxa_mutacao and len(novo) >= 2:
            idx1, idx2 = self.rng.sample(range(len(novo)), 2)
            mesa1, mesa2 = novo[idx1], novo[idx2]
            if mesa1 and mesa2:
                i1 = self.rng.randrange(len(mesa1))
                i2 = self.rng.randrange(len(mesa2))
                mesa1[i1], mesa2[i2] = mesa2[i2], mesa1[i1]
        filho = Cromossomo(self, novo)
        filho.avaliar()
        return filho

    def calcular_aptidao(self, emparceiramento_candidato: Rodada) -> int:
        score = MAX_SCORE
        score -= penalidade_r1(emparceiramento_candidato, self.historico_torneio)
        score -= penalidade_r2(emparceiramento_candidato, self.historico_torneio)
        score -= penalidade_r3(emparceiramento_candidato, self.historico_torneio)
        score -= penalidade_r4(emparceiramento_candidato, self.historico_torneio)
        score -= penalidade_r5(emparceiramento_candidato, self.historico_torneio)
        score -= penalidade_r7(emparceiramento_candidato, self.historico_torneio)
        score -= penalidade_r8(emparceiramento_candidato, self.historico_torneio)
        return score

def _historico_rodadas(historico_torneio: dict[str, Any]) -> list[Rodada]:
    return historico_torneio.get("historico_rodadas", [])


def penalidade_r1(emparceiramento_candidato: Rodada, historico_torneio: dict[str, Any]) -> int:
    # R1: Relacao Predador-Presa Repetida (Penalidade Rigida)
    score = 0
    relacoes_vistas: set[tuple[str, str]] = set()
    for rodada in _historico_rodadas(historico_torneio):
        for mesa in rodada:
            for jogador in mesa:
                relacoes_vistas.add((jogador, obter_presa(jogador, mesa)))
    for mesa in emparceiramento_candidato:
        for jogador in mesa:
            if (jogador, obter_presa(jogador, mesa)) in relacoes_vistas:
                score += PENALTY_R1
    return score


def penalidade_r2(emparceiramento_candidato: Rodada, historico_torneio: dict[str, Any]) -> int:
    # R2: Par de jogadores na mesma mesa repetidamente (desejavel evitar; forte)
    penalidade = 0
    pares_contagem = collections.Counter(historico_torneio.get("pares_em_mesa_contagem", {}))
    for mesa in emparceiramento_candidato:
        for par in pares_da_mesa(mesa):
            pares_contagem[par] += 1
    for _, contagem in pares_contagem.items():
        if contagem >= 3:
            penalidade += PENALTY_R2
    return penalidade


def penalidade_r3(emparceiramento_candidato: Rodada, historico_torneio: dict[str, Any]) -> int:
    # R3: VPs distribuidos equitativamente (mesas 4 e distribuicao entre jogadores)
    score = 0
    contagem_mesas_nao_5vps = copy.deepcopy(historico_torneio.get("mesas_nao_5vps_por_jogador", {}))
    mesas_4 = 0
    for mesa in emparceiramento_candidato:
        if len(mesa) == 4:
            mesas_4 += 1
            for jogador in mesa:
                contagem_mesas_nao_5vps[jogador] = contagem_mesas_nao_5vps.get(jogador, 0) + 1
    score += mesas_4 * PENALTY_R3
    for _, count in contagem_mesas_nao_5vps.items():
        if count > 1:
            score += PENALTY_R3_INDIV * (count - 1)
    return score


def penalidade_r4(emparceiramento_candidato: Rodada, historico_torneio: dict[str, Any]) -> int:
    # R4: Nao repetir pares mais do que necessario
    penalidade = 0
    pares_contagem = collections.Counter(historico_torneio.get("pares_em_mesa_contagem", {}))
    for mesa in emparceiramento_candidato:
        for par in pares_da_mesa(mesa):
            pares_contagem[par] += 1
    for _, contagem in pares_contagem.items():
        if contagem == 2:
            penalidade += PENALTY_R4
        elif contagem >= 3:
            penalidade += PENALTY_R4 * 3
    return penalidade


def penalidade_r5(emparceiramento_candidato: Rodada, historico_torneio: dict[str, Any]) -> int:
    # R5: Jogador nao senta na quinta posicao mais de uma vez
    score = 0
    contagem_posicao_5 = collections.Counter()
    for rodada in _historico_rodadas(historico_torneio):
        for mesa in rodada:
            if len(mesa) >= 5:
                contagem_posicao_5[mesa[4]] += 1
    for mesa in emparceiramento_candidato:
        if len(mesa) >= 5:
            contagem_posicao_5[mesa[4]] += 1
    for _, contagem in contagem_posicao_5.items():
        if contagem > 1:
            score += PENALTY_R5_R9 * (contagem - 1)
    return score


def penalidade_r7(emparceiramento_candidato: Rodada, historico_torneio: dict[str, Any]) -> int:
    # R7: Jogador nao joga na mesma posicao de assento, se possivel
    score = 0
    contagens: dict[str, dict[int, int]] = {j: {} for j in historico_torneio.get("jogadores", [])}
    for rodada in _historico_rodadas(historico_torneio):
        for mesa in rodada:
            for i, jogador in enumerate(mesa, start=1):
                contagens.setdefault(jogador, {})
                contagens[jogador][i] = contagens[jogador].get(i, 0) + 1
    for mesa in emparceiramento_candidato:
        for i, jogador in enumerate(mesa, start=1):
            contagens.setdefault(jogador, {})
            contagens[jogador][i] = contagens[jogador].get(i, 0) + 1
    for _, pos_counts in contagens.items():
        for _, count in pos_counts.items():
            if count > 1:
                score += PENALTY_R7 * (count - 1)
    return score


def penalidade_r8(emparceiramento_candidato: Rodada, historico_torneio: dict[str, Any]) -> int:
    # R8: Starting transfers distribuidas equitativamente (posicoes 1-3)
    score = 0
    posicoes = copy.deepcopy(historico_torneio.get("historico_posicoes_baixas", {}))
    for jogador in historico_torneio.get("jogadores", []):
        posicoes.setdefault(jogador, {"pos1_count": 0, "pos2_count": 0, "pos3_count": 0})
    for mesa in emparceiramento_candidato:
        for i, jogador_id in enumerate(mesa, start=1):
            registro = posicoes.setdefault(jogador_id, {"pos1_count": 0, "pos2_count": 0, "pos3_count": 0})
            if i == 1:
                registro["pos1_count"] += 1
            elif i == 2:
                registro["pos2_count"] += 1
            elif i == 3:
                registro["pos3_count"] += 1
    p1, p2, p3 = 10, 5, 1
    for _, counts in posicoes.items():
        if counts["pos1_count"] > 1:
            score += p1 * (counts["pos1_count"] - 1)
        if counts["pos2_count"] > 1:
            score += p2 * (counts["pos2_count"] - 1)
        if counts["pos3_count"] > 1:
            score += p3 * (counts["pos3_count"] - 1)
    return score

def algoritmo_genetico(
    jogadores: list[str],
    rodadas_anteriores: list[Rodada] | None = None,
    tamanho_populacao: int = 100,
    geracoes: int = 30,
    taxa_mutacao_interna: float = 0.3,
    taxa_mutacao_inter: float = 0.2,
    seed: int | None = None,
    verbose: bool = False,
) -> Cromossomo:
    contexto = ContextoProblema(jogadores, seed=seed)
    contexto.criar_populacao_inicial(tamanho_populacao)
    contexto.criar_historico_torneio(rodadas_anteriores or [])
    contexto.avaliar()

    melhor_global = copy.deepcopy(contexto.encontrar_filho_mais_apto())
    for geracao in range(geracoes):
        if verbose:
            print(f"Geracao {geracao}: melhor={melhor_global.aptidao}")
        nova_populacao: list[Cromossomo] = [copy.deepcopy(melhor_global)]  # elitismo
        while len(nova_populacao) < tamanho_populacao:
            pai = contexto.selecionar()
            mae = contexto.selecionar()
            filho1, filho2 = contexto.crossover_baseado_em_mesa(pai, mae)
            filho1 = contexto.mutacao_troca_interna(filho1, taxa_mutacao_interna)
            filho1 = contexto.mutacao_troca_inter_mesas(filho1, taxa_mutacao_inter)
            filho2 = contexto.mutacao_troca_interna(filho2, taxa_mutacao_interna)
            filho2 = contexto.mutacao_troca_inter_mesas(filho2, taxa_mutacao_inter)
            nova_populacao.append(filho1)
            if len(nova_populacao) < tamanho_populacao:
                nova_populacao.append(filho2)
        contexto.populacao = nova_populacao
        contexto.avaliar()
        melhor_geracao = contexto.encontrar_filho_mais_apto()
        if (melhor_geracao.aptidao or 0) > (melhor_global.aptidao or 0):
            melhor_global = copy.deepcopy(melhor_geracao)

    if verbose:
        print(f"Resultado final: {melhor_global}")
        print("penalidade_r1:", penalidade_r1(melhor_global.cromossomo, contexto.historico_torneio))
        print("penalidade_r2:", penalidade_r2(melhor_global.cromossomo, contexto.historico_torneio))
        print("penalidade_r3:", penalidade_r3(melhor_global.cromossomo, contexto.historico_torneio))
        print("penalidade_r4:", penalidade_r4(melhor_global.cromossomo, contexto.historico_torneio))
        print("penalidade_r5:", penalidade_r5(melhor_global.cromossomo, contexto.historico_torneio))
        print("penalidade_r7:", penalidade_r7(melhor_global.cromossomo, contexto.historico_torneio))
        print("penalidade_r8:", penalidade_r8(melhor_global.cromossomo, contexto.historico_torneio))
    return melhor_global


def _demo() -> None:
    mesa1 = ["Thyago", "Max", "Joao", "Lucas", "Igor"]
    mesa2 = ["David", "Ximas", "Airlan", "Iago", "Samuel"]
    rodada1 = [mesa1, mesa2]
    jogadores = mesa1 + mesa2
    resultado = algoritmo_genetico(jogadores, [rodada1], geracoes=20, seed=42, verbose=True)
    print(resultado)


if __name__ == "__main__":
    _demo()

def gerar_rodada(
    jogadores: list[str],
    rodadas_anteriores: list[Rodada] | None = None,
    **kwargs: Any,
) -> Rodada:
    """Gera uma rodada considerando o historico de rodadas anteriores."""
    resultado = algoritmo_genetico(jogadores, rodadas_anteriores=rodadas_anteriores, **kwargs)
    return resultado.cromossomo


def gerar_emparceiramentos_torneio(
    jogadores: list[str],
    numero_rodadas: int = 3,
    rodadas_anteriores: list[Rodada] | None = None,
    seed: int | None = None,
    **kwargs: Any,
) -> list[Rodada]:
    """Gera emparceiramentos sequenciais para um torneio de 2 ou 3 rodadas.

    Cada rodada gerada e adicionada ao historico usado pela proxima.
    """
    if numero_rodadas not in (2, 3):
        raise ValueError("numero_rodadas deve ser 2 ou 3")
    historico = copy.deepcopy(rodadas_anteriores or [])
    rodadas: list[Rodada] = []
    for i in range(numero_rodadas):
        rodada_seed = None if seed is None else seed + i
        rodada = gerar_rodada(jogadores, historico, seed=rodada_seed, **kwargs)
        rodadas.append(rodada)
        historico.append(copy.deepcopy(rodada))
    return rodadas
