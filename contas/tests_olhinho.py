import re

from django.conf import settings
from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase
from django.urls import reverse


class OlhinhoTest(TestCase):
    """#62: botão "olhinho" ao lado dos campos de senha (o clique é tratado no main.js)."""

    def assertTemOlhinho(self, resposta, campo):
        # o botão aponta para o campo certo e não envia o formulário (type="button")
        self.assertContains(resposta, f'type="button" class="btn btn-ghost" data-olhinho="{campo}"')

    def test_login_tem_olhinho(self):
        self.assertTemOlhinho(self.client.get(reverse("login")), "id_password")

    def test_cadastro_tem_olhinho_nas_duas_senhas(self):
        resposta = self.client.get(reverse("contas:cadastro"))
        self.assertTemOlhinho(resposta, "id_password1")
        self.assertTemOlhinho(resposta, "id_password2")

    def test_nova_senha_tem_olhinho_nas_duas_senhas(self):
        User.objects.create_user(username="ana@exemplo.com", email="ana@exemplo.com", password="SenhaAntiga2026")
        self.client.post(reverse("password_reset"), {"email": "ana@exemplo.com"})
        link = re.search(r"http://testserver(\S+)", mail.outbox[0].body).group(1)
        resposta = self.client.get(link, follow=True)
        self.assertTemOlhinho(resposta, "id_new_password1")
        self.assertTemOlhinho(resposta, "id_new_password2")

    def test_main_js_tem_a_funcao(self):
        resposta = self.client.get(reverse("login"))
        self.assertContains(resposta, "js/main.js")
        with open(settings.BASE_DIR / "static" / "js" / "main.js", encoding="utf-8") as arquivo:
            self.assertIn("function alternarSenha()", arquivo.read())
