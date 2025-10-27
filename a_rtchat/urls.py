from django.urls import path 
from .views import * 

urlpatterns = [
    path('', chat_view, name="home"),
    path('game/create/', create_game, name='create_game'),
    path('game/<str:game_id>/', game_room, name='game_room'),
]