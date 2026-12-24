#!/usr/bin/env python3
"""
Azul Game - Main Flask Application
A simplified two-player Azul implementation: Human vs Computer AI
"""

from flask import Flask, abort, jsonify, redirect, render_template, request, url_for

from ai import AI_LEVELS
from engine import WALL_PATTERN, GameState

app = Flask(__name__)
app.secret_key = 'azul_game_secret'

# Global game instance
game = GameState()
ai_level = 'normal'

# Flask Routes
@app.route('/')
def index():
    """Main game page"""
    return render_template('game.html', game=game, enumerate=enumerate, WALL_PATTERN=WALL_PATTERN,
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
            game.make_move(move)
            break
    
    return redirect(url_for('index'))

@app.route('/ai_move', methods=['POST'])
def ai_move():
    """Handle AI move"""
    if game.game_over or game.current_player != 1:
        return redirect(url_for('index'))
    
    ai_move = AI_LEVELS[ai_level].get_move(game)
    if ai_move:
        game.make_move(ai_move)
    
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
