import re
import time
import unicodedata
from urllib.parse import quote

import crochet
import matplotlib
import nltk
import requests
import streamlit as st
from bs4 import BeautifulSoup
from nltk.corpus import stopwords
from scrapy import Request, Spider
from scrapy.crawler import CrawlerRunner
from wordcloud import WordCloud

matplotlib.use("Agg")
import matplotlib.pyplot as plt


WIKI_BASE = "https://pt.wikipedia.org/wiki/"
CABECALHOS = {
    "User-Agent": "WebscrapingAcademico/1.0 (trabalho acadêmico; contato: beatriz.souto.110@ufrn.edu.br)"
}
crochet.setup()  # Permite usar o reactor do Scrapy dentro do Streamlit.


def montar_url(termo):
    """Monta uma URL segura, inclusive com espaços e acentos."""
    titulo = termo.strip().replace(" ", "_")
    return WIKI_BASE + quote(titulo, safe="_()")


def montar_url_busca(termo):
    """URL de busca usada quando só há diferença de maiúsculas no título."""
    return WIKI_BASE + "Especial:Pesquisar/" + quote(termo.strip())


def extrair_paragrafos_html(html):
    """Extrai somente os parágrafos do conteúdo principal."""
    sopa = BeautifulSoup(html, "html.parser")
    conteudo = sopa.select_one("#mw-content-text")
    if conteudo is None:
        return ""
    return " ".join(p.get_text(" ", strip=True) for p in conteudo.select("p"))


def extrair_com_beautifulsoup(termos, feedback=None):
    textos, erros = {}, {}
    for numero, termo in enumerate(termos, start=1):
        if feedback:
            feedback(numero, termo)
        try:
            resposta = requests.get(montar_url(termo), headers=CABECALHOS, timeout=20)
            if resposta.status_code == 404:
                resposta = requests.get(montar_url_busca(termo), headers=CABECALHOS,
                                         timeout=20)
                # Quando não há resultado exato, a Wikipédia permanece na busca.
                if "Especial:Pesquisar" in resposta.url or "Special:Search" in resposta.url:
                    erros[termo] = "página não encontrada (erro 404)"
                    continue
            resposta.raise_for_status()
            texto = extrair_paragrafos_html(resposta.text)
            if texto:
                textos[termo] = texto
            else:
                erros[termo] = "a página não possui parágrafos"
        except requests.RequestException as erro:
            erros[termo] = f"falha de acesso: {erro}"
    return textos, erros


