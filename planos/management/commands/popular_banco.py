from datetime import date, timedelta

from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from contas.models import Especialista
from metricas.models import MetricaCorporal
from planos.models import PlanoAlimentar, Treino

# senha das contas de demonstração (só para testar o sistema; não é senha de verdade)
SENHA_DEMO = "ProgressoFit2026"

# (e-mail, nome, tipo)
CONTAS = [
    ("aluno@progressofit.com", "Ana Aluna", "Aluno"),
    ("nutri@progressofit.com", "Carla Nutricionista", "Especialista"),
    ("educador@progressofit.com", "Bruno Educador", "Especialista"),
]

# medições da aluna, da mais antiga para a mais nova: (dias atrás, peso, % gordura, cintura)
MEDICOES = [
    (150, 72.0, 28.5, 84.0),
    (120, 70.8, 27.6, 82.5),
    (90, 69.5, 26.9, 81.0),
    (60, 68.9, 26.1, 80.0),
    (30, 67.6, 25.2, 78.5),
    (0, 66.8, 24.6, 77.0),
]

TREINOS = [
    ("Treino A - Peito e tríceps", "Supino reto 4x10\nSupino inclinado 3x12\nCrucifixo 3x12\nTríceps corda 3x15"),
    ("Treino B - Costas e bíceps", "Puxada frontal 4x10\nRemada baixa 3x12\nRosca direta 3x12\nRosca martelo 3x10"),
]

# (título, status, descrição, observação do especialista)
PLANOS = [
    ("Plano alimentar - Emagrecimento", "Aprovado",
     "Café: ovos mexidos, pão integral e mamão\nAlmoço: arroz integral, feijão, frango grelhado e salada\nLanche: iogurte natural com aveia\nJantar: peixe assado com legumes",
     "Beba pelo menos 2 litros de água por dia."),
    ("Plano alimentar - Manutenção do peso", "Ajustado",
     "Café: tapioca com queijo branco\nAlmoço: arroz, feijão, carne magra e legumes\nJantar: omelete com salada",
     "Troquei o pão do café por tapioca, por causa da intolerância ao glúten."),
    ("Plano alimentar - Desempenho esportivo", "Rejeitado",
     "Proposta gerada automaticamente para revisão do especialista.",
     "A proposta tinha calorias acima do necessário. Faça um novo pedido."),
    ("Plano alimentar - Ganho de massa muscular", "Pendente",
     "Proposta gerada automaticamente para revisão do especialista.\nObjetivo: Ganho de massa muscular",
     ""),
]


class Command(BaseCommand):
    help = "Cria contas e dados de demonstração (aluna, especialistas, medições, treinos e planos)."

    @transaction.atomic  # tudo ou nada: se der erro no meio, nada fica salvo pela metade
    def handle(self, *args, **options):
        usuarios = {}
        for email, nome, tipo in CONTAS:
            # get_or_create: busca pelo username; só cria se ainda não existir.
            # Assim o comando pode rodar várias vezes sem duplicar nada.
            user, criado = User.objects.get_or_create(username=email, defaults={"email": email})
            if criado:
                user.set_password(SENHA_DEMO)  # set_password guarda a senha como hash
                user.save()  # o signal cria o Perfil
            user.perfil.nome_completo = nome
            user.perfil.tipo = tipo
            user.perfil.save()
            usuarios[email] = user

        aluna = usuarios["aluno@progressofit.com"]
        aluna.perfil.nivel_conhecimento = "Intermediário"
        aluna.perfil.descricao = "Treino há 1 ano e quero perder gordura sem perder massa."
        aluna.perfil.save()

        # especialistas: um verificado (pode revisar planos) e um pendente (bloqueado pela RN007)
        nutri, _ = Especialista.objects.get_or_create(
            user=usuarios["nutri@progressofit.com"],
            defaults={"area_atuacao": "Nutricionista", "registro_profissional": "CRN-6 12345", "status_verificacao": "Verificado"},
        )
        educador, _ = Especialista.objects.get_or_create(
            user=usuarios["educador@progressofit.com"],
            defaults={"area_atuacao": "Educador fisico", "registro_profissional": "CREF 012345-G/RN", "status_verificacao": "Pendente"},
        )
        for especialista in (nutri, educador):
            if not especialista.documento:
                # documento de exemplo, para o admin ter o que abrir
                especialista.documento.save("registro-exemplo.pdf", ContentFile(b"%PDF-1.4 documento de exemplo"))

        hoje = timezone.localdate()
        for dias, peso, gordura, cintura in MEDICOES:
            MetricaCorporal.objects.get_or_create(
                user=aluna,
                data=hoje - timedelta(days=dias),
                defaults={
                    "peso": peso, "altura": 1.66, "percentual_gordura": gordura, "cintura": cintura,
                    "nivel_conhecimento": "Intermediário",
                },
            )

        for titulo, descricao in TREINOS:
            Treino.objects.get_or_create(user=aluna, titulo=titulo, defaults={"descricao": descricao})

        for titulo, status, descricao, observacao in PLANOS:
            revisado = status != "Pendente"
            PlanoAlimentar.objects.get_or_create(
                user=aluna,
                titulo=titulo,
                defaults={
                    "especialista": nutri,
                    "status": status,
                    "descricao": descricao,
                    "observacao": observacao,
                    "revisado_em": timezone.now() if revisado else None,
                },
            )

        self.stdout.write(self.style.SUCCESS("Banco populado com dados de demonstração!"))
        self.stdout.write(f"Senha de todas as contas: {SENHA_DEMO}")
        for email, nome, tipo in CONTAS:
            self.stdout.write(f"  {tipo:<13} {email}")
