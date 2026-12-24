#!/usr/bin/env python3
"""Play two AI levels against each other and report which is stronger.

    python3 arena.py normal easy
    python3 arena.py normal easy --games 2000 --seed 5000

Each deal is played twice with the seats swapped, so neither AI gains from
going first or from the opening tiles.
"""

import argparse
import random
from statistics import mean, stdev

from ai import AI_LEVELS
from engine import GameState

MAX_MOVES = 1000


def play(first, second, seed):
    """Play one game and return the finished GameState"""
    random.seed(seed)
    game = GameState()
    for _ in range(MAX_MOVES):
        if game.game_over:
            return game
        ai = (first, second)[game.current_player]
        game.make_move(ai.get_move(game))
    raise RuntimeError(f'Game with seed {seed} did not finish')


def compare(ai_a, ai_b, games=1000, seed=0):
    """Play ai_a against ai_b and return the results from ai_a's side"""
    pairs, scores_a, scores_b = [], [], []
    wins = losses = shared = 0
    for deal in range(max(2, games // 2)):
        pair = 0.0
        for seat in (0, 1):  # ai_a's seat
            game = play(*((ai_a, ai_b) if seat == 0 else (ai_b, ai_a)), seed + deal)
            scores_a.append(game.players[seat].score)
            scores_b.append(game.players[1 - seat].score)
            if game.winner is None:
                shared += 1
                pair += 0.5
            elif game.winner == seat:
                wins += 1
                pair += 1
            else:
                losses += 1
        pairs.append(pair / 2)
    return {
        'games': 2 * len(pairs), 'wins': wins, 'losses': losses, 'shared': shared,
        'win_rate': mean(pairs),  # A shared win counts as half
        'margin': 1.96 * stdev(pairs) / len(pairs) ** 0.5,  # 95% confidence
        'score_a': mean(scores_a), 'score_b': mean(scores_b),
    }


def main():
    parser = argparse.ArgumentParser(description='Compare two Azul AI levels')
    parser.add_argument('a', choices=AI_LEVELS)
    parser.add_argument('b', choices=AI_LEVELS)
    parser.add_argument('--games', type=int, default=1000)
    parser.add_argument('--seed', type=int, default=0)
    args = parser.parse_args()

    r = compare(AI_LEVELS[args.a], AI_LEVELS[args.b], args.games, args.seed)
    print(f"{args.a} vs {args.b}: {r['games']} games")
    print(f"  {r['wins']} won, {r['losses']} lost, {r['shared']} shared")
    print(f"  win rate {r['win_rate']:.1%} (+/- {r['margin']:.1%})")
    print(f"  average score {r['score_a']:.1f} to {r['score_b']:.1f}")


if __name__ == '__main__':
    main()
