#!/usr/bin/env python3
"""
Azul Game - Main Flask Application
A simplified two-player Azul implementation: Human vs Computer AI
"""

from flask import Flask, abort, jsonify, redirect, render_template, request, url_for

from ai import AI_LEVELS
from engine import FLOOR_PENALTIES, PATTERN_LINE_SIZES, TILE_TYPES, WALL_PATTERN, GameState

app = Flask(__name__)
app.secret_key = 'azul_game_secret'

# Global game instance
game = GameState()
ai_level = 'normal'
move_log = []  # Moves and round results, oldest first

def play(move):
    """Make a move and record it, plus the round result if it ended the round"""
    player, round_num, row = game.current_player, game.round_num, move['target_row']
    placed = 0
    if row >= 0:
        space = PATTERN_LINE_SIZES[row] - len(game.players[player].pattern_lines[row])
        placed = min(move['count'], space)
    entry = {**move, 'type': 'move', 'round': round_num, 'player': player,
             'placed': placed, 'floor': move['count'] - placed,
             'token': move['source'] == 'center' and game.first_player_token}
    game.make_move(move)
    move_log.append(entry)
    if game.game_over or game.round_num != round_num:
        move_log.append({'type': 'round', 'round': round_num,
                         'scores': [p.score for p in game.players]})

# Flask Routes
@app.route('/')
def index():
    """Main game page"""
    # Which rows of the human's board each color may go in (-1 is the floor)
    valid_rows = {color: game.players[0].get_valid_moves(color, 1) for color in TILE_TYPES}
    return render_template('game.html', game=game, move_log=move_log, valid_rows=valid_rows,
                           wall_pattern=WALL_PATTERN, floor_penalties=FLOOR_PENALTIES,
                           ai_level=ai_level, ai_levels=list(AI_LEVELS))

@app.route('/new_game', methods=['POST'])
def new_game():
    """Start a new game"""
    global game, ai_level
    level = request.form.get('ai_level', ai_level)
    if level not in AI_LEVELS:
        abort(400, 'Unknown AI level')
    ai_level = level
    game = GameState()
    move_log.clear()
    return redirect(url_for('index'))

@app.route('/make_move', methods=['POST'])
def make_move():
    """Handle human player move"""
    if game.game_over or game.current_player != 0:
        return redirect(url_for('index'))
    
    source = request.form.get('source')
    color = request.form.get('color')
    try:
        source_idx = int(request.form['source_idx'])
        target_row = int(request.form['target_row'])
    except (KeyError, ValueError):
        abort(400, 'source_idx and target_row must be integers')
    
    # Find matching move
    moves = game.get_available_moves()
    for move in moves:
        if (move['source'] == source and move['source_idx'] == source_idx and 
            move['color'] == color and move['target_row'] == target_row):
            play(move)
            break
    
    return redirect(url_for('index'))

@app.route('/ai_move', methods=['POST'])
def ai_move():
    """Handle AI move"""
    if game.game_over or game.current_player != 1:
        return redirect(url_for('index'))
    
    ai_move = AI_LEVELS[ai_level].get_move(game)
    if ai_move:
        play(ai_move)
    
    return redirect(url_for('index'))

@app.route('/game_state')
def game_state():
    """API endpoint for game state (for AJAX updates)"""
    return jsonify({
        'current_player': game.current_player,
        'round_num': game.round_num,
        'game_over': game.game_over,
        'winner': game.winner,
        'scores': [p.score for p in game.players]
    })

if __name__ == '__main__':
    app.run(debug=True, host='127.0.0.1', port=5002)
