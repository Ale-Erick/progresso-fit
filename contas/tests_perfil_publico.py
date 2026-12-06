from datetime import date

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from metricas.models import MetricaCorporal
from planos.models import PlanoAlimentar

from .models import Especialista


def criar_usuario(email, tipo="Aluno", publico=False):
    user = User.objects.create_user(username=email, email=email, password="TreinoForte2026")
    user.perfil.tipo = tipo
    user.perfil.nome_completo = email.split("@")[0].title()
    user.perfil.descricao = "Descrição de teste"
    user.perfil.publico = publico
    user.perfil.save()
    return user


def criar_especialista(email, status="Verificado", registro="CRN-1"):
    user = criar_usuario(email, "Especialista")
    especialista = Especialista.objects.create(user=user, area_atuacao="Nutricionista", registro_profissional=registro, status_verificacao=status)
    return user, especialista


class PerfilPublicoTest(TestCase):
    """#67 / RN008: dados de outra pessoa só em perfil público ou para o especialista revisor."""

    def setUp(self):
        self.visitante = criar_usuario("visitante@exemplo.com")
        self.client.force_login(self.visitante)

    def url(self, user):
        return reverse("contas:perfil_publico", args=[user.id])

    def test_perfil_publico_abre(self):
        publico = criar_usuario("publico@exemplo.com", publico=True)
        resposta = self.client.get(self.url(publico))
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Publico")
        self.assertContains(resposta, "Descrição de teste")

    def test_perfil_privado_da_404(self):
        privado = criar_usuario("privado@exemplo.com")
        self.assertEqual(self.client.get(self.url(privado)).status_code, 404)

    def test_pagina_nao_mostra_medicoes(self):
        publico = criar_usuario("publico@exemplo.com", publico=True)
        MetricaCorporal.objects.create(user=publico, data=date(2026, 11, 1), peso=88.88, altura=1.7)
        resposta = self.client.get(self.url(publico))
        self.assertNotContains(resposta, "88,88")
        self.assertNotContains(resposta, "88.88")

    def test_proprio_usuario_vai_para_o_proprio_perfil(self):
        self.assertRedirects(self.client.get(self.url(self.visitante)), reverse("contas:perfil"))

    def test_especialista_revisor_ve_perfil_privado_do_aluno(self):
        aluno = criar_usuario("aluno@exemplo.com")
        nutri, especialista = criar_especialista("nutri@exemplo.com")
        PlanoAlimentar.objects.create(user=aluno, especialista=especialista, titulo="Plano", descricao="x")
        self.client.force_login(nutri)
        resposta = self.client.get(self.url(aluno))
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Você o vê porque revisa um plano alimentar deste aluno.")

    def test_especialista_sem_plano_do_aluno_recebe_404(self):
        aluno = criar_usuario("aluno@exemplo.com")
        nutri, _ = criar_especialista("nutri@exemplo.com")
        self.client.force_login(nutri)
        self.assertEqual(self.client.get(self.url(aluno)).status_code, 404)

    def test_especialista_pendente_nao_ve_perfil_privado(self):
        aluno = criar_usuario("aluno@exemplo.com")
        pendente, especialista = criar_especialista("pendente@exemplo.com", status="Pendente")
        PlanoAlimentar.objects.create(user=aluno, especialista=especialista, titulo="Plano", descricao="x")
        self.client.force_login(pendente)
        self.assertEqual(self.client.get(self.url(aluno)).status_code, 404)

    def test_revisao_tem_link_para_o_perfil_do_aluno(self):
        aluno = criar_usuario("aluno@exemplo.com")
        nutri, especialista = criar_especialista("nutri@exemplo.com")
        plano = PlanoAlimentar.objects.create(user=aluno, especialista=especialista, titulo="Plano", descricao="x")
        self.client.force_login(nutri)
        resposta = self.client.get(reverse("planos:revisar", args=[plano.id]))
        self.assertContains(resposta, self.url(aluno))

    def test_sem_login_vai_para_o_login(self):
        self.client.logout()
        publico = criar_usuario("publico@exemplo.com", publico=True)
        rota = self.url(publico)
        self.assertRedirects(self.client.get(rota), f"{reverse('login')}?next={rota}")
