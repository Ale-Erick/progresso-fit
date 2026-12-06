from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse


class AlterarSenhaTest(TestCase):
    """#63: alterar a senha do usuário logado (PasswordChangeView do Django)."""

    def setUp(self):
        self.user = User.objects.create_user(username="ana@exemplo.com", email="ana@exemplo.com", password="SenhaAntiga2026")
        self.client.force_login(self.user)

    def test_perfil_tem_link_para_alterar_senha(self):
        self.assertContains(self.client.get(reverse("contas:perfil")), reverse("password_change"))

    def test_tela_usa_o_tema_e_o_olhinho(self):
        resposta = self.client.get(reverse("password_change"))
        self.assertContains(resposta, "Alterar senha")
        self.assertContains(resposta, 'data-olhinho="id_old_password"')

    def test_sem_login_vai_para_o_login(self):
        self.client.logout()
        rota = reverse("password_change")
        self.assertRedirects(self.client.get(rota), f"{reverse('login')}?next={rota}")

    def test_senha_atual_certa_troca_a_senha_e_continua_logado(self):
        resposta = self.client.post(reverse("password_change"), {
            "old_password": "SenhaAntiga2026", "new_password1": "SenhaNova2026!", "new_password2": "SenhaNova2026!",
        })
        self.assertRedirects(resposta, reverse("password_change_done"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("SenhaNova2026!"))
        # o Django atualiza a sessão: o usuário não é deslogado depois de trocar a senha
        self.assertEqual(self.client.get(reverse("contas:perfil")).status_code, 200)

    def test_senha_atual_errada_nao_troca(self):
        resposta = self.client.post(reverse("password_change"), {
            "old_password": "errada", "new_password1": "SenhaNova2026!", "new_password2": "SenhaNova2026!",
        })
        self.assertEqual(resposta.status_code, 200)
        self.assertTrue(resposta.context["form"].has_error("old_password"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("SenhaAntiga2026"))

    def test_senhas_novas_diferentes_dao_erro(self):
        resposta = self.client.post(reverse("password_change"), {
            "old_password": "SenhaAntiga2026", "new_password1": "SenhaNova2026!", "new_password2": "OutraSenha2026!",
        })
        self.assertTrue(resposta.context["form"].has_error("new_password2"))
