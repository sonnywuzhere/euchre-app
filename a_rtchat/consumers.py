from channels.generic.websocket import WebsocketConsumer
from channels.db import database_sync_to_async
from django.shortcuts import get_object_or_404
from django.template.loader import render_to_string
from asgiref.sync import async_to_sync
import json
from .models import *
from .game_engine import EuchreGameEngine

# Define a WebSocket consumer class for handling chatroom functionality
class ChatroomConsumer(WebsocketConsumer):
    # Method called when a WebSocket connection is established
    def connect(self):
        # Retrieve the authenticated user from the WebSocket scope
        self.user = self.scope['user']
        # Extract the chatroom name from the URL route parameters
        self.chatroom_name = self.scope['url_route']['kwargs']['chatroom_name']
        # Fetch the ChatGroup instance matching the chatroom name, or raise 404 if not found
        self.chatroom = get_object_or_404(ChatGroup, group_name=self.chatroom_name)

        # Synchronously add the current channel to the chatroom's group for broadcasting
        async_to_sync(self.channel_layer.group_add)(
            self.chatroom_name,  # Group name based on chatroom
            self.channel_name    # Unique channel name for this connection
        )

        # Check and update online users
        if self.user not in self.chatroom.users_online.all():  # Check if user is not already online
            self.chatroom.users_online.add(self.user)         # Add user to online users
            self.update_online_count()                       # Update and broadcast online count

        self.accept()  # Accept the WebSocket connection

    # Method called when a WebSocket connection is closed
    def disconnect(self, close_code):
        # Synchronously remove the current channel from the chatroom's group
        async_to_sync(self.channel_layer.group_discard)(
            self.chatroom_name,  # Group name based on chatroom
            self.channel_name    # Unique channel name for this connection
        )

        # Update online users on disconnect
        if self.user not in self.chatroom.users_online.all():  # Check if user is still online (logic error here, should check presence)
            self.chatroom.users_online.remove(self.user)      # Remove user from online users (should fix condition)
            self.update_online_count()                       # Update and broadcast online count

    # Method called when a message is received over the WebSocket
    def receive(self, text_data):
        # Parse the received JSON data into a Python dictionary
        text_data_json = json.loads(text_data)
        # Extract the message body from the JSON data
        body = text_data_json['body']

        # Create a new GroupMessage instance with the message details
        message = GroupMessage.objects.create(
            body=body,          # Message content
            author=self.user,   # Author of the message (current user)
            group=self.chatroom # Associated chatroom
        )

        # Prepare an event dictionary to broadcast the message
        event = {
            'type': 'message_handler',  # Type of event handler to trigger
            'message_id': message.id    # ID of the created message
        }

        # Synchronously send the event to the chatroom group
        async_to_sync(self.channel_layer.group_send)(
            self.chatroom_name,  # Group name based on chatroom
            event                # Event data to broadcast
        )

    # Handler for processing and sending message events to clients
    def message_handler(self, event):
        # Extract the message ID from the event data
        message_id = event['message_id']
        # Fetch the message instance using the ID
        message = GroupMessage.objects.get(id=message_id)
        # Prepare context for rendering the message template
        context = {
            'message': message,  # Message object
            'user': self.user    # Current user for context
        }
        # Render the chat message partial template with the context
        html = render_to_string("a_rtchat/partials/chat_message_p.html", context=context)
        # Send the rendered HTML to the client over the WebSocket
        self.send(text_data=html)

    # Method to update and broadcast the online user count
    def update_online_count(self):
        # Calculate online count (subtract 1 to exclude the current user, though logic may need adjustment)
        online_count = self.chatroom.users_online.count() - 1

        # Prepare an event dictionary for the online count update
        event = {
            'type': 'online_count_handler',  # Type of event handler to trigger
            'online_count': online_count     # Number of online users
        }

        print(f"You are here: {online_count}")  # Debug print of online count
        # Synchronously send the event to the chatroom group
        async_to_sync(self.channel_layer.group_send)(self.chatroom_name, event)

    # Handler for processing and sending online count updates to clients
    def online_count_handler(self, event):
        # Extract the online count from the event data
        online_count = event['online_count']
        # Render the online count partial template with the count
        html = render_to_string("a_rtchat/partials/online_count.html", {'online_count': online_count})
        # Send the rendered HTML to the client over the WebSocket
        self.send(text_data=html)

