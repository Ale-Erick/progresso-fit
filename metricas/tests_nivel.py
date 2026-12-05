from datetime import date

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import MetricaCorporal


class NivelNaMedicaoTest(TestCase):
    """#64 / RF007 / UC07: o nível de conhecimento fica associado à medição e atualiza o perfil."""

    def setUp(self):
        self.aluno = User.objects.create_user(username="aluno@exemplo.com", email="aluno@exemplo.com", password="TreinoForte2026")
        self.aluno.perfil.nivel_conhecimento = "Intermediário"
        self.aluno.perfil.save()
        self.client.force_login(self.aluno)

    def registrar(self, **extras):
        dados = {"data": timezone.localdate().isoformat(), "peso": "70", "altura": "1.70"}
        dados.update(extras)
        return self.client.post(reverse("metricas:registrar"), dados)

    def test_formulario_vem_com_o_nivel_do_perfil(self):
        resposta = self.client.get(reverse("metricas:registrar"))
        self.assertEqual(resposta.context["form"]["nivel_conhecimento"].value(), "Intermediário")
        self.assertContains(resposta, "Nível de conhecimento corporal")

    def test_medicao_guarda_o_nivel_e_atualiza_o_perfil(self):
        resposta = self.registrar(nivel_conhecimento="Avançado")
        self.assertRedirects(resposta, reverse("metricas:evolucao"))
        self.assertEqual(MetricaCorporal.objects.get().nivel_conhecimento, "Avançado")
        self.aluno.perfil.refresh_from_db()
        self.assertEqual(self.aluno.perfil.nivel_conhecimento, "Avançado")

    def test_sem_nivel_mostra_erro(self):
        # UC07, exceção 3a: nenhuma opção selecionada
        resposta = self.registrar()
        self.assertTrue(resposta.context["form"].has_error("nivel_conhecimento"))
        self.assertFalse(MetricaCorporal.objects.exists())

    def test_nivel_invalido_mostra_erro(self):
        resposta = self.registrar(nivel_conhecimento="Profissional")
        self.assertTrue(resposta.context["form"].has_error("nivel_conhecimento"))
        self.aluno.perfil.refresh_from_db()
        self.assertEqual(self.aluno.perfil.nivel_conhecimento, "Intermediário")

    def test_historico_e_detalhe_mostram_o_nivel(self):
        metrica = MetricaCorporal.objects.create(user=self.aluno, data=date(2026, 11, 1), peso=70, altura=1.7, nivel_conhecimento="Iniciante")
        self.assertContains(self.client.get(reverse("metricas:evolucao")), "<td>Iniciante</td>", html=False)
        self.assertContains(self.client.get(reverse("metricas:detalhe", args=[metrica.id])), "Nível no dia")

    def test_medicao_antiga_sem_nivel_mostra_traco(self):
        MetricaCorporal.objects.create(user=self.aluno, data=date(2026, 10, 1), peso=70, altura=1.7)
        self.assertContains(self.client.get(reverse("metricas:evolucao")), "<td>-</td>")
