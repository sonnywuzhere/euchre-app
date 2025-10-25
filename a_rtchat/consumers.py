from channels.generic.websocket import WebsocketConsumer
from channels.db import database_sync_to_async
from django.shortcuts import get_object_or_404
from django.template.loader import render_to_string
from asgiref.sync import async_to_sync
import json
from .models import *
from .game_engine import EuchreGameEngine

class ChatroomConsumer(WebsocketConsumer):
    def connect(self):
        self.user = self.scope['user']
        self.chatroom_name = self.scope['url_route']['kwargs']['chatroom_name']
        self.chatroom = get_object_or_404(ChatGroup, group_name=self.chatroom_name)

        async_to_sync(self.channel_layer.group_add)(
            self.chatroom_name, 
            self.channel_name
        )

        # add and update online users 
        if self.user not in self.chatroom.users_online.all():
            self.chatroom.users_online.add(self.user)
            self.update_online_count()

        self.accept()

    def disconnect(self, close_code):
        async_to_sync(self.channel_layer.group_discard)(
            self.chatroom_name, 
            self.channel_name
        )

        # add and update online users 
        if self.user not in self.chatroom.users_online.all():
            self.chatroom.users_online.remove(self.user)
            self.update_online_count()

    def receive(self, text_data):
        text_data_json = json.loads(text_data)
        body = text_data_json['body']

        message = GroupMessage.objects.create(
            body = body,
            author = self.user,
            group = self.chatroom
        )

        event = {
            'type': 'message_handler',
            'message_id': message.id
        }

        async_to_sync(self.channel_layer.group_send)(
            self.chatroom_name, 
            event
        )

    def message_handler(self, event):
        message_id = event['message_id']
        message = GroupMessage.objects.get(id=message_id)
        context = {
            'message': message, 
            'user': self.user
        }
        html = render_to_string("a_rtchat/partials/chat_message_p.html", context=context)
        self.send(text_data=html)

    def update_online_count(self):
        online_count = self.chatroom.users_online.count() - 1

        event = {
            'type': 'online_count_handler',
            'online_count': online_count
        }

        print(f"You are here: {online_count}")
        async_to_sync(self.channel_layer.group_send)(self.chatroom_name, event)

    def online_count_handler(self, event):
        online_count = event['online_count']
        html = render_to_string("a_rtchat/partials/online_count.html", {'online_count': online_count})
        self.send(text_data=html)

class GameConsumer(WebsocketConsumer):
    def connect(self):
        self.user = self.scope['user']
        if not self.user.is_authenticated:
            self.close()
            return

        self.game_id = self.scope['url_route']['kwargs']['game_id']
        self.game_group = f"game_{self.game_id}"
        self.game = get_object_or_404(GameRoom, game_id=self.game_id)

        # Add user to game group
        async_to_sync(self.channel_layer.group_add)(
            self.game_group,
            self.channel_name
        )

        # Add user to online players (similar to chat)
        self.player = self.get_player()
        if self.player and self.user not in self.game.users_online.all():
            self.game.users_online.add(self.user)
            self.update_online_count()

        self.accept()
        self.send_game_state()

    def disconnect(self, close_code):
        async_to_sync(self.channel_layer.group_discard)(
            self.game_group,
            self.channel_name
        )

        # Remove user from online players
        if self.player and self.user in self.game.users_online.all():
            self.game.users_online.remove(self.user)
            self.update_online_count()

    def get_player(self):
        try:
            return Player.objects.get(game=self.game, user=self.user)
        except Player.DoesNotExist:
            return None

    def receive(self, text_data):
        text_data_json = json.loads(text_data)
        action = text_data_json.get('action')

        if action == 'play_card':
            player = self.get_player()
            if not player:
                self.send(text_data=json.dumps({'error': 'Not a player in this game'}))
                return
            game_engine = EuchreGameEngine(self.game)
            if game_engine.play_card(player, text_data_json['card']):
                async_to_sync(self.channel_layer.group_send)(
                    self.game_group,
                    {
                        'type': 'game_update',
                        'payload': {
                            'action': 'card_played',
                            'player_position': player.position,
                            'card': text_data_json['card'],
                            'new_turn': game_engine.game.current_turn
                        }
                    }
                )
            else:
                self.send(text_data=json.dumps({'error': 'Invalid move'}))

    def message_handler(self, event):
        # Reuse chat message rendering
        message_id = event['message_id']
        message = GroupMessage.objects.get(id=message_id)
        context = {
            'message': message,
            'user': self.user
        }
        html = render_to_string("a_rtchat/partials/chat_message_p.html", context=context)
        self.send(text_data=html)

    def game_update(self, event):
        # Send game state updates
        self.send(text_data=json.dumps({
            'type': 'game_update',
            'payload': event['payload']
        }))

    def update_online_count(self):
        online_count = self.game.users_online.count() - 1
        event = {
            'type': 'online_count_handler',
            'online_count': online_count
        }
        async_to_sync(self.channel_layer.group_send)(self.game_group, event)

    def online_count_handler(self, event):
        online_count = event['online_count']
        html = render_to_string("a_rtchat/partials/online_count.html", {'online_count': online_count})
        self.send(text_data=html)

    def send_game_state(self):
        players = Player.objects.filter(game=self.game)
        self.send(text_data=json.dumps({
            'type': 'game_state',
            'payload': {
                'trump_suit': self.game.trump_suit,
                'current_turn': self.game.current_turn,
                'players': [
                    {
                        'position': p.position,
                        'hand': p.hand,
                        'is_self': p.user == self.user
                    } for p in players
                ]
            }
        }))