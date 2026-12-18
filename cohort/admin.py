from django.contrib import admin
from .models import (
    Cohort, Membership, Channel, ChannelMessage, Event, EventAttendance,
    Poll, PollOption, PollVote, Project, Task, Document, Announcement,
    Badge, UserBadge, ReputationEvent, AIContribution, AuditLog,
)

@admin.register(Cohort)
class CohortAdmin(admin.ModelAdmin):
    list_display = ("name","kind","visibility","owner","member_count","created_at")
    list_filter = ("kind","visibility","is_archived")
    search_fields = ("name","description")
    prepopulated_fields = {"slug": ("name",)}

@admin.register(Membership)
class MembershipAdmin(admin.ModelAdmin):
    list_display = ("cohort","user","role","is_active","joined_at")
    list_filter = ("role","is_active")

@admin.register(Channel)
class ChannelAdmin(admin.ModelAdmin):
    list_display = ("cohort","name","kind","order")

@admin.register(ChannelMessage)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("channel","author","short_body","created_at")
    list_filter = ("is_ai",)
    def short_body(self, obj): return obj.body[:80]

@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ("title","cohort","kind","starts_at","is_cancelled")
    list_filter = ("kind","is_cancelled")

@admin.register(Poll)
class PollAdmin(admin.ModelAdmin):
    list_display = ("question","cohort","kind","is_closed","created_at")
    list_filter = ("kind","is_closed")

@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ("name","cohort","is_archived","created_at")

@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ("title","cohort","version","updated_at")

@admin.register(AIContribution)
class AIAdmin(admin.ModelAdmin):
    list_display = ("action","model","invoked_by","cohort","created_at")
    list_filter = ("action","model")

@admin.register(ReputationEvent)
class ReputationAdmin(admin.ModelAdmin):
    list_display = ("user","delta","domain","reason","cohort","created_at")
    list_filter = ("domain","reason")

admin.site.register([EventAttendance, PollOption, PollVote, Task,
                     Announcement, Badge, UserBadge, AuditLog])
