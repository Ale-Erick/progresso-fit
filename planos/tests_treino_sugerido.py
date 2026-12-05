from datetime import date

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from metricas.models import MetricaCorporal

from .models import Treino
from .views import SUGESTOES_POR_NIVEL


class TreinoSugeridoTest(TestCase):
    """#65 / RF009 / RN005 / UC08: treino sugerido conforme o nível e as métricas."""

    def setUp(self):
        self.aluno = User.objects.create_user(username="aluno@exemplo.com", email="aluno@exemplo.com", password="TreinoForte2026")
        self.client.force_login(self.aluno)

    def medir(self, gordura=None):
        MetricaCorporal.objects.create(user=self.aluno, data=date(2026, 12, 1), peso=75, altura=1.75, percentual_gordura=gordura)

    def gerar(self, nivel):
        self.aluno.perfil.nivel_conhecimento = nivel
        self.aluno.perfil.save()
        return self.client.post(reverse("planos:gerar_treino"))

    def test_sem_medicao_vai_para_registrar(self):
        # UC08, exceção 2a
        resposta = self.client.post(reverse("planos:gerar_treino"), follow=True)
        self.assertRedirects(resposta, reverse("metricas:registrar"))
        self.assertContains(resposta, "Registre uma medição antes de gerar um treino sugerido.")
        self.assertFalse(Treino.objects.exists())

    def test_cada_nivel_recebe_a_sua_ficha(self):
        # RN005: o treino respeita o nível declarado no perfil
        self.medir()
        for nivel in ["Iniciante", "Intermediário", "Avançado"]:
            resposta = self.gerar(nivel)
            self.assertRedirects(resposta, reverse("planos:treinos"))
            treino = Treino.objects.filter(user=self.aluno).latest("id")
            self.assertIn(nivel, treino.titulo)
            self.assertEqual(treino.descricao.splitlines(), SUGESTOES_POR_NIVEL[nivel])
            # todos os exercícios saem com séries e repetições ("4x10")
            self.assertTrue(all(exercicio["series"] for exercicio in treino.exercicios()))

    def test_gordura_alta_acrescenta_aerobico(self):
        # RF009: as métricas mais recentes também entram na sugestão
        self.medir(gordura=28)
        self.gerar("Iniciante")
        self.assertIn("Bicicleta ergométrica 1x20", Treino.objects.get().descricao)

    def test_get_nao_cria_treino(self):
        self.medir()
        self.assertEqual(self.client.get(reverse("planos:gerar_treino")).status_code, 405)
        self.assertFalse(Treino.objects.exists())

    def test_treinos_tem_o_botao(self):
        self.assertContains(self.client.get(reverse("planos:treinos")), "Gerar treino sugerido")

    def test_especialista_nao_gera_treino(self):
        self.aluno.perfil.tipo = "Especialista"
        self.aluno.perfil.save()
        self.assertRedirects(self.client.post(reverse("planos:gerar_treino")), reverse("contas:home"))
