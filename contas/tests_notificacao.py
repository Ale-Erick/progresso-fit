import shutil
import tempfile

from django.contrib.auth.models import User
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Especialista

MEDIA_TESTE = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=MEDIA_TESTE)
class NotificacaoEspecialistaTest(TestCase):
    """#66 / UC11 passo 5: o especialista recebe um e-mail quando o admin decide a verificação."""

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_TESTE, ignore_errors=True)

    def setUp(self):
        nutri = User.objects.create_user(username="nutri@exemplo.com", email="nutri@exemplo.com", password="TreinoForte2026")
        nutri.perfil.tipo = "Especialista"
        nutri.perfil.nome_completo = "Carla Nutri"
        nutri.perfil.save()
        documento = SimpleUploadedFile("registro.pdf", b"%PDF-1.4 teste", content_type="application/pdf")
        self.especialista = Especialista.objects.create(
            user=nutri, area_atuacao="Nutricionista", registro_profissional="CRN-1", documento=documento,
        )
        admin = User.objects.create_superuser(username="admin", password="TreinoForte2026")
        self.client.force_login(admin)

    def mudar_status_na_lista(self, status):
        # simula a troca de status direto na lista do admin (list_editable)
        return self.client.post(reverse("admin:contas_especialista_changelist"), {
            "form-TOTAL_FORMS": "1",
            "form-INITIAL_FORMS": "1",
            "form-0-id": str(self.especialista.id),
            "form-0-status_verificacao": status,
            "_save": "Salvar",
        }, follow=True)

    def test_verificado_recebe_email(self):
        resposta = self.mudar_status_na_lista("Verificado")
        self.especialista.refresh_from_db()
        self.assertEqual(self.especialista.status_verificacao, "Verificado")
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["nutri@exemplo.com"])
        self.assertIn("VERIFICADO", mail.outbox[0].body)
        self.assertContains(resposta, "foi notificado(a) por e-mail")

    def test_rejeitado_recebe_outro_texto(self):
        self.mudar_status_na_lista("Rejeitado")
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("REJEITADO", mail.outbox[0].body)
        self.assertIn("envie um novo documento", mail.outbox[0].body)

    def test_salvar_sem_mudar_o_status_nao_envia(self):
        self.mudar_status_na_lista("Pendente")  # já estava Pendente
        self.assertEqual(len(mail.outbox), 0)

    def test_voltar_para_pendente_nao_envia(self):
        Especialista.objects.filter(id=self.especialista.id).update(status_verificacao="Verificado")
        self.mudar_status_na_lista("Pendente")
        self.assertEqual(len(mail.outbox), 0)

    def test_email_cabe_no_terminal(self):
        # linhas curtas: o e-mail não sai codificado (quoted-printable) no terminal
        self.mudar_status_na_lista("Verificado")
        self.assertNotIn("quoted-printable", mail.outbox[0].message().as_string())
