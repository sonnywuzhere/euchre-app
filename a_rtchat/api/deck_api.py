import requests

class DeckOfCardsAPI:
    BASE_URL = "https://deckofcardsapi.com/api/deck"

    @staticmethod
    def create_deck():
        response = requests.get(f"{DeckOfCardsAPI.BASE_URL}/new/shuffle/?deck_count=1")
        return response.json()

    @staticmethod
    def draw_cards(deck_id, count):
        response = requests.get(f"{DeckOfCardsAPI.BASE_URL}/{deck_id}/draw/?count={count}")
        return response.json()['cards']

    @staticmethod
    def add_to_pile(deck_id, pile_name, cards):
        card_codes = ",".join(cards)
        response = requests.get(f"{DeckOfCardsAPI.BASE_URL}/{deck_id}/pile/{pile_name}/add/?cards={card_codes}")
        return response.json()