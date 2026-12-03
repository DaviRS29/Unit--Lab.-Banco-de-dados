# Protocolo de rastreamento

Objetivo: medir o tempo para rastrear cada um dos 10 erros **sem** e **com** o registro de metadados,
como pede o Tema 12. O rastreamento é feito pelo próprio autor.

## As duas condições

| Condição | Usuário no banco | O que pode usar |
|---|---|---|
| Sem registro | `rastreador_n0` (senha `nivel0`) | esquema `nivel0` (dados finais e relatórios), a pasta `dados\entrada`, `config\execucoes.json`, o código em `etl\` e o navegador para testar a API |
| Com registro | `rastreador_n2` (senha `nivel2`) | tudo acima, mais `etl_fonte`, `etl_execucao`, `etl_rejeicao`, `etl_qualidade_coluna`, `alertas`, o `id_execucao` de cada linha, as funções abaixo e a pasta `dados\bruto` |

Funções do registro completo:
- `origem_clima_mes(ano, mes)` e `origem_selic_mes(ano, mes)`: de qual execução vieram as linhas de um mês.
- `rejeicoes_por_periodo('2021-03-01', '2021-06-30')`: o que foi descartado ou anulado num intervalo.

Em nenhuma das condições use a pasta `experimento\segredo\`.

*Opcional:* uma rodada intermediária com `rastreador_n1` (só `etl_fonte` e `etl_execucao`), feita entre
as duas, mostra qual parte do registro ajuda mais.

## Ordem

1. **Rodada 1, sem registro:** os 10 sintomas de `sintomas.md`, de S01 a S10.
2. **Rodada 2, com registro:** os mesmos 10 sintomas, de novo de S01 a S10.

A rodada sem registro vem primeiro de propósito. Na segunda rodada você já conhece os casos, e esse
efeito de aprendizado reduz os tempos **com** registro. Ou seja, a comparação fica a favor do "sem",
e qualquer ganho do registro que aparecer é conservador. Se possível, faça as duas rodadas em dias
diferentes.

## Para cada sintoma

1. Leia o sintoma e anote a hora de início (com segundos).
2. Investigue como quiser, dentro do que a condição permite.
3. Pare quando souber dizer, em uma frase, a execução (E01 a E10) e a causa.
4. Anote a hora de fim, quantas consultas SQL ou arquivos abriu e a dificuldade de 1 a 5.
5. Limite de 15 minutos. Ao estourar, anote 900 segundos e "não encontrado".
6. Na rodada sem registro, não reaproveite conclusões de um sintoma em outro: investigue cada um do zero.

Uma linha por sintoma em `ficha_rastreamento.csv`. Depois das duas rodadas, compare as respostas com
`segredo\gabarito_erros.csv` e preencha `acertou_execucao` e `acertou_causa`.

## Antes de começar

```
docker start lab
python -m experimento.segredo.injetar_erros
python rodar_experimento.py
```
Não rode `rodar_experimento.py` nem `medir_custo` entre as duas rodadas: eles recriam o banco.

Para entrar no banco em cada condição:
```
docker exec -it lab psql -U rastreador_n0 lab_metadados
docker exec -it lab psql -U rastreador_n2 lab_metadados
```

## Ameaça à validade (para o artigo)

O rastreador é o autor e conhecia os erros, porque os inseriu. Isso tende a reduzir os tempos das
duas condições e limita a generalização para alguém que não conhece o pipeline.
