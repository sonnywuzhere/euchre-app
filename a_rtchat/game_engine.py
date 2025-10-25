# your_app/game_engine.py
from .api.deck_api import DeckOfCardsAPI

class EuchreGameEngine:
    def __init__(self, game_room):
        self.game = game_room
        self.deck_api = DeckOfCardsAPI()

    def start_game(self):
        # Create new deck
        deck_data = self.deck_api.create_deck()
        self.game.game_id = deck_data['deck_id']
        self.game.status = 'active'
        self.game.save()

        # Deal 5 cards to each player
        for player in self.game.player_set.all():
            cards = self.deck_api.draw_cards(self.game.game_id, 5)
            player.hand = [card['code'] for card in cards]
            player.save()
            # Optionally add to player-specific pile
            self.deck_api.add_to_pile(self.game.game_id, f"player_{player.position}", player.hand)

    def play_card(self, player, card_code):
        # Validate card is in player's hand and it's their turn
        if card_code in player.hand and self.game.current_turn == player.position:
            player.hand.remove(card_code)
            player.save()
            # Add to played pile (center table)
            self.deck_api.add_to_pile(self.game.game_id, "played_cards", [card_code])
            # Update turn and game state
            self.game.current_turn = (self.game.current_turn + 1) % 4
            self.game.save()
            return True
        return False