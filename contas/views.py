from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, render, redirect
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.views.decorators.http import require_POST

from planos.models import PlanoAlimentar

from . import forms
from .models import Perfil
from .permissoes import eh_especialista, eh_especialista_verificado, especialista_required


@login_required
def home_view(request):
    # sem login, o @login_required manda para a tela de login
    if eh_especialista(request.user):
        # Início do especialista: situação da verificação e planos esperando revisão
        especialista = getattr(request.user, "especialista", None)
        pendentes = 0
        if especialista is not None:
            pendentes = PlanoAlimentar.objects.filter(especialista=especialista, status="Pendente").count()
        contexto = {"especialista": especialista, "pendentes": pendentes}
        return render(request, "home_especialista.html", contexto)
    return render(request, "home.html")


def enviar_email_confirmacao(request, user):
    """Manda o e-mail com o link de ativação da conta (RF002)."""
    # uid: o id do usuário codificado para caber na URL
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    # token: código gerado pelo Django para este usuário; expira em PASSWORD_RESET_TIMEOUT (3 dias)
    token = default_token_generator.make_token(user)
    # build_absolute_uri monta o link completo, com http://endereço-do-site
    link = request.build_absolute_uri(reverse("contas:ativar", args=[uid, token]))

    mensagem = render_to_string("contas/email_confirmacao.txt", {"user": user, "link": link})
    # from_email=None usa o DEFAULT_FROM_EMAIL do settings
    send_mail("Confirme seu e-mail - ProgressoFit", mensagem, None, [user.email])


def cadastro_view(request):
    # UC01: cria a conta inativa e envia o e-mail de confirmação
    if request.user.is_authenticated:
        return redirect("contas:perfil")

    if request.method == "POST":
        form = forms.CadastroForm(request.POST)
        if form.is_valid():
            # atomic: o User e o Perfil são gravados juntos; se algo falhar, nada é salvo
            with transaction.atomic():
                user = form.save()
            enviar_email_confirmacao(request, user)
            return redirect("contas:confirmar_email")
        else:
            messages.error(request, "Não foi possível criar a conta. Verifique os campos destacados.")
    else:
        form = forms.CadastroForm()

    return render(request, "contas/cadastro.html", {"form": form})


def confirmar_email_view(request):
    # tela "confira seu e-mail", que também permite pedir um novo link
    if request.method == "POST":
        form = forms.ReenviarConfirmacaoForm(request.POST)
        if form.is_valid():
            # só reenvia para contas que aguardam a primeira confirmação: inativas e que nunca entraram.
            # Uma conta desativada pelo administrador já entrou alguma vez (last_login preenchido),
            # então ela não consegue se reativar sozinha por aqui.
            user = User.objects.filter(
                email__iexact=form.cleaned_data["email"], is_active=False, last_login__isnull=True
            ).first()
            if user is not None:
                enviar_email_confirmacao(request, user)
            # mesma resposta tendo ou não conta: assim ninguém descobre quais e-mails estão cadastrados
            messages.success(request, "Se houver uma conta aguardando confirmação com este e-mail, enviamos um novo link.")
            return redirect("contas:confirmar_email")
    else:
        form = forms.ReenviarConfirmacaoForm()

    return render(request, "contas/confirmar_email.html", {"form": form})


def ativar_view(request, uidb64, token):
    # link do e-mail: confere o token e ativa a conta (RF002, diagrama de atividade do cadastro)
    try:
        uid = urlsafe_base64_decode(uidb64).decode()
        user = User.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None

    if user is not None and user.is_active:
        # o link é de uso único: depois de ativada, a conta não é "ativada de novo"
        messages.info(request, "Sua conta já está ativa. É só entrar.")
    elif user is not None and default_token_generator.check_token(user, token):
        user.is_active = True
        user.save()
        messages.success(request, "E-mail confirmado! Agora você já pode entrar.")
    else:
        messages.error(request, "Link de confirmação inválido ou expirado. Peça um novo link abaixo.")
        return redirect("contas:confirmar_email")

    return redirect("login")


def perfil_do_usuario(user):
    # get_or_create: busca o perfil; se não existir (usuário criado antes do signal), cria na hora
    perfil, criado = Perfil.objects.get_or_create(user=user, defaults={"nome_completo": user.username})
    return perfil


@login_required
def perfil_view(request):
    perfil = perfil_do_usuario(request.user)
    return render(request, "contas/perfil.html", {"perfil": perfil})


