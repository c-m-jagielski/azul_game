"""Computer players for Azul. Each one picks a move for whoever's turn it is."""

from typing import Dict, List, Optional

from engine import PATTERN_LINE_SIZES, WALL_PATTERN, GameState, PlayerBoard

FLOOR_PENALTY_TOTALS = [0, 1, 2, 4, 6, 8, 11, 14]  # Points lost with 0-7 tiles on the floor


class BaseAI:
    """Picks the available move with the highest score_move()"""

    @classmethod
    def score_move(cls, game_state: GameState, move: Dict) -> float:
        raise NotImplementedError

    @classmethod
    def get_move(cls, game_state: GameState) -> Optional[Dict]:
        """Get the best move, or None if there are no moves"""
        moves = game_state.get_available_moves()
        if not moves:
            return None
        return max(moves, key=lambda m: cls.score_move(game_state, m))


class SimpleAI(BaseAI):
    """Easy: likes finishing lines, but ignores tiles that overflow to the floor"""

    @classmethod
    def score_move(cls, game_state: GameState, move: Dict) -> float:
        player = game_state.players[game_state.current_player]
        score = 0.0

        # Reward wall placement score
        if move['target_row'] >= 0:
            row = move['target_row']
            color = move['color']
            col = WALL_PATTERN[row].index(color)
            score += game_state.calculate_tile_score(player, row, col)

        # Reward completing a pattern line this turn
        if move['target_row'] >= 0:
            current_fill = len(player.pattern_lines[move['target_row']])
            capacity = PATTERN_LINE_SIZES[move['target_row']]
            if current_fill + move['count'] >= capacity:
                score += 3.0

        # Penalize floor placement
        if move['target_row'] == -1:
            score -= 3.0

        # Weakly penalize taking from center (first player token cost)
        if move['source'] == 'center' and game_state.first_player_token:
            score -= 1.0

        return score


class NormalAI(BaseAI):
    """Normal: estimates how many points a move is worth to its own board.

    It does not consider what the opponent wants or will do next.
    """

    # Hand-picked. A tuning search gained under 2 points of win rate, so these stayed
    # simple. Check any change with arena.py.
    ROW_BONUS = 2.0       # Value of nearing a finished row,
    COLUMN_BONUS = 7.0    # column
    COLOR_BONUS = 10.0    # or color set
    PARTIAL_LINE = 0.5    # Share of a line's value credited before it is full
    MISSING_TILE = 0.15   # Cost per tile a line still needs
    FIRST_PLAYER = 0.5    # Value of starting the next round

    @classmethod
    def score_move(cls, game_state: GameState, move: Dict) -> float:
        player = game_state.players[game_state.current_player]
        row, count = move['target_row'], move['count']
        takes_token = move['source'] == 'center' and game_state.first_player_token
        score = cls.FIRST_PLAYER if takes_token else 0.0

        overflow = count
        if row >= 0:
            capacity = PATTERN_LINE_SIZES[row]
            filled = min(capacity, len(player.pattern_lines[row]) + count)
            overflow = len(player.pattern_lines[row]) + count - filled

            value = cls.wall_value(game_state, player, row, move['color'])
            if filled == capacity:
                score += value
            else:
                score += value * cls.PARTIAL_LINE * (filled / capacity) ** 2
                score -= cls.MISSING_TILE * (capacity - filled)

        on_floor = len(player.floor_line)
        return score - (cls.floor_penalty(on_floor + overflow + takes_token)
                        - cls.floor_penalty(on_floor))

    @staticmethod
    def floor_penalty(tiles: int) -> int:
        return FLOOR_PENALTY_TOTALS[min(tiles, 7)]

    @classmethod
    def wall_value(cls, game_state: GameState, player: PlayerBoard, row: int, color: str) -> float:
        """Points for this wall tile, plus progress toward the end-of-game bonuses"""
        col = WALL_PATTERN[row].index(color)
        board = PlayerBoard()
        board.wall = cls.wall_when_scored(player, row)
        points = game_state.calculate_tile_score(board, row, col)

        in_row = sum(board.wall[row])
        in_column = sum(board.wall[r][col] for r in range(5))
        in_color = sum(board.wall[r][WALL_PATTERN[r].index(color)] for r in range(5))
        return (points
                + cls.ROW_BONUS * (in_row / 5) ** 2
                + cls.COLUMN_BONUS * (in_column / 5) ** 2
                + cls.COLOR_BONUS * (in_color / 5) ** 2)

    @staticmethod
    def wall_when_scored(player: PlayerBoard, row: int) -> List[List[bool]]:
        """The wall when `row` is scored: full lines above it are placed first"""
        wall = [cells[:] for cells in player.wall]
        for r in range(row):
            line = player.pattern_lines[r]
            if len(line) == PATTERN_LINE_SIZES[r]:
                wall[r][WALL_PATTERN[r].index(line[0])] = True
        return wall


AI_LEVELS = {'easy': SimpleAI, 'normal': NormalAI}
