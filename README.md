# indicadores-br

[![Testar e publicar](https://github.com/JoseSoares01/indicadores-br/actions/workflows/publicar.yml/badge.svg)](https://github.com/JoseSoares01/indicadores-br/actions/workflows/publicar.yml)

Dólar, Selic, IPCA, desemprego e juro real num painel só, com dados do Banco Central atualizados nos dias úteis.

**[Abrir o painel](https://josesoares01.github.io/indicadores-br/)**

![Painel com os gráficos dos indicadores](docs/painel.jpg)

## O caminho do dado

1. **Coleta:** busca as séries na API do Banco Central e tenta de novo quando ela oscila.
2. **Banco:** grava em SQLite sem duplicar. Se o BC revisar um número antigo, o valor anterior fica registrado.
3. **Conferência:** procura valor absurdo, mês faltando e série que parou de atualizar.
4. **Publicação:** calcula o juro real e gera os arquivos do painel.

Se a conferência encontra algum problema, nada é publicado e o painel continua com a última versão boa. Melhor um dado de ontem do que um dado errado.

## Rodando na sua máquina

```bash
python -m indicadores
python -m http.server -d site 8000
```

Python 3.11 ou mais novo, sem instalar mais nada. A primeira execução baixa cerca de 10 anos de histórico. As próximas só buscam o que falta e releem os últimos 120 dias, para pegar revisões.

## Sobre o juro real

A conta comum é Selic menos inflação, mas ela dá um número maior do que o real. Aqui uso a fórmula de Fisher:

```
(1 + Selic) / (1 + IPCA de 12 meses) - 1
```

É o juro real olhando para trás. O número que costuma sair na imprensa usa a inflação esperada, então pode ser diferente.

## Incluir outra série

Procure o código no [SGS](https://www3.bcb.gov.br/sgspub/) e acrescente uma linha em [indicadores/series.py](indicadores/series.py), com os limites do que seria um valor plausível.

## Testes

```bash
python -m unittest
node --test tests/*.test.mjs
```

No GitHub Actions o banco é recriado a cada execução. Para acumular o histórico de revisões, rode sempre na mesma máquina.

Os dados são públicos, do Banco Central do Brasil. Este projeto não tem vínculo com ele.
