from django.contrib import admin
from .models import SearchHistory, FavoriteCity


@admin.register(SearchHistory)
class SearchHistoryAdmin(admin.ModelAdmin):
    list_display = ('city', 'user', 'searched_at')
    list_filter = ('searched_at',)
    search_fields = ('city', 'user__username')


@admin.register(FavoriteCity)
class FavoriteCityAdmin(admin.ModelAdmin):
    list_display = ('city', 'user', 'added_at')
    search_fields = ('city', 'user__username')