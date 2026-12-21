"""Just enough chess for the lab: play moves, know when a game is drawn, write moves for people.

The engines check the legality of their moves themselves. This module follows a game to apply the
rules that end it, and writes it in standard notation. It knows Chess960.
"""
from __future__ import annotations

STEPS = {"N": [(1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1), (-2, 1), (-1, 2)],
         "B": [(1, 1), (1, -1), (-1, 1), (-1, -1)], "R": [(1, 0), (-1, 0), (0, 1), (0, -1)]}
STEPS["Q"] = STEPS["K"] = STEPS["B"] + STEPS["R"]
Square = tuple[int, int]


def square(text: str) -> Square:
    return ord(text[0]) - 97, int(text[1]) - 1


def name(s: Square) -> str:
    return chr(97 + s[0]) + str(s[1] + 1)


class Board:
    """A position with its history. `at` holds the pieces by square, in the letters of a FEN."""

    def __init__(self, fen: str):
        rows, turn, rights, ep, *rest = fen.split()
        self.at: dict[Square, str] = {}
        for y, row in enumerate(rows.split("/")):
            x = 0
            for c in row:
                if c.isdigit():
                    x += int(c)
                else:
                    self.at[x, 7 - y] = c
                    x += 1
        self.white = turn == "w"
        self.ep = square(ep) if ep != "-" else None
        self.quiet = int(rest[0]) if rest else 0       # half moves since a capture or a pawn move
        self.number = int(rest[1]) if len(rest) > 1 else 1
        self.rooks: set[Square] = set()                # the rooks that may still castle
        for c in rights.replace("-", ""):
            y, side = (0, "K") if c.isupper() else (7, "k")
            king = next(s for s, p in self.at.items() if p == side)
            files = [s[0] for s, p in self.at.items() if s[1] == y and p == ("R" if c.isupper() else "r")]
            if c in "Kk":
                self.rooks.add((max(f for f in files if f > king[0]), y))
            elif c in "Qq":
                self.rooks.add((min(f for f in files if f < king[0]), y))
            else:
                self.rooks.add((ord(c.lower()) - 97, y))
        if self.ep and not self._can_take_en_passant():
            self.ep = None
        self.seen: dict[tuple, int] = {self._key(): 1}

    # ------------------------------------------------------------------ attacks and legality

    def own(self, piece: str) -> bool:
        return piece.isupper() == self.white

    def reaches(self, a: Square, b: Square) -> bool:
        """Whether the piece on a attacks b. For pawns only captures count."""
        piece, dx, dy = self.at[a], b[0] - a[0], b[1] - a[1]
        kind = piece.upper()
        if kind == "P":
            return abs(dx) == 1 and dy == (1 if piece.isupper() else -1)
        if kind in "NK":
            return (dx, dy) in STEPS[kind]
        step = ((dx > 0) - (dx < 0), (dy > 0) - (dy < 0))
        if (dx, dy) == (0, 0) or step not in STEPS[kind] or (dx and dy and abs(dx) != abs(dy)):
            return False
        x, y = a[0] + step[0], a[1] + step[1]
        while (x, y) != b:
            if (x, y) in self.at:
                return False
            x, y = x + step[0], y + step[1]
        return True

    def in_check(self, white: bool) -> bool:
        king = next(s for s, p in self.at.items() if p == ("K" if white else "k"))
        return any(p.isupper() != white and self.reaches(s, king) for s, p in self.at.items())

    def _after(self, a: Square, b: Square, promotion: str = "") -> dict[Square, str]:
        """The pieces after a move that is not castling."""
        at = dict(self.at)
        piece = at.pop(a)
        if piece in "Pp" and b == self.ep and a[0] != b[0]:
            at.pop((b[0], a[1]), None)
        at[b] = (promotion.upper() if piece.isupper() else promotion.lower()) if promotion else piece
        return at

    def legal(self, a: Square, b: Square) -> bool:
        """Whether a move that the piece can make leaves its king safe."""
        old, self.at = self.at, self._after(a, b)
        safe = not self.in_check(self.white)
        self.at = old
        return safe

    def _can_take_en_passant(self) -> bool:
        up = 1 if self.white else -1
        return any(self.at.get(a) == ("P" if self.white else "p") and self.legal(a, self.ep)
                   for a in ((self.ep[0] - 1, self.ep[1] - up), (self.ep[0] + 1, self.ep[1] - up)))

    def can_move(self) -> bool:
        """Whether the side to move has a legal move. Castling is left out: whoever may castle can
        also move the king or the rook, except in rare positions of Chess960."""
        for a, piece in list(self.at.items()):
            if not self.own(piece):
                continue
            if piece in "Pp":
                up = 1 if piece == "P" else -1
                targets = [(a[0] + d, a[1] + up) for d in (-1, 1)]
                targets = [b for b in targets if (b in self.at and not self.own(self.at[b])) or b == self.ep]
                if (a[0], a[1] + up) not in self.at:
                    targets.append((a[0], a[1] + up))
                    if a[1] == (1 if piece == "P" else 6) and (a[0], a[1] + 2 * up) not in self.at:
                        targets.append((a[0], a[1] + 2 * up))
            else:
                targets = [(x, y) for x in range(8) for y in range(8)
                           if not ((x, y) in self.at and self.own(self.at[x, y])) and self.reaches(a, (x, y))]
            if any(self.legal(a, b) for b in targets):
                return True
        return False

    # ------------------------------------------------------------------ playing

    def _castles(self, a: Square, b: Square) -> bool:
        target = self.at.get(b)
        return self.at[a] in "Kk" and (target is not None and self.own(target)
                                       or target is None and a[1] == b[1] and abs(b[0] - a[0]) == 2)

    def push(self, move: str) -> None:
        """Play a legal move, given as the engines write it."""
        a, b, promotion = square(move[:2]), square(move[2:4]), move[4:]
        piece = self.at[a]
        self.quiet += 1
        ep = None
        if self._castles(a, b):
            short = b[0] > a[0]
            rook = b if b in self.at else (7 if short else 0, a[1])
            king, tower = self.at.pop(a), self.at.pop(rook)
            self.at[6 if short else 2, a[1]] = king
            self.at[5 if short else 3, a[1]] = tower
        else:
            if piece in "Pp" or b in self.at:
                self.quiet = 0
            if piece in "Pp" and abs(b[1] - a[1]) == 2:
                ep = (a[0], (a[1] + b[1]) // 2)
            self.at = self._after(a, b, promotion)
        if self.rooks:
            self.rooks -= {a, b}
            if piece in "Kk":
                self.rooks = {r for r in self.rooks if r[1] != (0 if piece == "K" else 7)}
        self.number += not self.white
        self.white = not self.white
        self.ep = ep
        if ep and not self._can_take_en_passant():
            self.ep = None
        if self.quiet == 0:
            self.seen.clear()
        key = self._key()
        self.seen[key] = self.seen.get(key, 0) + 1

    def _key(self) -> tuple:
        return frozenset(self.at.items()), self.white, self.ep, frozenset(self.rooks)

    def fen(self) -> str:
        rows = []
        for y in range(7, -1, -1):
            row = "".join(self.at.get((x, y), " ") for x in range(8))
            for n in range(8, 0, -1):
                row = row.replace(" " * n, str(n))
            rows.append(row)
        rights = "".join(chr((65 if r[1] == 0 else 97) + r[0]) for r in sorted(self.rooks, key=lambda r: (r[1], -r[0])))
        return (f"{'/'.join(rows)} {'w' if self.white else 'b'} {rights or '-'} "
                f"{name(self.ep) if self.ep else '-'} {self.quiet} {self.number}")

    def drawn(self) -> str:
        """The rule that makes the position a draw, or nothing. Mate comes before the fifty moves."""
        if self.seen[self._key()] >= 3:
            return "threefold repetition"
        if self.quiet >= 100 and not (self.in_check(self.white) and not self.can_move()):
            return "fifty moves"
        if len(self.at) <= 4:
            rest = [(s, p.upper()) for s, p in self.at.items() if p not in "Kk"]
            if (not rest or len(rest) == 1 and rest[0][1] in "NB"
                    or [p for _, p in rest] == ["B", "B"] and len({p for p in self.at.values() if p in "Bb"}) == 2
                    and len({sum(s) % 2 for s, _ in rest}) == 1):
                return "insufficient material"
        return ""

    def san(self, move: str) -> str:
        """Play a move and return it in standard notation."""
        a, b, promotion = square(move[:2]), square(move[2:4]), move[4:]
        piece, target = self.at[a], self.at.get(b)
        kind = piece.upper()
        if self._castles(a, b):
            text = "O-O" if b[0] > a[0] else "O-O-O"
        else:
            if not self.own(piece) or target and self.own(target) or not self.legal(a, b) or kind != "P" and not self.reaches(a, b):
                raise ValueError(f"illegal move {move}")
            capture = target is not None or kind == "P" and a[0] != b[0]
            if kind == "P":
                text = (move[0] + "x" if capture else "") + name(b) + ("=" + promotion.upper() if promotion else "")
            else:
                rivals = [s for s, p in self.at.items() if p == piece and s != a and self.reaches(s, b) and self.legal(s, b)]
                text = kind
                if rivals:
                    if all(s[0] != a[0] for s in rivals):
                        text += move[0]
                    elif all(s[1] != a[1] for s in rivals):
                        text += move[1]
                    else:
                        text += move[:2]
                text += ("x" if capture else "") + name(b)
        self.push(move)
        if self.in_check(self.white):
            text += "+" if self.can_move() else "#"
        return text
