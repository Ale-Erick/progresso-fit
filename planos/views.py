from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import render, get_object_or_404, redirect
from django.utils import timezone
from django.views.decorators.http import require_POST
from contas.permissoes import aluno_required, especialista_verificado_required
from metricas.models import MetricaCorporal
from . import forms, models


# RF009 / RN005: fichas sugeridas para cada nível de conhecimento corporal.
# A "IA" é simulada (como a proposta do plano alimentar): o sistema escolhe a ficha pelo nível.
# Cada linha segue o formato "Exercício 4x10", que o Treino.exercicios() já sabe ler.
SUGESTOES_POR_NIVEL = {
    "Iniciante": [
        "Agachamento livre 3x12",
        "Supino com halteres 3x12",
        "Puxada frontal 3x12",
        "Elevação lateral 3x12",
        "Prancha abdominal 3x30",
    ],
    "Intermediário": [
        "Agachamento livre 4x10",
        "Supino reto 4x10",
        "Remada curvada 4x10",
        "Desenvolvimento com halteres 4x10",
        "Stiff 3x12",
        "Rosca direta 3x12",
        "Tríceps corda 3x12",
    ],
    "Avançado": [
        "Agachamento livre 5x6",
        "Supino reto 5x6",
        "Levantamento terra 4x6",
        "Barra fixa 4x8",
        "Desenvolvimento militar 4x8",
        "Leg press 4x10",
        "Remada unilateral 4x10",
        "Abdominal infra 4x15",
    ],
}

@aluno_required
def treinos_view(request):
    # RN008: o aluno só vê as próprias fichas de treino
    treinos = models.Treino.objects.filter(user=request.user).order_by("-created_at")
    return render(request, "planos/treinos.html", {"treinos": treinos})

@aluno_required
def treino_criar_view(request):
    if request.method == "POST":
        form = forms.TreinoForm(request.POST)
        if form.is_valid():
            # commit=False: preenche o dono do treino antes de salvar
            treino = form.save(commit=False)
            treino.user = request.user
            treino.save()
            messages.success(request, "Treino criado com sucesso!")
            return redirect("planos:treinos")
        else:
            messages.error(request, "Não foi possível salvar o treino. Verifique os campos destacados.")
    else:
        form = forms.TreinoForm()

    return render(request, "planos/treino_form.html", {"form": form})

@aluno_required
def treino_editar_view(request, treino_id):
    # user=request.user: o aluno só edita os próprios treinos; o de outro dá 404 (RN008)
    treino = get_object_or_404(models.Treino, id=treino_id, user=request.user)

    if request.method == "POST":
        form = forms.TreinoForm(request.POST, instance=treino)
        if form.is_valid():
            form.save()
            messages.success(request, "Treino atualizado com sucesso!")
            return redirect("planos:treinos")
        else:
            messages.error(request, "Não foi possível salvar o treino. Verifique os campos destacados.")
    else:
        form = forms.TreinoForm(instance=treino)

    # o mesmo template do criar; com "treino" no contexto ele mostra "Editar" e o botão de excluir
    return render(request, "planos/treino_form.html", {"form": form, "treino": treino})

@aluno_required
@require_POST
def gerar_treino_view(request):
    # UC08: gera uma ficha de treino adequada ao nível (RN005) e às métricas mais recentes (RF009)
    ultima = MetricaCorporal.objects.filter(user=request.user).order_by("-data", "-created_at").first()
    if ultima is None:
        # UC08, exceção 2a: sem métricas, o aluno é levado a registrar uma medição
        messages.warning(request, "Registre uma medição antes de gerar um treino sugerido.")
        return redirect("metricas:registrar")

    nivel = request.user.perfil.nivel_conhecimento
    exercicios = list(SUGESTOES_POR_NIVEL[nivel])  # list(...) copia, para não alterar o dicionário
    # métricas recentes: com gordura corporal alta, a ficha ganha um aeróbico no fim
    if ultima.percentual_gordura is not None and ultima.percentual_gordura >= 25:
        exercicios.append("Bicicleta ergométrica 1x20")

    models.Treino.objects.create(
        user=request.user,
        titulo=f"Treino sugerido - {nivel} (medição de {ultima.data:%d/%m/%Y})",
        descricao="\n".join(exercicios),
    )
    messages.success(request, f"Treino sugerido criado para o nível {nivel}. Você pode editá-lo como quiser.")
    return redirect("planos:treinos")

@aluno_required
@require_POST
def treino_excluir_view(request, treino_id):
    # só exclui por POST (botão do modal de confirmação)
    treino = get_object_or_404(models.Treino, id=treino_id, user=request.user)
    treino.delete()
    messages.success(request, f"Treino \"{treino.titulo}\" excluído.")
    return redirect("planos:treinos")

def tela_nutricao(request, form, abrir_modal=False):
    """Monta a tela de nutrição. É usada pela listagem e pelo pedido com erro (reabre o modal)."""
    contexto = {
        # RN008: o aluno só vê os próprios planos alimentares
        "planos": models.PlanoAlimentar.objects.filter(user=request.user).select_related("especialista__user__perfil").order_by("-created_at"),
        "form": form,
        # o select do form já traz só especialistas verificados (RN007)
        "tem_especialistas": form.fields["especialista"].queryset.exists(),
        "abrir_modal": abrir_modal,
    }
    return render(request, "planos/nutricao.html", contexto)

@aluno_required
def nutricao_view(request):
    return tela_nutricao(request, forms.SolicitarPlanoForm())

