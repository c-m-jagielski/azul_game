import random
import unittest
from unittest import mock

import app as web
import engine
from ai import AI_LEVELS, NormalAI, SimpleAI
from arena import compare
from engine import GameState, PlayerBoard


def take(source, color, row, source_idx=0):
    return {'source': source, 'source_idx': source_idx, 'color': color, 'target_row': row}


def game_with(factories, center, current_player=0):
    game = GameState()
    game.factories = factories + [[] for _ in range(5 - len(factories))]
    game.center = center
    game.current_player = current_player
    return game


class TurnOrder(unittest.TestCase):
    def test_taking_token_passes_the_turn(self):
        for player in (0, 1):
            game = game_with([['red'] * 4], ['blue'], player)
            game.make_move(take('center', 'blue', 0))
            self.assertEqual(game.current_player, 1 - player)
            self.assertIn('first_player', game.players[player].floor_line)

    def test_token_holder_starts_next_round(self):
        for holder in (0, 1):
            # The other player ends the round
            game = game_with([['red'] * 4], ['blue'], holder)
            game.make_move(take('center', 'blue', 0))
            game.make_move(take('factory', 'red', 3))
            self.assertEqual((game.round_num, game.current_player), (2, holder))

            # The token holder ends the round
            game = game_with([], ['blue'], holder)
            game.make_move(take('center', 'blue', 0))
            self.assertEqual((game.round_num, game.current_player), (2, holder))


class Scoring(unittest.TestCase):
    def score(self, placed, row, col):
        board = PlayerBoard()
        for r, c in placed + [(row, col)]:
            board.wall[r][c] = True
        return GameState().calculate_tile_score(board, row, col)

    def test_tile_score(self):
        self.assertEqual(self.score([], 2, 2), 1)
        self.assertEqual(self.score([(0, 0)], 2, 2), 1)
        self.assertEqual(self.score([(2, 0), (2, 1)], 2, 2), 3)
        self.assertEqual(self.score([(1, 2), (3, 2)], 2, 2), 3)
        self.assertEqual(self.score([(2, 1), (1, 2)], 2, 2), 4)
        self.assertEqual(self.score([(2, 0), (2, 1), (2, 3), (1, 2), (3, 2)], 2, 2), 7)


class Winner(unittest.TestCase):
    def finish(self, scores, rows):
        game = GameState()
        for player, score, row_count in zip(game.players, scores, rows):
            player.score = score
            for r in range(row_count):
                player.wall[r] = [True] * 5
        game.final_scoring()
        return game.winner

    def test_winner(self):
        self.assertEqual(self.finish((10, 5), (0, 0)), 0)
        self.assertEqual(self.finish((5, 10), (0, 0)), 1)
        # Each finished row adds 2, so these tie on points
        self.assertEqual(self.finish((12, 10), (0, 1)), 1)
        self.assertEqual(self.finish((10, 12), (1, 0)), 0)
        self.assertIsNone(self.finish((10, 10), (1, 1)))


class Placement(unittest.TestCase):
    def test_one_pattern_line_per_color_switch(self):
        board = PlayerBoard()
        board.place_tiles(1, 'blue', 1)
        with mock.patch.object(engine, 'ONE_PATTERN_LINE_PER_COLOR', True):
            self.assertEqual(board.get_valid_moves('blue', 1), [1, -1])
        with mock.patch.object(engine, 'ONE_PATTERN_LINE_PER_COLOR', False):
            self.assertEqual(board.get_valid_moves('blue', 1), [0, 1, 2, 3, 4, -1])


class ComputerPlayers(unittest.TestCase):
    def test_same_choice_from_either_seat(self):
        for ai in AI_LEVELS.values():
            random.seed(1)
            game = GameState()
            game.players[0].place_tiles(2, 'red', 2)
            game.players[1].place_tiles(4, 'blue', 3)
            as_first = ai.get_move(game)
            game.players.reverse()
            game.current_player = 1
            self.assertEqual(ai.get_move(game), as_first)

    def test_normal_avoids_overflow(self):
        game = game_with([['blue'] * 4], [])
        self.assertEqual(NormalAI.get_move(game)['target_row'], 3)
        self.assertEqual(SimpleAI.get_move(game)['target_row'], 0)

    def test_normal_beats_easy(self):
        self.assertGreater(compare(NormalAI, SimpleAI, games=200)['win_rate'], 0.55)


class FullGames(unittest.TestCase):
    def test_games_finish_with_all_tiles_accounted_for(self):
        for seed in range(50):
            random.seed(seed)
            game = GameState()
            for _ in range(500):
                if game.game_over:
                    break
                round_num, player = game.round_num, game.current_player
                if player == 1:
                    move = SimpleAI.get_move(game)
                else:
                    move = random.choice(game.get_available_moves())
                game.make_move(move)
                if not game.game_over and game.round_num == round_num:
                    self.assertEqual(game.current_player, 1 - player)
                self.assertEqual(self.count_tiles(game), 100)
            self.assertTrue(game.game_over)

    def count_tiles(self, game):
        total = len(game.tile_bag) + len(game.discard_pile) + len(game.center)
        total += sum(map(len, game.factories))
        for player in game.players:
            total += sum(map(len, player.pattern_lines)) + sum(map(sum, player.wall))
            total += sum(tile != 'first_player' for tile in player.floor_line)
        return total


class Routes(unittest.TestCase):
    def setUp(self):
        web.game = GameState()
        web.ai_level = 'normal'
        web.move_log.clear()
        self.client = web.app.test_client()

    def test_page_and_moves(self):
        self.assertEqual(self.client.get('/').status_code, 200)
        color = web.game.factories[0][0]
        self.client.post('/make_move', data=take('factory', color, 4))
        self.assertEqual(web.game.current_player, 1)
        self.client.post('/ai_move')
        self.assertEqual(web.game.current_player, 0)
        self.assertEqual(self.client.get('/').status_code, 200)

    def test_choose_ai_level(self):
        self.client.post('/new_game', data={'ai_level': 'easy'})
        self.assertEqual(web.ai_level, 'easy')
        self.assertIn('Computer (Easy)', self.client.get('/').get_data(as_text=True))
        self.client.post('/new_game')  # Keeps the current level
        self.assertEqual(web.ai_level, 'easy')
        self.assertEqual(self.client.post('/new_game', data={'ai_level': 'x'}).status_code, 400)

    def test_malformed_move_is_rejected(self):
        for data in ({}, {'source_idx': '0'}, {'source_idx': 'x', 'target_row': '0'}):
            self.assertEqual(self.client.post('/make_move', data=data).status_code, 400)
        self.assertEqual(web.game.current_player, 0)

    def test_log_records_overflow_and_round_result(self):
        web.game = game_with([['red'] * 4], ['blue'])
        self.client.post('/make_move', data=take('factory', 'red', 1))
        self.client.post('/ai_move')
        first, second, result = web.move_log
        self.assertEqual((first['player'], first['placed'], first['floor'], first['token']),
                         (0, 2, 2, False))
        self.assertEqual((second['player'], second['token']), (1, True))
        self.assertEqual((result['type'], result['round']), ('round', 1))
        self.assertEqual(web.game.round_scores[0],
                         {'placed': [{'row': 1, 'col': 3, 'points': 1}], 'penalty': 2})
        self.assertIn('Start round 2', self.client.get('/').get_data(as_text=True))
        self.client.post('/new_game')
        self.assertEqual(web.move_log, [])

    def test_shared_victory_page(self):
        web.game.game_over = True
        self.assertIn("It's a tie", self.client.get('/').get_data(as_text=True))


if __name__ == '__main__':
    unittest.main()
