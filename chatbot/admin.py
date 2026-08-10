from django.contrib import admin

from .models import ChatbotLog


@admin.register(ChatbotLog)
class ChatbotLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "user", "role", "function_name", "success")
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