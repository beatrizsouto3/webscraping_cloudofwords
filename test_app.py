import unittest

from app import contar_palavra, extrair_paragrafos_html, limpar_texto, montar_url, validar_termos


class TestFuncoesDoApp(unittest.TestCase):
    def test_montar_url_com_espacos_e_acentos(self):
        self.assertTrue(montar_url("Ciência de Dados").endswith("Ci%C3%AAncia_de_Dados"))

    def test_validar_exatamente_cinco_termos_diferentes(self):
        termos, erro = validar_termos("um, dois, três, quatro, cinco")
        self.assertEqual(len(termos), 5)
        self.assertIsNone(erro)

    def test_rejeitar_termos_repetidos(self):
        _, erro = validar_termos("um, dois, três, quatro, UM")
        self.assertIsNotNone(erro)

    def test_extrair_apenas_paragrafos_do_conteudo(self):
        html = '<div id="mw-content-text"><p>Texto <b>principal</b>.</p></div><p>Rodapé</p>'
        self.assertEqual(extrair_paragrafos_html(html), "Texto principal .")

    def test_limpeza_e_contagem_ignoram_acentos(self):
        palavras = limpar_texto("A ciência e CIENCIA dos dados.", {"a", "e", "dos"})
        self.assertEqual(contar_palavra(palavras, "ciência"), 2)

if __name__ == "__main__":
    unittest.main()
