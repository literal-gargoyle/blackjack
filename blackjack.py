#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Blackjack - Curses UI Edition

Based on solitare.py UI by @literal-gargoyle
Controls:
  Enter/Space ... Confirm selection
  H ............. Hit
  S ............. Stand
  Q ............. Quit game

"""

import os, sys, random, time, curses, locale

SUITS_UNICODE = ['♠', '♥', '♦', '♣']
SUITS_ASCII = ['S', 'H', 'D', 'C']
RANKS = ['A', '2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K']

class Card:
    def __init__(self, suit, rank):
        self.suit = suit  # 0..3
        self.rank = rank  # 0..12

    def color_red(self):
        return self.suit in (1,2) # hearts/diamonds

    def suit_char(self, ascii_only=False):
        return (SUITS_ASCII if ascii_only else SUITS_UNICODE)[self.suit]
    def rank_char(self):
        return RANKS[self.rank]

    def label(self, ascii_only=False):
        return f"{self.rank_char()}{self.suit_char(ascii_only)}"

    def value(self):
        if self.rank >= 9:  # J,Q,K
            return 10
        elif self.rank == 0:
            return 11
        else:
            return self.rank + 1

class Deck:
    def __init__(self):
        self.cards = []
        self.reset()
    def reset(self):
        self.cards = [Card(s, r) for s in range(4) for r in range(13)]
        random.shuffle(self.cards)
    def deal(self):
        return self.cards.pop() if self.cards else None

class Hand:
    def __init__(self):
        self.cards = []
    def add_card(self, card):
        self.cards.append(card)
    def get_value(self):
        value = 0
        aces = 0
        for card in self.cards:
            if card.rank == 0:
                aces += 1
                value += 11
            else:
                value += card.value()
        while value > 21 and aces > 0:
            value -= 10
            aces -= 1
        return value
    def is_bust(self):
        return self.get_value() > 21
    def is_blackjack(self):
        return len(self.cards) == 2 and self.get_value() == 21
    def clear(self):
        self.cards = []

class UI:
    def __init__(self, stdscr, ascii_only=False):
        self.stdscr = stdscr
        self.ascii_only = ascii_only or not self._supports_unicode()
        self.status_msg = ""
        self.bet_cursor = 0

    def _supports_unicode(self):
        try:
            enc = locale.getpreferredencoding(False) or "utf-8"
            "♠".encode(enc, errors="strict")
            return True
        except Exception:
            return False

    def init_colors(self):
        curses.start_color()
        curses.use_default_colors()
        curses.init_pair(1, curses.COLOR_WHITE, -1)
        curses.init_pair(2, curses.COLOR_RED, -1)
        curses.init_pair(3, curses.COLOR_YELLOW, -1)
        curses.init_pair(4, curses.COLOR_CYAN, -1)
        curses.init_pair(5, curses.COLOR_GREEN, -1)
        curses.init_pair(6, curses.COLOR_MAGENTA, -1)
        curses.init_pair(7, curses.COLOR_BLUE, -1)
        curses.init_pair(8, curses.COLOR_BLACK, curses.COLOR_WHITE)

    def get_card_size(self):
        # Scale card size based on terminal
        maxy, maxx = self.stdscr.getmaxyx()
        # Minimum: 3x5, Normal: 5x7, Large: 7x11
        if maxx >= 120 and maxy >= 35:
            return (11, 7)  # width, height
        elif maxx >= 80 and maxy >= 22:
            return (7, 5)
        else:
            return (5, 3)

    def draw_card(self, y, x, card, hidden=False):
        w, h = self.get_card_size()
        try:
            if hidden or card is None:
                # Hidden card, filled with ░
                top = "┌" + "░"*(w-2) + "┐"
                mid = ["│" + "░"*(w-2) + "│" for _ in range(h-2)]
                bot = "└" + "░"*(w-2) + "┘"
                lines = [top] + mid + [bot]
                for i, line in enumerate(lines):
                    self.stdscr.addstr(y+i, x, line, curses.color_pair(4))
                return
            label = card.label(self.ascii_only)
            color = curses.color_pair(2) if card.color_red() else curses.color_pair(1)
            # Build the card lines
            top = "┌" + "─"*(w-2) + "┐"
            mid = []
            mid.append("│" + f"{label:<{w-2}}" + "│")
            for k in range(h-4):
                mid.append("│" + " "*(w-2) + "│")
            mid.append("│" + f"{label:>{w-2}}" + "│")
            bot = "└" + "─"*(w-2) + "┘"
            lines = [top] + mid + [bot]
            for i, line in enumerate(lines):
                self.stdscr.addstr(y+i, x, line, color | (curses.A_BOLD if i==0 or i==h-1 else 0))
        except curses.error:
            pass

    def draw_hand(self, y, x, hand, hide_first=False):
        w, h = self.get_card_size()
        for i, card in enumerate(hand.cards):
            self.draw_card(y, x + i*(w+2), card, hidden=(hide_first and i==0))

    def draw_header(self, money, bet):
        maxy, maxx = self.stdscr.getmaxyx()
        title = "Blackjack - literal-gargoyle"
        try:
            self.stdscr.addstr(0, max(0, (maxx-len(title))//2), title, curses.color_pair(4) | curses.A_BOLD)
            stats = f"Money ${money}    Bet ${bet}    H=Hit  S=Stand  Q=Quit"
            self.stdscr.addstr(1, 2, stats, curses.color_pair(1))
            if self.status_msg:
                self.stdscr.addstr(2, 2, self.status_msg[:maxx-4], curses.color_pair(5))
        except curses.error:
            pass

    def draw_game(self, game, hide_dealer=True):
        self.stdscr.erase()
        self.draw_header(game.player_money, game.current_bet)
        y0 = 5
        x0 = 3
        w, h = self.get_card_size()
        # Dealer
        self.stdscr.addstr(y0, x0, "Dealer:", curses.color_pair(6) | curses.A_BOLD)
        self.draw_hand(y0+1, x0, game.dealer_hand, hide_first=hide_dealer)
        dv = game.dealer_hand.get_value() if not hide_dealer else (game.dealer_hand.cards[1].value() if len(game.dealer_hand.cards)>1 else 0)
        dv_str = f"Value: {dv}" if not hide_dealer else "Value: ???"
        self.stdscr.addstr(y0+1+h, x0, dv_str, curses.color_pair(1))
        # Player
        y1 = y0 + h + 4
        self.stdscr.addstr(y1, x0, "Player:", curses.color_pair(7) | curses.A_BOLD)
        self.draw_hand(y1+1, x0, game.player_hand, hide_first=False)
        pv = game.player_hand.get_value()
        pv_str = f"Value: {pv}"
        if game.player_hand.is_blackjack():
            pv_str += " ⭐ BLACKJACK!"
        elif game.player_hand.is_bust():
            pv_str += " 💥 BUST!"
        self.stdscr.addstr(y1+1+h, x0, pv_str, curses.color_pair(1))
        self.stdscr.refresh()

    def show_bet_menu(self, game):
        # Int input for bet, curses style
        bet = ""
        min_bet = 1
        max_bet = game.player_money
        while True:
            self.stdscr.erase()
            self.draw_header(game.player_money, bet if bet else 0)
            msg = "Place your bet (Type an integer, Enter to confirm, Q to quit)"
            self.stdscr.addstr(8, 6, msg, curses.color_pair(3) | curses.A_BOLD)
            bet_str = f"${bet}" if bet else ""
            self.stdscr.addstr(12, 12, bet_str, curses.color_pair(5) | curses.A_BOLD)
            self.stdscr.refresh()
            ch = self.stdscr.getch()
            if ch in (ord('q'), ord('Q')):
                return 0
            elif ch in (10,13, ord(' ')):
                try:
                    bet_val = int(bet)
                    if min_bet <= bet_val <= max_bet:
                        return bet_val
                    else:
                        self.status_msg = f"Bet must be ${min_bet} to ${max_bet}"
                        bet = ""
                except Exception:
                    self.status_msg = "Please enter a valid integer"
                    bet = ""
            elif ch in range(ord('0'), ord('9')+1):
                if len(bet) < 8:
                    bet += chr(ch)
            elif ch in (curses.KEY_BACKSPACE, 127, 8):
                bet = bet[:-1]

    def show_result(self, result_msg, game):
        # Show result, wait for key
        self.stdscr.erase()
        self.draw_header(game.player_money, game.current_bet)
        self.stdscr.addstr(10, 6, result_msg, curses.color_pair(3) | curses.A_BOLD)
        self.stdscr.addstr(12, 6, "Press any key to continue...", curses.color_pair(1))
        self.stdscr.refresh()
        self.stdscr.getch()

class BlackjackGame:
    def __init__(self, stdscr):
        self.stdscr = stdscr
        self.ui = UI(stdscr)
        self.ui.init_colors()
        self.deck = Deck()
        self.player_hand = Hand()
        self.dealer_hand = Hand()
        self.player_money = 1000
        self.current_bet = 0

    def deal_initial(self):
        self.player_hand.clear()
        self.dealer_hand.clear()
        if len(self.deck.cards) < 10:
            self.deck.reset()
        for _ in range(2):
            self.player_hand.add_card(self.deck.deal())
            self.dealer_hand.add_card(self.deck.deal())

    def player_turn(self):
        while True:
            self.ui.draw_game(self, hide_dealer=True)
            if self.player_hand.is_bust():
                self.ui.status_msg = "BUST! You lose!"
                time.sleep(1)
                return False
            if self.player_hand.is_blackjack():
                self.ui.status_msg = "BLACKJACK!"
                time.sleep(1)
                return True
            self.ui.status_msg = "Your turn: H=Hit, S=Stand"
            self.ui.draw_game(self, hide_dealer=True)
            ch = self.stdscr.getch()
            if ch in (ord('h'), ord('H')):
                self.player_hand.add_card(self.deck.deal())
            elif ch in (ord('s'), ord('S')):
                return True
            elif ch in (ord('q'), ord('Q')):
                return None

    def dealer_turn(self):
        self.ui.draw_game(self, hide_dealer=False)
        time.sleep(1)
        while self.dealer_hand.get_value() < 17:
            self.dealer_hand.add_card(self.deck.deal())
            self.ui.draw_game(self, hide_dealer=False)
            time.sleep(0.8)
        if self.dealer_hand.is_bust():
            self.ui.status_msg = "Dealer busts! You win!"
            time.sleep(1)
            return False
        else:
            self.ui.status_msg = "Dealer stands."
            time.sleep(1)
            return True

    def round_result(self):
        pv = self.player_hand.get_value()
        dv = self.dealer_hand.get_value()
        result_msg = ""
        if self.player_hand.is_blackjack() and not self.dealer_hand.is_blackjack():
            win_amt = int(self.current_bet * 1.5)
            self.player_money += win_amt
            result_msg = f"⭐ BLACKJACK! You win ${win_amt}!"
        elif self.dealer_hand.is_blackjack() and not self.player_hand.is_blackjack():
            self.player_money -= self.current_bet
            result_msg = f"🃏 Dealer blackjack! You lose ${self.current_bet}!"
        elif self.player_hand.is_bust():
            self.player_money -= self.current_bet
            result_msg = f"BUST! You lose ${self.current_bet}!"
        elif self.dealer_hand.is_bust():
            self.player_money += self.current_bet
            result_msg = f"Dealer busts! You win ${self.current_bet}!"
        elif pv > dv:
            self.player_money += self.current_bet
            result_msg = f"You win! +${self.current_bet}"
        elif pv < dv:
            self.player_money -= self.current_bet
            result_msg = f"Dealer wins! -${self.current_bet}"
        else:
            result_msg = "Push! Bet returned."
        self.ui.show_result(result_msg, self)

    def play_round(self):
        # Bet menu
        self.current_bet = self.ui.show_bet_menu(self)
        if self.current_bet == 0:
            return False
        self.deal_initial()
        turn_result = self.player_turn()
        if turn_result is None:  # Quit
            return False
        if not turn_result:  # Busted
            self.round_result()
            return True
        # Dealer
        self.dealer_turn()
        self.round_result()
        return True

    def play(self):
        while self.player_money > 0:
            if not self.play_round():
                break
        self.ui.show_result(f"Game over! Final money: ${self.player_money}", self)

def main(stdscr):
    game = BlackjackGame(stdscr)
    game.play()

if __name__ == "__main__":
    curses.wrapper(main)