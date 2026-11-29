from django.contrib.auth.models import User
from django.template.loader import render_to_string
from django.test import Client, TestCase
from django.urls import reverse


class PaginasDeErroTest(TestCase):
    """Revisão final (#45): páginas de erro no visual do ProgressoFit."""

    def test_pagina_404_usa_o_tema(self):
        # nos testes o DEBUG fica False, então o Django usa o templates/404.html
        resposta = self.client.get("/endereco-que-nao-existe/")
        self.assertEqual(resposta.status_code, 404)
        self.assertContains(resposta, "Página não encontrada", status_code=404)
        self.assertContains(resposta, "Voltar para o início", status_code=404)

    def test_404_de_objeto_de_outro_usuario_tambem_usa_o_tema(self):
        user = User.objects.create_user(username="aluno@exemplo.com", email="aluno@exemplo.com", password="TreinoForte2026")
        self.client.force_login(user)
        resposta = self.client.get(reverse("metricas:detalhe", args=[999]))
        self.assertContains(resposta, "Página não encontrada", status_code=404)

    def test_falha_de_csrf_usa_o_tema(self):
        # enforce_csrf_checks=True: o cliente de teste passa a exigir o token, como um navegador
        cliente = Client(enforce_csrf_checks=True)
        resposta = cliente.post(reverse("login"), {"username": "x@exemplo.com", "password": "x"})
        self.assertEqual(resposta.status_code, 403)
        self.assertContains(resposta, "A página expirou", status_code=403)

    def test_pagina_500_existe_no_tema(self):
        html = render_to_string("500.html")
        self.assertIn("Algo deu errado", html)
