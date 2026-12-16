// tetris.js - 60 FPS HTML5 Canvas Tetris Engine untuk Smart Gesture Tetris Console.

(() => {
  const COLS = 10;
  const ROWS = 20;
  const BLOCK = 30;
  const DANGER_ROW = 5; // Baris 0..4 terisi = tumpukan >75% tinggi papan

  const SHAPES = {
    I: [
      [0, 0, 0, 0],
      [1, 1, 1, 1],
      [0, 0, 0, 0],
      [0, 0, 0, 0],
    ],
    J: [
      [1, 0, 0],
      [1, 1, 1],
      [0, 0, 0],
    ],
    L: [
      [0, 0, 1],
      [1, 1, 1],
      [0, 0, 0],
    ],
    O: [
      [1, 1],
      [1, 1],
    ],
    S: [
      [0, 1, 1],
      [1, 1, 0],
      [0, 0, 0],
    ],
    T: [
      [0, 1, 0],
      [1, 1, 1],
      [0, 0, 0],
    ],
    Z: [
      [1, 1, 0],
      [0, 1, 1],
      [0, 0, 0],
    ],
  };

  const COLORS = {
    I: "#38bdf8",
    J: "#6366f1",
    L: "#fb923c",
    O: "#facc15",
    S: "#34d399",
    T: "#c084fc",
    Z: "#f87171",
  };

  const SCORE_TABLE = [0, 100, 300, 500, 800];

  class TetrisGame {
    constructor(boardCanvas, nextCanvas, onStateChange) {
      this.ctx = boardCanvas.getContext("2d");
      this.nextCtx = nextCanvas.getContext("2d");
      this.onStateChange = onStateChange || (() => { });

      this.status = "READY"; // READY | PLAYING | PAUSED | GAMEOVER
      this.board = this._emptyBoard();
      this.bag = [];
      this.current = null;
      this.next = null;
      this.score = 0;
      this.lines = 0;
      this.level = 1;
      this.danger = false;

      this._dropCounter = 0;
      this._lastTime = 0;

      this._render();
      requestAnimationFrame((t) => this._loop(t));
    }

    _emptyBoard() {
      return Array.from({ length: ROWS }, () => Array(COLS).fill(null));
    }

    _drawFromBag() {
      if (this.bag.length === 0) {
        this.bag = Object.keys(SHAPES);
        for (let i = this.bag.length - 1; i > 0; i--) {
          const j = Math.floor(Math.random() * (i + 1));
          [this.bag[i], this.bag[j]] = [this.bag[j], this.bag[i]];
        }
      }
      const type = this.bag.pop();
      const matrix = SHAPES[type].map((r) => r.slice());
      return {
        type,
        matrix,
        x: Math.floor((COLS - matrix[0].length) / 2),
        y: 0,
      };
    }

    _dropIntervalMs() {
      return Math.max(140, 820 - (this.level - 1) * 70);
    }

    startNew() {
      this.board = this._emptyBoard();
      this.bag = [];
      this.score = 0;
      this.lines = 0;
      this.level = 1;
      this.danger = false;
      this.status = "PLAYING";
      this.next = this._drawFromBag();
      this._spawn();
      this._dropCounter = 0;
      this._notify("START");
    }

    togglePause() {
      if (this.status === "READY" || this.status === "GAMEOVER") {
        this.startNew();
        return;
      }
      if (this.status === "PLAYING") {
        this.status = "PAUSED";
        this._notify("PAUSE");
      } else if (this.status === "PAUSED") {
        this.status = "PLAYING";
        this._lastTime = performance.now();
        this._notify("RESUME");
      }
    }

    handleAction(action) {
      if (action === "TOGGLE_PAUSE") {
        this.togglePause();
        return;
      }
      if (action === "RESTART") {
        this.startNew();
        return;
      }
      if (this.status !== "PLAYING" || !this.current) return;

      if (action === "LEFT") this._move(-1, 0);
      else if (action === "RIGHT") this._move(1, 0);
      else if (action === "ROTATE") this._rotate();
      else if (action === "SOFT_DROP") {
        if (this._move(0, 1)) this.score += 1;
        this._dropCounter = 0;
      } else if (action === "HARD_DROP") {
        let dist = 0;
        while (this._move(0, 1)) dist++;
        this.score += dist * 2;
        this._lockAndAdvance();
      }
    }

    _collides(matrix, offsetX, offsetY) {
      for (let r = 0; r < matrix.length; r++) {
        for (let c = 0; c < matrix[r].length; c++) {
          if (!matrix[r][c]) continue;
          const x = offsetX + c;
          const y = offsetY + r;
          if (x < 0 || x >= COLS || y >= ROWS) return true;
          if (y >= 0 && this.board[y][x]) return true;
        }
      }
      return false;
    }

    _move(dx, dy) {
      if (!this._collides(this.current.matrix, this.current.x + dx, this.current.y + dy)) {
        this.current.x += dx;
        this.current.y += dy;
        return true;
      }
      return false;
    }

    _rotate() {
      const m = this.current.matrix;
      const rotated = m[0].map((_, idx) => m.map((row) => row[idx]).reverse());
      // Simple wall-kick offsets agar rotasi dekat pinggir tetap lancar
      for (const kick of [0, -1, 1, -2, 2]) {
        if (!this._collides(rotated, this.current.x + kick, this.current.y)) {
          this.current.matrix = rotated;
          this.current.x += kick;
          return true;
        }
      }
      return false;
    }

    _spawn() {
      this.current = this.next || this._drawFromBag();
      this.next = this._drawFromBag();
      this.current.x = Math.floor((COLS - this.current.matrix[0].length) / 2);
      this.current.y = 0;
      if (this._collides(this.current.matrix, this.current.x, this.current.y)) {
        this.status = "GAMEOVER";
        this._notify("GAMEOVER");
      }
      this._renderNext();
    }

    _lockAndAdvance() {
      const { matrix, x, y, type } = this.current;
      for (let r = 0; r < matrix.length; r++) {
        for (let c = 0; c < matrix[r].length; c++) {
          if (matrix[r][c] && y + r >= 0 && y + r < ROWS) {
            this.board[y + r][x + c] = type;
          }
        }
      }

      // Cek baris penuh
      let cleared = 0;
      for (let r = ROWS - 1; r >= 0; r--) {
        if (this.board[r].every((cell) => cell !== null)) {
          this.board.splice(r, 1);
          this.board.unshift(Array(COLS).fill(null));
          cleared++;
          r++;
        }
      }

      if (cleared > 0) {
        this.lines += cleared;
        this.score += (SCORE_TABLE[cleared] || 800) * this.level;
        this.level = Math.floor(this.lines / 10) + 1;
        this._notify("LINE_CLEAR");
      }

      // Cek zona bahaya (>75% tinggi papan)
      const nowDanger = this.board.slice(0, DANGER_ROW).some((row) => row.some((c) => c !== null));
      if (nowDanger !== this.danger) {
        this.danger = nowDanger;
        this._notify(nowDanger ? "DANGER_ON" : "DANGER_OFF");
      } else if (cleared === 0) {
        this._notify("SYNC");
      }

      this._spawn();
    }

    _ghostY() {
      let gy = this.current.y;
      while (!this._collides(this.current.matrix, this.current.x, gy + 1)) {
        gy++;
      }
      return gy;
    }

    _notify(event) {
      this.onStateChange({
        event,
        status: this.status,
        score: this.score,
        lines: this.lines,
        level: this.level,
        danger: this.danger,
      });
    }

    _loop(time) {
      const delta = this._lastTime ? time - this._lastTime : 0;
      this._lastTime = time;

      if (this.status === "PLAYING" && this.current) {
        this._dropCounter += delta;
        if (this._dropCounter >= this._dropIntervalMs()) {
          if (!this._move(0, 1)) {
            this._lockAndAdvance();
          }
          this._dropCounter = 0;
        }
      }

      this._render();
      requestAnimationFrame((t) => this._loop(t));
    }

    _drawCell(ctx, x, y, size, color, ghost = false) {
      const px = x * size;
      const py = y * size;
      if (ghost) {
        ctx.strokeStyle = color;
        ctx.lineWidth = 1.5;
        ctx.strokeRect(px + 2, py + 2, size - 4, size - 4);
        return;
      }
      ctx.fillStyle = color;
      ctx.fillRect(px + 1, py + 1, size - 2, size - 2);
      ctx.fillStyle = "rgba(255,255,255,0.18)";
      ctx.fillRect(px + 2, py + 2, size - 4, 4);
    }

    _render() {
      const ctx = this.ctx;
      ctx.fillStyle = "#020617";
      ctx.fillRect(0, 0, COLS * BLOCK, ROWS * BLOCK);

      // Garis grid tipis + garis batas bahaya (75%)
      ctx.strokeStyle = "rgba(148, 163, 184, 0.08)";
      ctx.lineWidth = 1;
      for (let c = 1; c < COLS; c++) {
        ctx.beginPath();
        ctx.moveTo(c * BLOCK, 0);
        ctx.lineTo(c * BLOCK, ROWS * BLOCK);
        ctx.stroke();
      }
      for (let r = 1; r < ROWS; r++) {
        ctx.beginPath();
        ctx.moveTo(0, r * BLOCK);
        ctx.lineTo(COLS * BLOCK, r * BLOCK);
        ctx.stroke();
      }
      ctx.strokeStyle = "rgba(239, 68, 68, 0.35)";
      ctx.setLineDash([5, 4]);
      ctx.beginPath();
      ctx.moveTo(0, DANGER_ROW * BLOCK);
      ctx.lineTo(COLS * BLOCK, DANGER_ROW * BLOCK);
      ctx.stroke();
      ctx.setLineDash([]);

      // Balok terkunci
      for (let r = 0; r < ROWS; r++) {
        for (let c = 0; c < COLS; c++) {
          const type = this.board[r][c];
          if (type) this._drawCell(ctx, c, r, BLOCK, COLORS[type]);
        }
      }

      // Ghost piece & balok aktif
      if (this.current && this.status !== "READY") {
        const gy = this._ghostY();
        const { matrix, x, y, type } = this.current;
        for (let r = 0; r < matrix.length; r++) {
          for (let c = 0; c < matrix[r].length; c++) {
            if (!matrix[r][c]) continue;
            if (gy + r >= 0) this._drawCell(ctx, x + c, gy + r, BLOCK, COLORS[type], true);
            if (y + r >= 0) this._drawCell(ctx, x + c, y + r, BLOCK, COLORS[type], false);
          }
        }
      }
    }

    _renderNext() {
      const ctx = this.nextCtx;
      ctx.fillStyle = "#020617";
      ctx.fillRect(0, 0, ctx.canvas.width, ctx.canvas.height);
      if (!this.next) return;

      const size = 22;
      const m = this.next.matrix;
      const offsetX = Math.floor((ctx.canvas.width - m[0].length * size) / 2);
      const offsetY = Math.floor((ctx.canvas.height - m.length * size) / 2);
      for (let r = 0; r < m.length; r++) {
        for (let c = 0; c < m[r].length; c++) {
          if (!m[r][c]) continue;
          ctx.fillStyle = COLORS[this.next.type];
          ctx.fillRect(offsetX + c * size + 1, offsetY + r * size + 1, size - 2, size - 2);
        }
      }
    }
  }

  window.TetrisGame = TetrisGame;
})();
