from django.contrib import admin
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils.html import format_html

from .models import Perfil, Especialista


class PerfilAdmin(admin.ModelAdmin):
    list_display = ("nome_completo", "user", "tipo", "nivel_conhecimento", "publico")
    search_fields = ("nome_completo",)
    list_filter = ("tipo", "nivel_conhecimento")


class EspecialistaAdmin(admin.ModelAdmin):
    """UC11: o administrador analisa o documento e muda o status para Verificado ou Rejeitado."""

    list_display = ("user", "area_atuacao", "registro_profissional", "ver_documento", "status_verificacao", "created_at")
    # list_editable: o status pode ser trocado direto na lista, sem abrir cada pedido
    list_editable = ("status_verificacao",)
    search_fields = ("registro_profissional", "user__email")
    list_filter = ("status_verificacao", "area_atuacao")

    @admin.display(description="Documento")
    def ver_documento(self, especialista):
        # link para abrir o arquivo enviado em outra aba
        if especialista.documento:
            return format_html('<a href="{}" target="_blank">Abrir documento</a>', especialista.documento.url)
        return "-"

    def save_model(self, request, obj, form, change):
        # o admin chama este método ao salvar (na edição e também na troca de status direto na lista)
        super().save_model(request, obj, form, change)
        # UC11, passo 5: quando o status muda para Verificado ou Rejeitado, o especialista é notificado
        if "status_verificacao" in form.changed_data and obj.status_verificacao in ("Verificado", "Rejeitado"):
            mensagem = render_to_string("contas/email_verificacao.txt", {"especialista": obj})
            send_mail("Verificação profissional - ProgressoFit", mensagem, None, [obj.user.email])
            self.message_user(request, f"{obj.nome} foi notificado(a) por e-mail.")


admin.site.register(Perfil, PerfilAdmin)
admin.site.register(Especialista, EspecialistaAdmin)
