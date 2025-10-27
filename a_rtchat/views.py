from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from .models import *
from .forms import *
from .game_engine import EuchreGameEngine
from uuid import uuid4

@login_required
def chat_view(request):
    chat_group = get_object_or_404(ChatGroup, group_name="public-chat")
    chat_messages = chat_group.chat_messages.all()[:30]
    form = ChatmessageCreateForm()

    if request.htmx:
        form = ChatmessageCreateForm(request.POST)
        if form.is_valid:
            message = form.save(commit=False)
            message.author = request.user 
            message.group = chat_group
            message.save()
            context = {
                'message': message, 
                'user': request.user
            }
            return render(request, 'a_rtchat/partials/chat_message_p.html', context)

    return render(request, 'a_rtchat/chat.html', {'chat_messages' : chat_messages, 'form': form})

@login_required
def create_game(request):
    game = GameRoom.objects.create(game_id=str(uuid4()), status='waiting')
    Player.objects.create(game=game, user=request.user, position=0)
    print(f"Redirecting to game_room with game_id: {game.game_id}")  # Debug
    return redirect('game_room', game_id=game.game_id)

@login_required
def game_room(request, game_id):
    game = GameRoom.objects.get(game_id=game_id)
    user = request.user
    print(f"Checking player for user {user.username}, current players: {game.player_set.count()}")
    if not Player.objects.filter(game=game, user=user).exists() and game.player_set.count() < 4:
        position = game.player_set.count()
        print(f"Adding player at position {position}, total players: {game.player_set.count()}")
        Player.objects.create(game=game, user=user, position=position)
        print(f"After add, total players: {game.player_set.count()}")
        if position == 3:
            print(f"Triggering start_game for {game.game_id}")
            game_engine = EuchreGameEngine(game)
            game_engine.start_game()
        else: 
            print(f"Player {user.username} already exists or max reached, players: {game.player_set.count()}")
    # Fetch chat data to integrate with game room
    chat_group = get_object_or_404(ChatGroup, group_name="public-chat")
    chat_messages = chat_group.chat_messages.all()[:30]
    form = ChatmessageCreateForm()
    return render(request, 'a_rtchat/chat.html', {
        'game': game,
        'chat_messages': chat_messages,
        'form': form
    })