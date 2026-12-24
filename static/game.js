// Pick tiles, then pick a row. The server holds the rules and the game state:
// every move is posted to it, and the page is replaced with what it sends back.

const AI_DELAY_MS = 1000;
let selected = null;
let busy = false;

const board = () => document.getElementById('game');
const all = (selector) => board().querySelectorAll(selector);
const setStatus = (text) => { board().querySelector('#status').textContent = text; };

function sameTiles(a, b) {
    return a.color === b.color && a.source === b.source && a.sourceIdx === b.sourceIdx;
}

function clearSelection() {
    selected = null;
    all('.take').forEach((tile) => tile.setAttribute('aria-pressed', 'false'));
    all('.drop').forEach((drop) => { drop.hidden = true; });
    all('.preview').forEach((ghost) => ghost.remove());
    all('.label.cost').forEach((label) => {
        label.textContent = label.dataset.text;
        label.classList.remove('cost');
    });
}

function select(button, viaKeyboard) {
    const again = selected && sameTiles(selected, button.dataset);
    clearSelection();
    if (again) {
        setStatus('Your turn. Pick tiles from a factory or the center.');
        return;
    }
    selected = { ...button.dataset };
    all('.take').forEach((tile) => {
        tile.setAttribute('aria-pressed', String(sameTiles(selected, tile.dataset)));
    });
    JSON.parse(board().dataset.validRows)[selected.color].forEach((row) => showDrop(row, button));
    setStatus(`${selected.count} ${selected.color}: choose an outlined row or the floor.`);
    if (viaKeyboard) board().querySelector('.drop:not([hidden])').focus();
}

// Outline a row, preview the tiles in it, and show what the move would cost
function showDrop(row, button) {
    const drop = board().querySelector(`.drop[data-row="${row}"]`);
    const rowElement = drop.closest('.row');
    const count = Number(selected.count);
    let placed = 0;
    if (row >= 0) {
        const filled = Number(rowElement.dataset.filled);
        placed = Math.min(count, Number(rowElement.dataset.size) - filled);
        const cells = [...rowElement.querySelectorAll('.line .cell')].reverse();
        cells.slice(filled, filled + placed).forEach((cell) => {
            const ghost = button.querySelector('.tile').cloneNode(true);
            ghost.classList.add('preview');
            cell.append(ghost);
        });
    }

    const penalties = JSON.parse(board().dataset.penalties);
    const onFloor = Number(drop.closest('.board').querySelector('.floor').dataset.filled);
    const token = selected.source === 'center' && board().dataset.token === '1' ? 1 : 0;
    const added = penalties.slice(onFloor, onFloor + count - placed + token);
    const cost = added.reduce((sum, penalty) => sum + penalty, 0);
    if (cost) {
        const label = rowElement.querySelector('.label');
        label.dataset.text = label.textContent;
        label.textContent = `−${cost}`;
        label.classList.add('cost');
    }

    const place = row >= 0 ? `row ${row + 1}` : 'the floor';
    drop.setAttribute('aria-label', `Place in ${place}${cost ? `, costs ${cost}` : ''}`);
    drop.hidden = false;
}

async function post(url, fields = {}) {
    if (busy) return;
    busy = true;
    try {
        const response = await fetch(url, { method: 'POST', body: new URLSearchParams(fields) });
        if (!response.ok) throw new Error(`${url} returned ${response.status}`);
        const page = new DOMParser().parseFromString(await response.text(), 'text/html');
        const hadFocus = board().contains(document.activeElement);
        selected = null;
        board().replaceWith(page.getElementById('game'));
        if (hadFocus) (board().querySelector('#start-round') || board().querySelector('#table')).focus();
        queueComputer();
    } catch (error) {
        console.error(error);
        setStatus("The move didn't go through. Check that app.py is running, then reload the page.");
    } finally {
        busy = false;
    }
}

function queueComputer() {
    const { turn, over } = board().dataset;
    if (turn === '1' && over === '0' && !board().querySelector('#summary:not([hidden])')) {
        setTimeout(() => post('/ai_move'), AI_DELAY_MS);
    }
}

document.addEventListener('click', (event) => {
    const take = event.target.closest('.take');
    const drop = event.target.closest('.drop');
    if (busy) return;
    if (take) {
        select(take, event.detail === 0);
    } else if (drop && selected) {
        post('/make_move', {
            source: selected.source,
            source_idx: selected.sourceIdx,
            color: selected.color,
            target_row: drop.dataset.row,
        });
    } else if (event.target.closest('#start-round')) {
        board().querySelector('#summary').hidden = true;
        board().querySelector('#table').hidden = false;
        board().querySelector('#status-area').hidden = false;
        board().querySelector('#table').focus();
        queueComputer();
    }
});

document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && selected) {
        const button = [...all('.take')].find((tile) => sameTiles(selected, tile.dataset));
        select(button);
        button.focus();
    }
});

// Hovering one tile highlights every tile that would come with it
document.addEventListener('mouseover', (event) => {
    const take = event.target.closest('.take:not(:disabled)');
    all('.take').forEach((tile) => {
        tile.classList.toggle('hover', Boolean(take) && sameTiles(take.dataset, tile.dataset));
    });
});

queueComputer();
