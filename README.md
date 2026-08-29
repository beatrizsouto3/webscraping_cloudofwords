# Webscraping da Wikipédia
### *Atividade Acadêmica — Fundamentos e Técnicas em Ciência de Dados*

O projeto foi desenvolvido como atividade prática para a disciplina **Fundamentos e Técnicas em Ciência de Dados**, ministrada pelo professor **Josenalde Oliveira**, com o objetivo de testar as soluções de Requests + BeautifulSoup e Scrapy (integrado ao Streamlit com Crochet) para tecnica de webscraping.

## Como executar

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

- pra executar os testes:

```bash
python -m unittest -v test_app.py
```

Recomendo que utilize os cinco termos que já aparecem no formulário e depois teste um título inexistente para testar o tratamento do erro 404.

## Vídeo da ativiade
- Vídeo gravado para demonstrar a utilização

> https://youtu.be/ERfLEkZtztY