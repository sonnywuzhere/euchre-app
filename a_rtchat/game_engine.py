from .api.deck_api import DeckOfCardsAPI

class EuchreGameEngine:
    def __init__(self, game_room):
        self.game = game_room
        self.deck_api = DeckOfCardsAPI()

    def start_game(self):
        deck_data = self.deck_api.create_deck()
        self.game.deck_id = deck_data['deck_id']
        self.game.status = 'active'
        self.game.current_turn = 0  # Explicitly set
        trump_card = self.deck_api.draw_cards(self.game.deck_id, 1)[0]
        self.game.trump_suit = trump_card['suit'].lower()  # Ensure this line executes
        self.game.save()

        players = self.game.player_set.all()
        cards = self.deck_api.draw_cards(self.game.deck_id, len(players) * 5)
        if len(cards) < len(players) * 5:
            raise ValueError(f"Insufficient cards drawn: {len(cards)}")
        for i, player in enumerate(players):
            player.hand = [card['code'] for card in cards[i*5:(i+1)*5]]
            player.save()
        
        print(f"Starting game: trump_suit={self.game.trump_suit}, current_turn={self.game.current_turn}")

    def play_card(self, player, card_code):
        if card_code in player.hand and self.game.current_turn == player.position:
            player.hand.remove(card_code)
            player.save()
            self.deck_api.add_to_pile(self.game.deck_id, "played_cards", [card_code])
            self.game.current_turn = (self.game.current_turn + 1) % 4
            self.game.save()
            return True
        return False