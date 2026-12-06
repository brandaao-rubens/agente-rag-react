# agente-rag-react

[![CI](https://github.com/brandaao-rubens/agente-rag-react/actions/workflows/ci.yml/badge.svg)](https://github.com/brandaao-rubens/agente-rag-react/actions/workflows/ci.yml)

Agente de IA que responde dúvidas de estudantes da **UFG** sobre o regulamento da graduação e o calendário acadêmico. Ele combina **RAG** sobre PDFs oficiais da universidade com uma **API externa de feriados nacionais**. Cada resposta traz a fonte: o documento e a página.

> **Avaliação: 15/15 perguntas certas em 3 execuções seguidas (45/45)**, contando fatos, fonte e ferramenta ao mesmo tempo. Veja [Avaliação](#avaliação).

Exemplo de pergunta que precisa das duas ferramentas (resposta encurtada):

```
$ curl -X POST localhost:8000/perguntar -H "Content-Type: application/json" \
       -d '{"pergunta": "Quais feriados nacionais caem durante o semestre 2026/2?"}'
```
```json
{
  "resposta": "O semestre 2026/2 da graduação ocorre de 10/08/2026 a 12/12/2026 [Calendário 2026, p. 4]. Os feriados nacionais que caem nesse período são (BrasilAPI): 07/09 Independência do Brasil, 12/10 Nossa Senhora Aparecida, 02/11 Finados, 15/11 Proclamação da República e 20/11 Dia da Consciência Negra.",
  "fontes": [
    {"documento": "Calendário 2026", "pagina": 4, "url": "https://files.cercomp.ufg.br/...", "trecho": "GRANDES DATAS ... 2026/2 10/08/2026 12/12/2026 101 dias letivos ..."}
  ],
  "ferramentas_usadas": ["buscar_documentos", "feriados_nacionais"]
}
```

## Arquitetura

```mermaid
flowchart LR
    U[Usuário] -->|POST /perguntar| API[FastAPI]
    API --> AG[Agente ReAct<br/>Gemini + create_agent]
    AG -->|buscar_documentos| RAG[(ChromaDB<br/>embeddings Gemini)]
    AG -->|feriados_nacionais| BR[BrasilAPI<br/>feriados]
    RAG -.trechos + página.-> AG
    BR -.datas + dia da semana.-> AG
    AG -->|resposta + fontes| API

    subgraph Ingestão
      PDF[PDFs da UFG] --> L[pypdf + limpeza] --> S[RecursiveCharacterTextSplitter] --> E[gemini-embedding-001] --> RAG
    end
```

O agente segue o padrão **ReAct** (raciocinar → agir → observar). A cada passo, o LLM decide se busca nos documentos, consulta os feriados ou já tem o que precisa para responder. Numa pergunta como *"quais feriados caem no semestre 2026/2?"*, ele primeiro busca as datas do semestre no calendário e depois pede à BrasilAPI os feriados desse intervalo.

## Documentos

PDFs públicos da UFG, em `data/pdfs/`. As URLs de origem estão em [`documentos.py`](src/agente_rag/documentos.py).

| Nome na citação | Documento | Páginas |
| --- | --- | --- |
| RGCG | Regulamento Geral dos Cursos de Graduação (Resolução CEPEC nº 1791/2022) | 40 |
| Calendário 2026 | Calendário Acadêmico e Escolar 2026 (Resolução CEPEC nº 1966/2025) | 20 |
| Alteração do Calendário 2026 | Suspensão das aulas para o 2º turno das eleições (Resolução CEPEC nº 2022/2026) | 3 |
| Calendário 2027 | Calendário Acadêmico e Escolar 2027 (Resolução CEPEC nº 2019/2026) | 18 |

## Tecnologias

Python · LangChain 1.x / LangGraph · Google Gemini (chat e embeddings) · ChromaDB · FastAPI · BrasilAPI · pytest · Docker · GitHub Actions

## Estrutura

```
src/agente_rag/
├── documentos.py   # catálogo dos PDFs (nome curto, título, URL)
├── rag.py          # leitura, limpeza, divisão em trechos, embeddings e busca
├── ferramentas.py  # buscar_documentos e feriados_nacionais
├── agente.py       # agente ReAct e extração das fontes
├── api.py          # FastAPI: POST /perguntar
└── config.py       # variáveis de ambiente
scripts/            # indexar.py e baixar_pdfs.py
eval/               # perguntas.json, avaliar.py e o último resultados.json
tests/              # testes sem chamadas externas (LLM, banco e API simulados)
```

## Como rodar

```bash
git clone https://github.com/brandaao-rubens/agente-rag-react.git
cd agente-rag-react
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env   # coloque sua GOOGLE_API_KEY (Google AI Studio)
```

### 1. Indexar os documentos

```bash
python scripts/indexar.py
```

Gera os embeddings dos 247 trechos e salva em `data/chroma/`. No plano gratuito do Gemini (cerca de 100 embeddings por minuto), leva uns 3 minutos; o script espera sozinho quando bate no limite.

### 2. Subir a API

```bash
uvicorn agente_rag.api:app --reload
```

Documentação interativa em http://localhost:8000/docs.

### Ou com Docker

```bash
docker compose up --build
```

Na primeira execução o contêiner indexa os documentos; o banco fica num volume e é reaproveitado depois.

### Testes

```bash
pytest
```

Os testes não chamam o Gemini, o ChromaDB nem a BrasilAPI: usam um LLM roteirizado, um buscador falso e um transporte HTTP simulado. Cobrem o laço ReAct completo, a extração de fontes, a API e os critérios da própria avaliação.

## Avaliação

Rode com `python eval/avaliar.py` (ou `--juiz` para incluir o LLM juiz). As 15 perguntas estão em [`eval/perguntas.json`](eval/perguntas.json), cada uma com a resposta esperada, os fatos-chave, as páginas aceitas como fonte e as ferramentas que o agente deve usar.

| Categoria | Perguntas | O que testa |
| --- | --- | --- |
| Regulamento | 4 | regras do RGCG: aprovação, trancamento, segunda chamada, exclusão |
| Calendário | 6 | datas de 2026 e 2027, dias letivos, eventos, a alteração de 2026 |
| Feriados | 1 | só a BrasilAPI |
| Combinadas | 3 | datas do calendário **+** feriados da BrasilAPI na mesma resposta |
| Fora do escopo | 1 | o agente deve dizer que não encontrou, sem inventar |

**Critério de acerto.** Uma resposta só conta se passar nos três ao mesmo tempo:

1. **Fatos:** traz os fatos-chave (datas, números). A checagem ignora acentos e maiúsculas, e um número só vale inteiro: "4" não casa com "24", e o número da página citada não conta como fato.
2. **Fonte:** cita ao menos uma das páginas esperadas, conferida pelos metadados devolvidos pela API.
3. **Ferramentas:** chamou as ferramentas esperadas. Nas perguntas combinadas, as duas.

O **LLM juiz** (Gemini comparando com a resposta esperada) sai numa nota à parte, porque varia entre execuções. Os critérios do script também têm testes (`tests/test_avaliacao.py`).

### Resultado (gemini-2.5-flash, temperatura padrão)

| Versão | Execução 1 | Execução 2 | Execução 3 | O que a avaliação revelou |
| --- | --- | --- | --- | --- |
| v1 | 15/15 | 15/15 | 14/15 | O modelo escreveu duas fontes num só colchete, `[Calendário 2026, p. 4; Alteração do Calendário 2026, p. 2]`, e o extrator de citações perdia as duas. A resposta estava certa, mas a API devolveria as fontes incompletas. |
| v2 | 15/15 | 14/15 | 14/15 | A pergunta 6 respondeu **101** dias letivos (calendário original) em vez de **100** (valor alterado). A alteração aparecia no limite do top 5 da busca e caía fora quando a consulta mudava um pouco. |
| **v3 (atual)** | **15/15** | **15/15** | **15/15** | Busca ciente de alterações (decisão 3). Juiz: 15/15. Mediana de 2,2 s por pergunta. |

As respostas completas da última execução estão em [`eval/resultados.json`](eval/resultados.json).

O mais útil da avaliação não foi o placar final, e sim as duas falhas que ela achou. Nenhuma das duas aparecia testando o agente à mão: só surgiram ao rodar as mesmas perguntas várias vezes.

## Decisões de projeto

**1. `create_agent` em vez de `create_react_agent`.** O `create_react_agent` do LangGraph foi marcado como obsoleto no LangGraph 1.0. O `create_agent` do LangChain 1.x é o sucessor oficial: roda o mesmo laço ReAct sobre o LangGraph e aceita middleware.

**2. As fontes vêm dos metadados, não do texto do LLM.** A ferramenta de busca devolve os trechos como *artifact* (`response_format="content_and_artifact"`), com documento e página. A API só devolve as fontes que o modelo citou **e** que a busca de fato trouxe. Se o modelo inventar `[RGCG, p. 99]`, a citação é descartada.

**3. A busca sabe quando um documento foi alterado.** O catálogo registra que o *Calendário 2026* foi alterado pela *Resolução 2022/2026*. Quando a busca traz um trecho do original, ela também busca no documento que o altera e avisa o agente que, onde os dois divergem, vale a alteração. Essa decisão veio da avaliação (veja abaixo).

**4. Um trecho nunca cruza páginas, e cada um leva o título do documento.** A divisão é feita página a página, então cada trecho tem uma única página de origem e a citação é exata. O cabeçalho com o título resolve outro problema: os calendários de 2026 e 2027 têm linhas quase iguais ("Início das aulas", "Feriado: Tiradentes"), e sem o título a busca não sabe de qual ano é o trecho.

**5. Limpeza antes da divisão.** Os calendários têm um minicalendário por mês ("S T Q Q S S D" e linhas só de números) e rodapés do SEI repetidos em toda página. Isso é removido antes de gerar os embeddings.

**6. pypdf em vez de PyMuPDF.** Comparei os dois na página de "Grandes Datas". O pypdf mantém cada linha da tabela junta (`2026/2 10/08/2026 12/12/2026 101 dias letivos`), enquanto o PyMuPDF põe cada célula numa linha, separando a data do semestre a que ela pertence.

**7. A ferramenta de feriados faz as contas.** Ela calcula o dia da semana e filtra por intervalo de datas. O LLM só precisa passar `inicio` e `fim`, em vez de comparar datas sozinho, que é onde modelos costumam errar.

**8. Parâmetros.** Trechos de 1000 caracteres com sobreposição de 200, 5 trechos por busca (mais 2 da alteração, quando houver) e embeddings de 768 dimensões (`gemini-embedding-001`). Todos são configuráveis no `.env`.

## Limitações

- **As 15 perguntas foram escritas por mim, conhecendo os documentos**, e a correção da busca (decisão 3) foi feita depois de ver a pergunta 6 falhar. O conjunto mede se o agente funciona, mas não substitui um teste com perguntas reais de estudantes.
- **O modelo às vezes acrescenta conhecimento próprio.** Numa execução, ele citou a Lei nº 14.759/2023 ao falar do Dia da Consciência Negra. A informação está correta, mas não veio de nenhuma ferramenta. O prompt proíbe isso, mas não garante.
- **A BrasilAPI lista o Carnaval como feriado nacional**, embora a UFG (e a administração federal) o trate como ponto facultativo. A pergunta 14 testa justamente se o agente mostra essa diferença.
- **Tabelas complexas** viram texto corrido. Funciona para estes calendários, mas tabelas com células mescladas precisariam de um extrator de layout.
- **Sem memória entre perguntas**: cada chamada a `/perguntar` é independente.
- **Plano gratuito do Gemini**: tem limite de requisições por minuto. A indexação espera sozinha e a avaliação faz uma pausa entre as perguntas.

## Autor

Rubens Rocha Brandão · Engenharia da Computação, UFG