# Define a WebSocket consumer class for handling game room functionality
class GameConsumer(WebsocketConsumer):
    # Method called when a WebSocket connection is established
    def connect(self):
        # Retrieve the authenticated user from the WebSocket scope
        self.user = self.scope['user']
        # Debug print to log the connection attempt with the game ID (or 'no_id' if missing)
        print(f"Attempting to connect user {self.user} to game {self.scope['url_route']['kwargs'].get('game_id', 'no_id')}")
        if not self.user.is_authenticated:  # Check if user is authenticated
            self.close()                    # Close connection if not authenticated
            return

        # Extract the game ID from the URL route parameters
        self.game_id = self.scope['url_route']['kwargs']['game_id']
        # Create a unique group name for the game using the game ID
        self.game_group = f"game_{self.game_id}"
        # Fetch the GameRoom instance matching the game ID, or raise 404 if not found
        self.game = get_object_or_404(GameRoom, game_id=self.game_id)

        # Synchronously add the current channel to the game group's channel layer
        async_to_sync(self.channel_layer.group_add)(
            self.game_group,  # Group name based on game
            self.channel_name # Unique channel name for this connection
        )

        # Get the player instance for the current user, if it exists
        self.player = self.get_player()
        # Add user to online users and update count if they are a player and not already online
        if self.player and self.user not in self.game.users_online.all():
            self.game.users_online.add(self.user)
            self.update_online_count()

        self.accept()  # Accept the WebSocket connection
        self.send_game_state()  # Send the initial game state to the client

    # Method called when a WebSocket connection is closed
    def disconnect(self, close_code):
        # Synchronously remove the current channel from the game group's channel layer
        async_to_sync(self.channel_layer.group_discard)(
            self.game_group,  # Group name based on game
            self.channel_name # Unique channel name for this connection
        )

        # Remove user from online users and update count if they are a player and currently online
        if self.player and self.user in self.game.users_online.all():
            self.game.users_online.remove(self.user)
            self.update_online_count()

    # Method to retrieve the Player instance for the current user
    def get_player(self):
        try:
            # Attempt to get the Player instance for the current game and user
            return Player.objects.get(game=self.game, user=self.user)
        except Player.DoesNotExist:
            # Return None if no player is found
            return None

    # Method called when a message is received over the WebSocket
    def receive(self, text_data):
        # Parse the received JSON data into a Python dictionary
        text_data_json = json.loads(text_data)
        # Extract the action type from the JSON data
        action = text_data_json['action']

        # Get the player instance for the current user
        player = self.get_player()
        if not player:  # Check if the user is a player
            # Send an error message if the user is not a player
            self.send(text_data=json.dumps({'error': 'Not a player in this game'}))
            return

        # Create a new game engine instance for the current game
        game_engine = EuchreGameEngine(self.game)
        if action == 'play_card':  # Handle card play action
            if game_engine.play_card(player, text_data_json['card']):  # Attempt to play the card
                # Broadcast the game update to the group if successful
                async_to_sync(self.channel_layer.group_send)(
                    self.game_group,
                    {
                        'type': 'game_update',  # Type of event handler to trigger
                        'payload': {
                            'action': 'card_played',      # Action type
                            'player_position': player.position,  # Position of the player
                            'card': text_data_json['card'],      # Card played
                            'new_turn': game_engine.game.current_turn  # New turn order
                        }
                    }
                )
            else:
                # Send an error message if the move is invalid
                self.send(text_data=json.dumps({'error': 'Invalid move'}))

    # Handler for processing and sending game update events to clients
    def game_update(self, event):
        # Send the game update data as JSON to the client
        self.send(text_data=json.dumps({
            'type': 'game_update',  # Type of event
            'payload': event['payload']  # Payload data from the event
        }))

    # Method to update and broadcast the online user count for the game
    def update_online_count(self):
        # Calculate online count (subtract 1 to exclude the current user)
        online_count = self.game.users_online.count() - 1
        # Prepare an event dictionary for the online count update
        event = {
            'type': 'online_count_handler',  # Type of event handler to trigger
            'online_count': online_count     # Number of online users
        }
        # Synchronously send the event to the game group
        async_to_sync(self.channel_layer.group_send)(self.game_group, event)

    # Handler for processing and sending online count updates to clients
    def online_count_handler(self, event):
        # Extract the online count from the event data
        online_count = event['online_count']
        # Render the online count partial template with the count
        html = render_to_string("a_rtchat/partials/online_count.html", {'online_count': online_count})
        # Send the rendered HTML to the client over the WebSocket
        self.send(text_data=html)

    # Method to send the initial game state to the client
    def send_game_state(self):
        # Fetch all players for the current game
        players = Player.objects.filter(game=self.game)
        # Send the game state as JSON to the client
        self.send(text_data=json.dumps({
            'type': 'game_state',  # Type of event
            'payload': {
                'trump_suit': self.game.trump_suit,  # Current trump suit
                'current_turn': self.game.current_turn,  # Current turn position
                'players': [                          # List of player data
                    {
                        'position': p.position,  # Player position (0-3)
                        'hand': p.hand,          # Player's hand of cards
                        'is_self': p.user == self.user  # Flag if this is the current user
                    } for p in players
                ]
            }
        }))