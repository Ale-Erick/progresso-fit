from datetime import date

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from contas.models import Especialista
from metricas.models import MetricaCorporal

from .models import PlanoAlimentar


def criar_usuario(email, tipo):
    user = User.objects.create_user(username=email, email=email, password="TreinoForte2026")
    user.perfil.tipo = tipo
    user.perfil.nome_completo = email.split("@")[0].title()
    user.perfil.save()
    return user


class NutricaoTestBase(TestCase):
    def setUp(self):
        self.aluno = criar_usuario("aluno@exemplo.com", "Aluno")
        self.outro_aluno = criar_usuario("outro@exemplo.com", "Aluno")
        nutri = criar_usuario("nutri@exemplo.com", "Especialista")
        self.verificado = Especialista.objects.create(user=nutri, area_atuacao="Nutricionista", registro_profissional="CRN-1", status_verificacao="Verificado")
        pendente = criar_usuario("pendente@exemplo.com", "Especialista")
        self.nao_verificado = Especialista.objects.create(user=pendente, area_atuacao="Nutricionista", registro_profissional="CRN-2")
        self.client.force_login(self.aluno)

    def medir(self):
        MetricaCorporal.objects.create(user=self.aluno, data=date(2026, 11, 1), peso=80, altura=1.75, percentual_gordura=20)

    def pedido(self, **alteracoes):
        dados = {"objetivo": "Emagrecimento", "especialista": self.verificado.id, "refeicoes": "5", "restricoes": "lactose"}
        dados.update(alteracoes)
        return self.client.post(reverse("planos:solicitar_plano"), dados, follow=True)


class SolicitarPlanoTest(NutricaoTestBase):
    """UC09 / RF010 / RN006 / RN007."""

    def test_sem_medicao_nao_pode_solicitar(self):
        resposta = self.pedido()
        self.assertContains(resposta, "Registre uma medição corporal antes")
        self.assertFalse(PlanoAlimentar.objects.exists())

    def test_com_medicao_cria_plano_pendente(self):
        self.medir()
        resposta = self.pedido()
        self.assertRedirects(resposta, reverse("planos:nutricao"))
        plano = PlanoAlimentar.objects.get()
        self.assertEqual(plano.user, self.aluno)
        self.assertEqual(plano.especialista, self.verificado)
        self.assertEqual(plano.status, "Pendente")
        self.assertIn("Objetivo: Emagrecimento", plano.descricao)
        self.assertIn("Refeições por dia: 5", plano.descricao)
        self.assertIn("lactose", plano.descricao)

    def test_plano_pendente_nao_mostra_o_conteudo(self):
        self.medir()
        resposta = self.pedido()
        self.assertContains(resposta, "Aguardando revisão")
        self.assertNotContains(resposta, "Objetivo: Emagrecimento")  # RN006

    def test_especialista_nao_verificado_e_recusado(self):
        self.medir()
        resposta = self.pedido(especialista=self.nao_verificado.id)
        self.assertTrue(resposta.context["form"].has_error("especialista"))
        self.assertTrue(resposta.context["abrir_modal"])  # o modal reabre com o erro
        self.assertFalse(PlanoAlimentar.objects.exists())

    def test_objetivo_invalido_e_recusado(self):
        self.medir()
        resposta = self.pedido(objetivo="Virar fisiculturista em 1 semana")
        self.assertTrue(resposta.context["form"].has_error("objetivo"))
        self.assertFalse(PlanoAlimentar.objects.exists())

    def test_select_so_mostra_especialistas_verificados(self):
        resposta = self.client.get(reverse("planos:nutricao"))
        self.assertContains(resposta, "Nutri — Nutricionista")
        self.assertNotContains(resposta, "Pendente — Nutricionista")


class ListaPlanosTest(NutricaoTestBase):
    """RN006 e RN008 na tela de nutrição."""

    def test_aluno_so_ve_os_proprios_planos(self):
        PlanoAlimentar.objects.create(user=self.aluno, especialista=self.verificado, titulo="Meu plano", descricao="x")
        PlanoAlimentar.objects.create(user=self.outro_aluno, especialista=self.verificado, titulo="Plano do outro aluno", descricao="x")
        resposta = self.client.get(reverse("planos:nutricao"))
        self.assertContains(resposta, "Meu plano")
        self.assertNotContains(resposta, "Plano do outro aluno")

    def test_plano_aprovado_mostra_conteudo_e_observacao(self):
        PlanoAlimentar.objects.create(
            user=self.aluno, especialista=self.verificado, titulo="Plano", descricao="Café: frutas", status="Aprovado", observacao="Beba água",
        )
        resposta = self.client.get(reverse("planos:nutricao"))
        self.assertContains(resposta, "Café: frutas")
        self.assertContains(resposta, "Beba água")


class CancelarPlanoTest(NutricaoTestBase):
    def criar_plano(self, user=None, status="Pendente"):
        return PlanoAlimentar.objects.create(user=user or self.aluno, especialista=self.verificado, titulo="Plano", descricao="x", status=status)

    def test_cancelar_pedido_pendente(self):
        plano = self.criar_plano()
        resposta = self.client.post(reverse("planos:cancelar_plano", args=[plano.id]), follow=True)
        self.assertContains(resposta, "Pedido de plano cancelado.")
        self.assertFalse(PlanoAlimentar.objects.exists())

    def test_remover_plano_rejeitado(self):
        plano = self.criar_plano(status="Rejeitado")
        self.client.post(reverse("planos:cancelar_plano", args=[plano.id]))
        self.assertFalse(PlanoAlimentar.objects.exists())

    def test_plano_aprovado_nao_pode_ser_removido(self):
        plano = self.criar_plano(status="Aprovado")
        resposta = self.client.post(reverse("planos:cancelar_plano", args=[plano.id]), follow=True)
        self.assertContains(resposta, "não podem ser removidos")
        self.assertTrue(PlanoAlimentar.objects.exists())

    def test_nao_cancela_plano_de_outro_aluno(self):
        plano = self.criar_plano(user=self.outro_aluno)
        self.assertEqual(self.client.post(reverse("planos:cancelar_plano", args=[plano.id])).status_code, 404)
        self.assertTrue(PlanoAlimentar.objects.exists())

    def test_cancelar_por_get_nao_apaga(self):
        plano = self.criar_plano()
        self.assertEqual(self.client.get(reverse("planos:cancelar_plano", args=[plano.id])).status_code, 405)
        self.assertTrue(PlanoAlimentar.objects.exists())
