import shutil
import tempfile
from io import StringIO

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from contas.models import Especialista
from metricas.models import MetricaCorporal

from .models import PlanoAlimentar, Treino

# pasta temporária para o documento de exemplo (não suja a pasta media/ do projeto)
MEDIA_TESTE = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=MEDIA_TESTE)
class PopularBancoTest(TestCase):
    """Comando python manage.py popular_banco (dados de demonstração)."""

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_TESTE, ignore_errors=True)

    def rodar(self):
        saida = StringIO()  # guarda o que o comando escreve, para não poluir o terminal dos testes
        call_command("popular_banco", stdout=saida)
        return saida.getvalue()

    def test_cria_os_dados_de_demonstracao(self):
        saida = self.rodar()
        self.assertIn("Banco populado", saida)
        self.assertEqual(User.objects.count(), 3)
        self.assertEqual(MetricaCorporal.objects.count(), 6)
        self.assertEqual(Treino.objects.count(), 2)
        self.assertEqual(
            set(PlanoAlimentar.objects.values_list("status", flat=True)),
            {"Pendente", "Aprovado", "Ajustado", "Rejeitado"},
        )
        self.assertEqual(Especialista.objects.get(user__email="nutri@progressofit.com").status_verificacao, "Verificado")
        self.assertEqual(Especialista.objects.get(user__email="educador@progressofit.com").status_verificacao, "Pendente")

    def test_rodar_duas_vezes_nao_duplica(self):
        self.rodar()
        self.rodar()
        self.assertEqual(User.objects.count(), 3)
        self.assertEqual(MetricaCorporal.objects.count(), 6)
        self.assertEqual(Treino.objects.count(), 2)
        self.assertEqual(PlanoAlimentar.objects.count(), 4)
        self.assertEqual(Especialista.objects.count(), 2)

    def test_contas_de_demonstracao_entram_e_veem_as_telas(self):
        self.rodar()
        # aluna: entra com e-mail e senha e vê a evolução com as medições
        self.assertTrue(self.client.login(username="aluno@progressofit.com", password="ProgressoFit2026"))
        self.assertContains(self.client.get(reverse("metricas:evolucao")), "66,80")
        # especialista verificada: vê o plano pendente no painel
        self.client.login(username="nutri@progressofit.com", password="ProgressoFit2026")
        self.assertContains(self.client.get(reverse("planos:validacoes")), "Ganho de massa muscular")
