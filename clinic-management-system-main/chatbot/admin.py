from django.contrib import admin

from .models import ChatbotLog


@admin.register(ChatbotLog)
class ChatbotLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "user", "role", "function_name", "success", "short_message")
    list_filter = ("role", "function_name", "success", "created_at")
    search_fields = ("message", "reply", "error", "user__email", "user__username")
    readonly_fields = (
        "user",
        "role",
        "message",
        "function_name",
        "arguments",
        "reply",
        "success",
        "error",
        "created_at",
    )
    ordering = ("-created_at",)
    date_hierarchy = "created_at"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def short_message(self, obj):
        return (obj.message[:60] + "...") if len(obj.message) > 60 else obj.message