@login_required
def perfil_editar_view(request):
    # UC04: edita os dados do User (nome de usuário) e do Perfil (foto, nome, descrição...)
    # Cópias novas do banco: se o formulário tiver erro, o header não mostra o que não foi salvo.
    usuario = User.objects.get(pk=request.user.pk)
    perfil = perfil_do_usuario(usuario)

    if request.method == "POST":
        usuario_form = forms.UsuarioForm(request.POST, instance=usuario)
        # request.FILES traz a foto enviada (o <form> precisa de enctype="multipart/form-data")
        perfil_form = forms.PerfilForm(request.POST, request.FILES, instance=perfil)
        # valida os dois antes do "if", para mostrar os erros dos dois formulários de uma vez
        usuario_valido = usuario_form.is_valid()
        perfil_valido = perfil_form.is_valid()
        if usuario_valido and perfil_valido:
            # atomic: User e Perfil são salvos juntos; se um falhar, nenhum é salvo
            with transaction.atomic():
                usuario_form.save()
                perfil_form.save()
            messages.success(request, "Perfil atualizado com sucesso!")
            return redirect("contas:perfil")
        else:
            messages.error(request, "Não foi possível salvar. Verifique os campos destacados.")
    else:
        usuario_form = forms.UsuarioForm(instance=usuario)
        perfil_form = forms.PerfilForm(instance=perfil)

    contexto = {"usuario_form": usuario_form, "perfil_form": perfil_form, "perfil": perfil}
    return render(request, "contas/perfil_editar.html", contexto)


@login_required
def perfil_publico_view(request, user_id):
    # RN008: os dados de outra pessoa só aparecem se o perfil for público
    # ou para o especialista verificado que revisa um plano daquele aluno
    if user_id == request.user.id:
        return redirect("contas:perfil")  # o próprio perfil tem a sua tela

    perfil = get_object_or_404(Perfil, user_id=user_id)
    revisor = False
    if not perfil.publico:
        revisor = (
            eh_especialista_verificado(request.user)
            and PlanoAlimentar.objects.filter(user_id=user_id, especialista=request.user.especialista).exists()
        )
        if not revisor:
            # perfil privado: responde 404, o padrão do projeto para dados de outra pessoa
            raise Http404("Perfil não encontrado.")

    # a tela mostra só os dados do perfil (nunca medições, treinos ou planos)
    return render(request, "contas/perfil_publico.html", {"perfil": perfil, "revisor": revisor})


@login_required
@require_POST
def excluir_conta_view(request):
    # "D" do CRUD do usuário: só por POST, pelo botão do modal de confirmação
    user = request.user
    perfil = perfil_do_usuario(user)
    if perfil.foto:
        perfil.foto.delete(save=False)  # apaga o arquivo da foto da pasta media/
    logout(request)  # encerra a sessão antes de apagar o usuário
    # apagar o User apaga em cascata o perfil, as medições, os treinos e os planos dele
    user.delete()
    messages.success(request, "Sua conta foi excluída.")
    return redirect("login")

@especialista_required
def verificacao_view(request):
    # UC05: o especialista envia área, registro e documento; o pedido fica Pendente
    # até o administrador analisar no /admin (UC11, RN007)
    especialista = getattr(request.user, "especialista", None)  # None se ainda não enviou
    # pode enviar: na primeira vez ou depois de uma rejeição (para mandar um documento novo)
    pode_enviar = especialista is None or especialista.status_verificacao == "Rejeitado"

    if request.method == "POST":
        if not pode_enviar:
            messages.warning(request, "Seu pedido já foi enviado e não pode ser alterado agora.")
            return redirect("contas:verificacao")
        # instance=especialista: no reenvio, atualiza o mesmo registro em vez de criar outro
        form = forms.EspecialistaForm(request.POST, request.FILES, instance=especialista)
        if form.is_valid():
            pedido = form.save(commit=False)
            pedido.user = request.user
            pedido.status_verificacao = "Pendente"  # volta para análise, mesmo depois de rejeitado
            pedido.save()
            messages.success(request, "Pedido de verificação enviado! Aguarde a análise do administrador.")
            return redirect("contas:verificacao")
        else:
            messages.error(request, "Não foi possível enviar o pedido. Verifique os campos destacados.")
    else:
        form = forms.EspecialistaForm(instance=especialista) if pode_enviar else None

    contexto = {"especialista": especialista, "form": form, "pode_enviar": pode_enviar}
    return render(request, "contas/verificacao.html", contexto)
