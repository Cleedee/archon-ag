"""
Existe uma série de regras que deve se seguir pra calcular as posições de mesa.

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

import collections
import random
import functools
import itertools
import copy

from prettytable import PrettyTable

MAX_SCORE = 1000
PENALTY_R1 = 500
PENALTY_R2 = 250
PENALTY_R3 = 150 # Penalidade para uma mesa ter 4 jogadores
PENALTY_R3_INDIV = 75 # Penalidade para um jogador individual participar de mesas não-5VPs
PENALTY_R4 = 100
PENALTY_R5_R9 = 50

class Cromossomo:
    def __init__(self, contexto, cromossomo) -> None:
        self.cromossomo = cromossomo
        self.contexto = contexto
        self.aptidao = None
    
    def avaliar(self):
        self.aptidao = self.contexto.fitness_function(self.cromossomo)

    def __lt__(self, outro):
        return self.aptidao < outro.aptidao

    def __eq__(self, outro, /) -> bool:
        return self.aptidao == outro.aptidao

    def __repr__(self) -> str:
        return f'<Cromossomo aptidao: {self.aptidao} mesas: {self.cromossomo}>'


mesa1 = [
    "Thyago",
    "Max",
    "João",
    "Lucas",
    "Igor"
]

mesa2 = [
    "David",
    "Ximas",
    "Airlan",
    "Iago",
    "Samuel"
]

rodada1 = [mesa1, mesa2 ]

jogadores = mesa1 + mesa2

def refazer_mesas(lista_jogadores, tamanhos_mesas):
    index = 0
    slices = []
    for i in tamanhos_mesas:
        slices.append((index, index + i))
        index += i
    return [lista_jogadores[x:y] for x,y in slices]

def obter_presa(jogador, mesa):
    posicao = mesa.index(jogador)
    numero_jogadores = len(mesa)
    if posicao == 3 and numero_jogadores == 4:
        return mesa[0]
    if posicao == 4 and numero_jogadores == 5:
        return mesa[0]
    return mesa[posicao + 1]

class ContextoProblema():

    def __init__(self, jogadores) -> None:
        self.jogadores = jogadores
        self.populacao = []
        self.historico_torneio = collections.defaultdict(dict)
        self.fitness_function = functools.partial(
            calcular_aptidao,
            historico_torneio=self.historico_torneio
        )

    @property
    def tamanho_populacao(self):
        return len(self.populacao)

    def selecionar(self):
        individuo_1 = self.populacao[random.randint(0, self.tamanho_populacao - 1)]
        individuo_2 = self.populacao[random.randint(0, self.tamanho_populacao - 1)]
        return individuo_1 if individuo_1 > individuo_2 else individuo_2

    def avaliar(self):
        for ind in self.populacao:
            ind.avaliar()

    def encontrar_filho_mais_apto(self) -> Cromossomo:
        candidatos = sorted(self.populacao)
        return max(candidatos)

    def criar_populacao_inicial(self, tamanho_populacao):
        total = len(self.jogadores)
        num_mesas = round(total / 5)
        self.populacao = []
        for _ in range(tamanho_populacao):
            random.shuffle(self.jogadores)
            mesas = []
            for _ in range(num_mesas):
                mesas.append([])
            num_mesa = 0
            for j in self.jogadores:
                mesas[num_mesa].append(j)
                num_mesa += 1
                if num_mesa + 1 > num_mesas:
                    num_mesa = 0
            self.populacao.append(Cromossomo(self, mesas))

    def inicializar_historico_posicoes_baixas(self):
        posicoes_baixa_transferencia_contagem = collections.defaultdict(dict)
        jogadores = self.historico_torneio.get('jogadores',[])
        for jogador_id in jogadores: # Assumindo num_total_jogadores definido
            posicoes_baixa_transferencia_contagem[jogador_id] = {'pos1_count': 0, 'pos2_count': 0, 'pos3_count': 0}
        # Adiciona as posições das rodadas anteriores ao histórico (se houver)
        for rodada_passada in self.historico_torneio.get('historico_rodadas', []):
            for mesa in rodada_passada:
                for i, jogador_id in enumerate(mesa):
                    posicao_atual = i + 1 # Posição 1 a 5
                    if posicao_atual == 1:
                        posicoes_baixa_transferencia_contagem[jogador_id]['pos1_count'] += 1
                    elif posicao_atual == 2:
                        posicoes_baixa_transferencia_contagem[jogador_id]['pos2_count'] += 1
                    elif posicao_atual == 3:
                        posicoes_baixa_transferencia_contagem[jogador_id]['pos3_count'] += 1
        self.historico_torneio['historico_posicoes_baixas'] = posicoes_baixa_transferencia_contagem

    def inicializar_contagem_vezes_juntos(self):
        contagem_mesas_juntos = collections.defaultdict(int)
        for rodada in self.historico_torneio['historico_rodadas']:
            for mesa in rodada:
                todos_pares = list(itertools.combinations(mesa, 2))
                for par in todos_pares:
                    par = (min(par), max(par))
                    contagem_mesas_juntos[par] += 1
        self.historico_torneio['pares_em_mesa_contagem'] = contagem_mesas_juntos

    def criar_historico_torneio(self, rodadas_anteriores):
        self.historico_torneio['jogadores'] = self.jogadores
        self.historico_torneio['historico_rodadas'] = rodadas_anteriores
        self.historico_torneio['mesas_nao_5vps_por_jogador'] = {
            jogador: 0
            for jogador in jogadores
        }
        contagem_mesas_nao_5vps_jogador = self.historico_torneio.get('mesas_nao_5vps_por_jogador', {})
        for rodada in self.historico_torneio.get('historico_rodadas',[]):
            for mesa in rodada:
                if len(mesa) == 4:
                    for jogador in mesa:
                        contagem_mesas_nao_5vps_jogador[jogador] += 1
        self.historico_torneio['mesas_nao_5vps_por_jogador'] = contagem_mesas_nao_5vps_jogador
        self.inicializar_historico_posicoes_baixas()
        self.inicializar_contagem_vezes_juntos()

    # o cromossomo é uma rodada (lista de mesas)
    def crossover_baseado_em_mesa(self, pai1, pai2):
        # https://www.baeldung.com/cs/ga-pmx-operator
        tamanhos_mesas_pai1 = list(map(len, pai1.cromossomo))
        tamanhos_mesas_pai2 = list(map(len, pai2.cromossomo))
        mesao1 = list(itertools.chain.from_iterable(pai1.cromossomo))
        mesao2 = list(itertools.chain.from_iterable(pai2.cromossomo))
        size = len(mesao1)
        mesao_crianca1 = [None] * size
        mesao_crianca2 = [None] * size
        ponto_corte1, ponto_corte2 = sorted(random.sample(range(size), 2))

        if ponto_corte1 > ponto_corte2:
            ponto_corte1, ponto_corte2 = ponto_corte2, ponto_corte1

        # Copia os segmentos centrais
        for i in range(ponto_corte1, ponto_corte2):
            mesao_crianca1[i] = mesao2[i]
            mesao_crianca2[i] = mesao1[i]

        # Cria os mapas do mapeamento
        # key: valor do segmento original, value: valor do segmento do outro pai
        mapeamento1 = {mesao2[i]: mesao1[i] for i in range(ponto_corte1, ponto_corte2)}
        mapeamento2 = {mesao1[i]: mesao2[i] for i in range(ponto_corte1, ponto_corte2)}
        
        # preenche as posições restantes para crianca1
        for i in range(size):
            if i < ponto_corte1 or i >= ponto_corte2:
                valor_corrente = mesao1[i]
                # siga a cadeia de mapeamento até encontrar um valor que NÃO esteja no segmento copiado do outro pai
                while valor_corrente in mesao_crianca1[ponto_corte1:ponto_corte2]:
                    valor_corrente = mapeamento1[valor_corrente]
                mesao_crianca1[i] = valor_corrente

        # Preenche as posições restantes para child2
        for i in range(size):
            if i < ponto_corte1 or i >= ponto_corte2:
                valor_corrente = mesao2[i]
                while valor_corrente in mesao_crianca2[ponto_corte1:ponto_corte2]:
                    valor_corrente = mapeamento2[valor_corrente]
                mesao_crianca2[i] = valor_corrente

            
        mesas_crianca_1 = refazer_mesas(mesao_crianca1, tamanhos_mesas_pai1)
        mesas_crianca_2 = refazer_mesas(mesao_crianca2, tamanhos_mesas_pai2)
        crianca1 = Cromossomo(self, mesas_crianca_1)
        crianca1.avaliar()
        crianca2 = Cromossomo(self, mesas_crianca_2)
        crianca2.avaliar()
        return crianca1, crianca2


    # o cromossomo é uma rodada (lista de mesas)
    def mutacao_troca_interna(self, cromossomo, taxa_mutacao):
        novo_cromossomo = [mesa[:] for mesa in cromossomo.cromossomo] # cria uma cópia
        if random.uniform(0, 1) >= taxa_mutacao:
            filho = Cromossomo(self, novo_cromossomo)
            filho.avaliar()
            return filho
        # escolhe aleatoriamente uma mesa
        idx_mesa = random.randrange(len(novo_cromossomo))
        mesa_selecionada = novo_cromossomo[idx_mesa]
        # se a mesa tiver pelo menos 2 jogadores, troca dois aleatoriamente
        if len(mesa_selecionada) >= 2:
            pos1, pos2 = random.sample(range(len(mesa_selecionada)), 2)
            mesa_selecionada[pos1], mesa_selecionada[pos2] = mesa_selecionada[pos2], mesa_selecionada[pos1]
        filho = Cromossomo(self, novo_cromossomo)
        filho.avaliar()
        return filho

# o cromossomo é uma rodada (lista de mesas)
def mutacao_troca_inter_mesas(cromossomo):
    novo_cromossomo = [mesa[:] for mesa in cromossomo] # cria cópia
    # Garante que há pelo menos duas mesas
    if len(novo_cromossomo) < 2:
        return novo_cromossomo
    # escolhe duas mesas diferentes aleatoriamente
    idx_mesa1, idx_mesa2 = random.sample(range(len(novo_cromossomo)), 2)
    mesa1 = novo_cromossomo[idx_mesa1]
    mesa2 = novo_cromossomo[idx_mesa2]
    # Se ambas as mesas tiverem jogadores, troca um jogador de cada
    if mesa1 and mesa2:
        idx_jogador1 = random.randrange(len(mesa1))
        idx_jogador2 = random.randrange(len(mesa2))
        jogador1 = mesa1[idx_jogador1]
        jogador2 = mesa2[idx_jogador2]
        mesa1[idx_jogador1] = jogador2
        mesa2[idx_jogador2] = jogador1
    return novo_cromossomo

def pmx(pai1, pai2):
    # https://www.baeldung.com/cs/ga-pmx-operator
    if random.uniform(0, 1) >= 0.5:
        return pai1, pai2
    tamanhos_mesas = list(map(len, pai1))
    pai1 = list(itertools.chain.from_iterable(pai1))
    pai2 = list(itertools.chain.from_iterable(pai2))
    size = len(pai1)
    cut1, cut2 = sorted(random.sample(range(size+1), 2))
    offspring1 = [0] * len(pai1)
    offspring2 = [0] * len(pai1)
    # Copy the middle section from `parent1`
    offspring1[cut1:cut2] = pai1[cut1:cut2]
    offspring2[cut1:cut2] = pai2[cut1:cut2]

    # Copy the rest from `parent2`, resolving conflicts
    for i in (*range(0,cut1), *range(cut2,len(pai1))):
        candidate = pai2[i]
        while candidate in pai1[cut1:cut2]:  # handle successive mappings
            candidate = pai2[pai1.index(candidate)]
        offspring1[i] = candidate
        
    # Copy the rest from `parent2`, resolving conflicts
    for i in (*range(0,cut1), *range(cut2,len(pai1))):
        candidate = pai1[i]
        while candidate in pai2[cut1:cut2]:  # handle successive mappings
            candidate = pai1[pai2.index(candidate)]
        offspring2[i] = candidate
    
    offspring1 = refazer_mesas(offspring1, tamanhos_mesas)
    offspring2 = refazer_mesas(offspring2, tamanhos_mesas)
    return offspring1, offspring2


def penalidade_r1(emparceiramento_candidato, historico_torneio):
    # R1: Relação Predador-Presa Repetida (Penalidade Rígida)
    score = 0
    relacoes_predador_presa_vistas = set()
    historico_rodadas = historico_torneio['historico_rodadas']

    for rodada in historico_rodadas:
        for mesa in rodada:
            for jogador in mesa:
                par_relacao = (jogador, obter_presa(jogador, mesa))
                relacoes_predador_presa_vistas.add(par_relacao)
    for mesa in emparceiramento_candidato:
        for jogador in mesa:
            par_relacao = (jogador, obter_presa(jogador, mesa))
            if par_relacao in relacoes_predador_presa_vistas:
                score += PENALTY_R1
    return score

def penalidade_r2(emparceiramento_candidato, historico_torneio):
    # R2: Par de jogadores na mesma mesa em todas as 3 rodadas
    penalidade = 0
    pares_em_mesa_contagem_global = historico_torneio.get('pares_em_mesa_contagem', {})
    pares_contagem_temp = pares_em_mesa_contagem_global.copy()
    for mesa in emparceiramento_candidato:
        todos_pares = list(itertools.combinations(mesa,2))
        for par in todos_pares:
            par = (min(par), max(par))
            pares_contagem_temp[par] += 1
    for par, contagem in pares_contagem_temp.items():
        if contagem > 1:
            penalidade += PENALTY_R2
    # print('Penalidade R2 (contagem):', pares_contagem_temp)
    return penalidade

def penalidade_r3(emparceiramento_candidato, historico_torneio):
    # R3: VPs distribuídos equitativamente
    # Contadores para esta rodada
    score = 0
    mesas_4_jogadores_na_rodada = 0

    # Dicionário para acompanhar quantas mesas não-5VPs cada jogador participou ao longo do torneio
    # {jogador_id: contagem_mesas_nao_5vps}
    contagem_mesas_nao_5vps_jogador = historico_torneio.get('mesas_nao_5vps_por_jogador', {})
    for mesa in emparceiramento_candidato:
        tamanho_mesa = len(mesa)
        if tamanho_mesa == 4:
            mesas_4_jogadores_na_rodada += 1
            # para cada jogador nesta mesa de 4 jogadores, incremente o contador
            for jogador in mesa:
                contagem_mesas_nao_5vps_jogador[jogador] += 1
    # Aplica penalidades para a quantidade de mesas não-5VPs na rodada atual
    score += mesas_4_jogadores_na_rodada * PENALTY_R3
    # Aplica penalidades para jogadores que participam demais de mesas não-5VPs
    for jogador, count in contagem_mesas_nao_5vps_jogador.items():
        if count > 0:
            score += count * PENALTY_R3_INDIV
    historico_torneio['mesas_nao_5vps_por_jogador'] = contagem_mesas_nao_5vps_jogador
    return score

def penalidade_r4(emparceiramento_candidato, historico_torneio):
    # R4 No pair of players share a table more often than necessary.
    penalidade = 0
    pares_em_mesa_contagem_global = historico_torneio.get('pares_em_mesa_contagem', {})
    # Criar uma cópia temporária para adicionar a rodada atual e calcular penalidade
    pares_contagem_temp = pares_em_mesa_contagem_global.copy()
    # Iterar sobre as mesas do emparceiramento CANDIDATO (rodada atual)
    for mesa in emparceiramento_candidato:
        for par in itertools.combinations(mesa, 2):
            par = (min(par), max(par))
            pares_contagem_temp[par] = pares_contagem_temp.get(par, 0) + 1
    # Penalidade para R4
    P4_Excesso_Uma_Vez = 40
    P4_Excesso_Duas_Vezes = 100
    for par, contagem in pares_contagem_temp.items():
        if contagem >= 3:
            penalidade += P4_Excesso_Duas_Vezes
        elif contagem == 2:
            penalidade += P4_Excesso_Uma_Vez
        else:
            pass
    return penalidade


def penalidade_r5(emparceiramento_candidato, historico_torneio):
    # R5: Jogador não senta na quinta posição mais de uma vez
    score = 0
    contagem_posicao_5 = collections.defaultdict(int)
    historico_rodadas = historico_torneio['historico_rodadas']
    rodadas = historico_rodadas[:]
    rodadas.append(emparceiramento_candidato)
    for rodada in rodadas:
        for mesa in rodada:
            if len(mesa) == 5:
                contagem_posicao_5[mesa[4]] += 1
    for _, contagem in contagem_posicao_5.items():
        if contagem > 1:
            score += PENALTY_R5_R9 * (contagem -1)
    return score

def penalidade_r8(emparceiramento_candidato, historico_torneio):
    score = 0
    posicoes_baixa_transferencia_contagem = copy.deepcopy(historico_torneio['historico_posicoes_baixas'])
     # Adiciona as posições do emparceiramento *candidato* (rodada atual)
    for mesa in emparceiramento_candidato:
        for i, jogador_id in enumerate(mesa):
            posicao_atual = i + 1 # Posição 1 a 5
            if posicao_atual == 1:
                posicoes_baixa_transferencia_contagem[jogador_id]['pos1_count'] += 1
            elif posicao_atual == 2:
                posicoes_baixa_transferencia_contagem[jogador_id]['pos2_count'] += 1
            elif posicao_atual == 3:
                posicoes_baixa_transferencia_contagem[jogador_id]['pos3_count'] += 1

    # Calcula a penalidade para R8
    P8_P1 = 10 # Peso para sentar múltiplas vezes na Posição 1
    P8_P2 = 5 # Peso para sentar múltiplas vezes na Posição 2
    P8_P3 = 1 # Peso para sentar múltiplas vezes na Posição 3

    for jogador_id, counts in posicoes_baixa_transferencia_contagem.items():
        if counts['pos1_count'] > 1:
            score += P8_P1 * (counts['pos1_count'] - 1)
        if counts['pos2_count'] > 1:
            score += P8_P2 * (counts['pos2_count'] - 1)
        if counts['pos3_count'] > 1:
            score += P8_P3 * (counts['pos3_count'] - 1)

    # --- Fim do cálculo R8 ---

    return score

def calcular_aptidao(emparceiramento_candidato, historico_torneio):
    score = MAX_SCORE
    historico_rodadas = copy.deepcopy(historico_torneio['historico_rodadas'])


    # R1: Relação Predador-Presa Repetida (Penalidade Rígida)
    score -= penalidade_r1(emparceiramento_candidato, historico_torneio)

    # R2: Par de jogadores na mesma mesa em todas as 3 rodadas
    score -= penalidade_r2(emparceiramento_candidato, historico_torneio)

    # R3: VPs distribuídos equitativamente
    score -= penalidade_r3(emparceiramento_candidato, historico_torneio)

    score -= penalidade_r4(emparceiramento_candidato, historico_torneio)

    # R5: Jogador não senta na quinta posição mais de uma vez
    score -= penalidade_r5(emparceiramento_candidato, historico_torneio)

    score -= penalidade_r8(emparceiramento_candidato, historico_torneio)

    return score


def algoritmo_genetico():
    # criação da população inicial
    # realizar primeira avaliação
    # enquanto t < t final repita
    #   1 - selecionar individuos
    #   2 - realizar cruzamentos
    #   3 - provocar mutações controladas
    #   4 - avaliar população
    # escolher melhor solução2
    contexto = ContextoProblema(jogadores)
    contexto.criar_populacao_inicial(100)
    print('Rodada inicial:', rodada1)
   
    contexto.criar_historico_torneio([rodada1])
    contexto.avaliar()

    for geracao in range(10):
        print(f'Resultado: [{geracao}] {contexto.encontrar_filho_mais_apto()}')
        #print('Geração:', geracao)
        nova_populacao = []
        while len(nova_populacao) < 100:
            pai = contexto.selecionar()
            mae = contexto.selecionar()
            filho1, filho2 = contexto.crossover_baseado_em_mesa(pai, mae)
            f1 = contexto.mutacao_troca_interna(filho1, 0.3)
            f2 = contexto.mutacao_troca_interna(filho2, 0.3)
            nova_populacao.append(f1)
            nova_populacao.append(f2)

        contexto.populacao = nova_populacao
        contexto.avaliar()
    resultado = contexto.encontrar_filho_mais_apto()
    print(f'Resultado: [Final] {resultado}')
    print(f'penalidade_r1:', penalidade_r1(resultado.cromossomo, contexto.historico_torneio))
    print(f'penalidade_r2:', penalidade_r2(resultado.cromossomo, contexto.historico_torneio))
    print(f'penalidade_r3:', penalidade_r3(resultado.cromossomo, contexto.historico_torneio))
    print(f'penalidade_r4:', penalidade_r4(resultado.cromossomo, contexto.historico_torneio))
    print(f'penalidade_r5:', penalidade_r5(resultado.cromossomo, contexto.historico_torneio))
    print(f'penalidade_r8:', penalidade_r8(resultado.cromossomo, contexto.historico_torneio))
    return 0

if __name__ == "__main__":
    algoritmo_genetico()
    #main()
    # mostrar_populacao_inicial()
