from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from .models import *
from .forms import *
from .game_engine import EuchreGameEngine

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

# @login_required
# def join_game(request, game_id):
#     game = GameRoom.objects.get(game_id=game_id)
#     if game.player_set.count() < 4:
#         position = game.player_set.count()
#         Player.objects.create(game=game, user=request.user, position=position)
#         if position == 3:  # 4th player triggers game start
#             game_engine = EuchreGameEngine(game)  # Instance created here
#             game_engine.start_game()  # Called here to deal cards
#         return render(request, 'game_room.html', {
#             'game': game,
#             'game_id': game.game_id  # Ensure this is passed
#         })
#     return redirect('home')