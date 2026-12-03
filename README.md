# Registro de metadados da extração — Tema 12

Projeto final do Laboratório de Banco de Dados (UNIT).
Autor: Davi Rocha dos Santos. Orientador: Sergio Roberto Santos Santana.

Modelo de metadados de extração em PostgreSQL, avaliado com 10 execuções sobre
dados da estação A409 do INMET (Aracaju) e da meta Selic do Banco Central,
com 10 erros inseridos.

| Pasta | Conteúdo |
|---|---|
| `codigo/` | pipeline em Python, esquema SQL, injeção de erros, scripts de análise (ver `codigo/README.md`) |
| `codigo/resultados/` | resultados do experimento (rastreamento, detecção e custo) |
| `base/` | CSV originais do INMET, estação A409, 2020 a out/2026 |
| `artigo/` | artigo no modelo SBC (`.tex` e `.pdf`) |

Resultados principais: tempo médio de rastreamento de 5,4 min sem registro e
1,5 min com registro; 10 de 10 erros detectados pelos alertas; custo de 21% no
tempo de carga e 7,6% no espaço.
