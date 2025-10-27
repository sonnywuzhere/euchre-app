from django.db import models
from django.contrib.auth.models import User 

# Create your models here.
class ChatGroup(models.Model):
    group_name = models.CharField(max_length=128, unique=True)
    users_online = models.ManyToManyField(User, related_name='online_in_groups', blank=True)

    def __str__(self):
        return self.group_name

class GroupMessage(models.Model):
    group = models.ForeignKey(ChatGroup, related_name='chat_messages', on_delete=models.CASCADE)
    author = models.ForeignKey(User, on_delete=models.CASCADE)
    body = models.CharField(max_length=300)
    created = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.author.username} : {self.body}'
    
class Meta:
    ordering = ['-created']

# Models for Euchre Game 
class GameRoom(models.Model):
    game_id = models.CharField(max_length=50, unique=True)
    status = models.CharField(max_length=20, choices=[('waiting', 'Waiting'), ('active', 'Active'), ('finished', 'Finished')])
    trump_suit = models.CharField(max_length=10, null=True, blank=True)
    dealer_position = models.IntegerField(null=True, blank=True)
    current_turn = models.IntegerField(null=True, blank=True)
    users_online = models.ManyToManyField(User, related_name='online_games', blank=True)  # For online count in game

class Player(models.Model):
    game = models.ForeignKey(GameRoom, on_delete=models.CASCADE)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    position = models.IntegerField(choices=[(0, 'North'), (1, 'East'), (2, 'South'), (3, 'West')])
    hand = models.JSONField(default=list)  # e.g., ["AS", "KH"]
    score = models.IntegerField(default=0)

    class Meta:
        unique_together = [('game', 'user')]