class WikipediaSpider(Spider):
    name = "wikipedia_spider"
    custom_settings = {
        "LOG_ENABLED": True,
        "LOG_LEVEL": "ERROR",
        "ROBOTSTXT_OBEY": False,
        "USER_AGENT": CABECALHOS["User-Agent"],
        "DOWNLOAD_TIMEOUT": 20,
        "TWISTED_REACTOR": "twisted.internet.selectreactor.SelectReactor",
    }

    def __init__(self, termos, resultado, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.termos = termos
        self.resultado = resultado

    async def start(self):
        for termo in self.termos:
            yield Request(
                montar_url(termo), callback=self.parse, errback=self.tratar_erro,
                cb_kwargs={"termo": termo}, meta={"termo": termo}
            )

    def parse(self, response, termo):
        partes = response.css("#mw-content-text p ::text").getall()
        texto = " ".join(parte.strip() for parte in partes if parte.strip())
        if texto:
            self.resultado["textos"][termo] = texto
        else:
            self.resultado["erros"][termo] = "a página não possui parágrafos"

    def tratar_erro(self, failure):
        termo = failure.request.meta["termo"]
        resposta = getattr(failure.value, "response", None)
        if resposta is not None and resposta.status == 404:
            return Request(
                montar_url_busca(termo), callback=self.parse_busca,
                errback=self.tratar_erro_busca, cb_kwargs={"termo": termo},
                meta={"termo": termo}
            )
        else:
            mensagem = f"falha de acesso: {failure.value}"
        self.resultado["erros"][termo] = mensagem

    def parse_busca(self, response, termo):
        if "Especial:Pesquisar" in response.url or "Special:Search" in response.url:
            self.resultado["erros"][termo] = "página não encontrada (erro 404)"
        else:
            return self.parse(response, termo)

    def tratar_erro_busca(self, failure):
        termo = failure.request.meta["termo"]
        self.resultado["erros"][termo] = f"falha de acesso: {failure.value}"


@crochet.wait_for(timeout=120.0)
def _executar_crawler(termos, resultado):
    runner = CrawlerRunner()
    return runner.crawl(WikipediaSpider, termos=termos, resultado=resultado)


def extrair_com_scrapy(termos, feedback=None):
    resultado = {"textos": {}, "erros": {}}
    if feedback:
        for numero, termo in enumerate(termos, start=1):
            feedback(numero, termo)
    try:
        _executar_crawler(termos, resultado)
    except Exception as erro:
        for termo in termos:
            if termo not in resultado["textos"]:
                resultado["erros"].setdefault(termo, f"falha do Scrapy: {erro}")
    return resultado["textos"], resultado["erros"]


@st.cache_resource
def obter_stopwords():
    try:
        return set(stopwords.words("portuguese"))
    except LookupError:
        nltk.download("stopwords", quiet=True)
        return set(stopwords.words("portuguese"))


def limpar_texto(texto, stop_words):
    palavras = re.findall(r"[A-Za-zÀ-ÖØ-öø-ÿ]+", texto.lower())
    return [palavra for palavra in palavras if palavra not in stop_words]


def normalizar_palavra(palavra):
    sem_acentos = unicodedata.normalize("NFD", palavra.lower())
    return "".join(letra for letra in sem_acentos if not unicodedata.combining(letra))


def contar_palavra(palavras, alvo):
    alvo_normalizado = normalizar_palavra(alvo.strip())
    return sum(normalizar_palavra(palavra) == alvo_normalizado for palavra in palavras)


def criar_nuvem(palavras):
    nuvem = WordCloud(width=1200, height=600, background_color="white",
                      colormap="viridis", collocations=False,
                      random_state=42).generate(" ".join(palavras))
    figura, eixo = plt.subplots(figsize=(12, 6))
    eixo.imshow(nuvem, interpolation="bilinear")
    eixo.axis("off")
    figura.tight_layout(pad=0)
    return figura


def validar_termos(entrada):
    termos = [termo.strip() for termo in entrada.split(",") if termo.strip()]
    if len(termos) != 5:
        return termos, "Digite exatamente cinco termos separados por vírgula."
    if len({termo.casefold() for termo in termos}) != 5:
        return termos, "Os cinco termos precisam ser diferentes."
    return termos, None


def processar(termos, metodo, area_status):
    barra = area_status.progress(0, text=f"Iniciando extração com {metodo}...")

    def feedback(numero, termo):
        barra.progress(numero / len(termos), text=f"Processando {numero}/5: {termo}")

    inicio = time.perf_counter()
    if metodo == "Requests + BeautifulSoup":
        textos, erros = extrair_com_beautifulsoup(termos, feedback)
    else:
        textos, erros = extrair_com_scrapy(termos, feedback)
    duracao = time.perf_counter() - inicio
    barra.progress(1.0, text=f"Extração com {metodo} finalizada.")
    return textos, erros, duracao


st.set_page_config(page_title="Trabalho de Webscraping", page_icon="🔎", layout="wide")
st.title("Nuvem de Palavras")
st.caption("Atividade acadêmica da metéria de Fundamentos e Técnicas em Ciência de Dados")

with st.form("formulario"):
    entrada = st.text_area("Digite cinco termos diferentes, separados por vírgula",
                           placeholder="Ex.: Brasil, Futebol, Música, Cinema, Literatura",
                           height=100)
    palavra_alvo = st.text_input("Palavra que deseja contar",
                                  placeholder="Ex.: cultura")
    metodo = st.radio("Tipo de solução:",
                      ["Requests + BeautifulSoup", "Scrapy"], horizontal=True)
    enviar = st.form_submit_button("Processar dados", type="primary")

if enviar:
    termos, erro_validacao = validar_termos(entrada)
    if erro_validacao:
        st.error(erro_validacao)
    elif not re.fullmatch(r"[A-Za-zÀ-ÖØ-öø-ÿ]+", palavra_alvo.strip()):
        st.error("Digite uma única palavra válida para fazer a contagem.")
    else:
        area_status = st.container()
        textos, erros, duracao = processar(termos, metodo, area_status)
        if erros:
            st.error("Não foi possível extrair corretamente as cinco páginas. "
                     "Corrija os termos abaixo e tente novamente.")
            for termo, mensagem in erros.items():
                st.write(f"- **{termo}:** {mensagem}")
        elif len(textos) == 5:
            texto_completo = " ".join(textos[termo] for termo in termos)
            palavras_limpas = limpar_texto(texto_completo, obter_stopwords())
            quantidade = contar_palavra(palavras_limpas, palavra_alvo)

            coluna1, coluna2, coluna3 = st.columns(3)
            coluna1.metric("Tempo de execução", f"{duracao:.2f} s")
            coluna2.metric("Páginas extraídas", len(textos))
            coluna3.metric(f'Ocorrências de "{palavra_alvo.strip()}"', quantidade)
            st.success("As cinco páginas foram extraídas e processadas com sucesso.")
            st.subheader("Nuvem de palavras")
            if palavras_limpas:
                figura = criar_nuvem(palavras_limpas)
                st.pyplot(figura, use_container_width=True)
                plt.close(figura)
            else:
                st.warning("Não sobraram palavras depois da limpeza do texto.")

            with st.expander("Ver URLs e detalhes da coleta"):
                for termo in termos:
                    st.write(f"- [{termo}]({montar_url(termo)}) — "
                             f"{len(textos[termo])} caracteres")