@aluno_required
@require_POST
def solicitar_plano_view(request):
    # UC09: o aluno solicita um plano, que fica pendente até a revisão (RN006)
    ultima = MetricaCorporal.objects.filter(user=request.user).order_by("-data", "-created_at").first()
    if ultima is None:
        # UC09, exceção 2a: sem medição não há dados para montar a proposta
        messages.error(request, "Registre uma medição corporal antes de solicitar um plano alimentar.")
        return redirect("planos:nutricao")

    form = forms.SolicitarPlanoForm(request.POST)
    if not form.is_valid():
        # mostra a tela de novo com o modal aberto, os erros e o que o aluno já tinha escolhido
        messages.error(request, "Não foi possível enviar o pedido. Verifique os campos destacados.")
        return tela_nutricao(request, form, abrir_modal=True)

    objetivo = form.cleaned_data["objetivo"]
    especialista = form.cleaned_data["especialista"]  # já é o objeto Especialista
    refeicoes = form.cleaned_data["refeicoes"]
    restricoes = form.cleaned_data["restricoes"].strip()

    # proposta simulada da IA (a integração com a API fica para o RF010)
    linhas = [
        "Proposta gerada automaticamente para revisão do especialista.",
        f"Objetivo: {objetivo}",
        f"Última medição ({ultima.data:%d/%m/%Y}): {ultima.peso} kg, {ultima.altura} m",
    ]
    if ultima.percentual_gordura is not None:
        linhas.append(f"Gordura corporal: {ultima.percentual_gordura}%")
    if refeicoes:
        linhas.append(f"Refeições por dia: {refeicoes}")
    linhas.append(f"Restrições alimentares: {restricoes or 'nenhuma informada'}")

    models.PlanoAlimentar.objects.create(
        user=request.user,
        especialista=especialista,
        titulo=f"Plano alimentar - {objetivo}",
        descricao="\n".join(linhas),
    )
    messages.success(request, f"Plano enviado para revisão de {especialista.nome}. Ele aparecerá aqui como pendente até ser aprovado.")
    return redirect("planos:nutricao")

@aluno_required
@require_POST
def cancelar_plano_view(request, plano_id):
    # o aluno pode cancelar um pedido pendente ou apagar um plano rejeitado (só os dele: RN008)
    plano = get_object_or_404(models.PlanoAlimentar, id=plano_id, user=request.user)
    if plano.status not in ("Pendente", "Rejeitado"):
        messages.warning(request, "Planos aprovados ou ajustados não podem ser removidos.")
        return redirect("planos:nutricao")
    if plano.status == "Pendente":
        mensagem = "Pedido de plano cancelado."
    else:
        mensagem = "Plano rejeitado removido da sua lista."
    plano.delete()
    messages.success(request, mensagem)
    return redirect("planos:nutricao")

# filtros do painel: (valor do ?status=, texto da aba)
FILTROS_STATUS = [
    ("Pendente", "Pendentes"),
    ("Aprovado", "Aprovados"),
    ("Ajustado", "Ajustados"),
    ("Rejeitado", "Rejeitados"),
    ("Todos", "Todos"),
]

@especialista_verificado_required
def validacoes_view(request):
    # UC10, passo 2: só os planos enviados para o especialista logado (RN008)
    planos = models.PlanoAlimentar.objects.filter(especialista=request.user.especialista)

    # filtro por status pela URL (?status=Aprovado); sem filtro, mostra os pendentes
    status = request.GET.get("status", "Pendente")
    if status != "Todos":
        planos = planos.filter(status=status)
    planos = planos.select_related("user__perfil").order_by("-created_at")

    paginator = Paginator(planos, 10)
    page_obj = paginator.get_page(request.GET.get("page"))

    contexto = {"page_obj": page_obj, "status": status, "filtros": FILTROS_STATUS}
    return render(request, "planos/validacoes.html", contexto)

@especialista_verificado_required
def revisar_view(request, plano_id):
    # o especialista só abre os planos enviados para ele; o de outro especialista dá 404 (RN008)
    plano = get_object_or_404(models.PlanoAlimentar, id=plano_id, especialista=request.user.especialista)
    # métricas mais recentes do aluno para apoiar a revisão (UC10, passo 3)
    ultima = MetricaCorporal.objects.filter(user=plano.user).order_by("-data", "-created_at").first()
    pendente = plano.status == "Pendente"

    if request.method == "POST":
        if not pendente:
            messages.warning(request, "Este plano já foi revisado.")
            return redirect("planos:revisar", plano_id=plano.id)
        form = forms.RevisaoForm(request.POST)
        if form.is_valid():
            decisao = form.cleaned_data["decisao"]
            # UC10, passo 5: a decisão vira o status; Aprovado/Ajustado liberam o plano para o aluno (RN006)
            plano.status = decisao
            if decisao == "Ajustado":
                plano.descricao = form.cleaned_data["descricao_ajustada"]
            plano.observacao = form.cleaned_data["observacao"]
            plano.revisado_em = timezone.now()
            plano.save()
            messages.success(request, f"Revisão salva: plano {decisao.lower()}.")
            return redirect("planos:validacoes")
        else:
            messages.error(request, "Não foi possível salvar a revisão. Verifique os campos destacados.")
    else:
        # o plano já revisado abre só para leitura (sem formulário)
        form = forms.RevisaoForm(initial={"descricao_ajustada": plano.descricao}) if pendente else None

    contexto = {"plano": plano, "ultima": ultima, "form": form}
    return render(request, "planos/revisar.html", contexto)
