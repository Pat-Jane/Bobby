/*
  Bobby, a UCI chess engine derived from Stockfish
  Copyright (C) 2004-2026 The Stockfish developers (see AUTHORS file)
  Copyright (C) 2026 The Bobby developers (see AUTHORS file)

  Bobby is free software: you can redistribute it and/or modify
  it under the terms of the GNU General Public License as published by
  the Free Software Foundation, either version 3 of the License, or
  (at your option) any later version.

  Bobby is distributed in the hope that it will be useful,
  but WITHOUT ANY WARRANTY; without even the implied warranty of
  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
  GNU General Public License for more details.

  You should have received a copy of the GNU General Public License
  along with this program.  If not, see <http://www.gnu.org/licenses/>.
*/

#ifndef ADAPTIVE_H_INCLUDED
#define ADAPTIVE_H_INCLUDED

#include <algorithm>
#include <cmath>

#include "bitboard.h"
#include "types.h"

// Budget-adaptive search
//
// Stockfish uses one set of search constants for every time control and tunes it at very
// long ones (60+0.6 on eight threads). Some of these tunes lost a little in short games, as
// their commit messages show, and were accepted for what they gain in long ones.
//
// Bobby can keep both. Every parameter below has a "shallow" value, used while the search is
// small, and a "deep" value, which is always the upstream constant. At the start of each
// iteration the two are blended according to the logarithm of the number of nodes searched
// so far. From DeepNodes on, all values are upstream's.
//
// A shallow value differs only where games have shown that it should. Parameters whose two
// values are equal are compile-time constants and cost nothing.

namespace Stockfish::Adaptive {

// name, shallow, deep (upstream), minimum, maximum. The last two only bound tuning.
#define ADAPTIVE_PARAMS(X) \
    /* reductions */ \
    X(redOffset, 961, 961, 0, 2400) \
    X(redImproving, 193, 193, 0, 500) \
    X(redScale, 1024, 1024, 600, 1500) \
    X(redPv, 532, 532, -500, 2000) \
    X(ttPvPrune, 958, 958, -1000, 2500) \
    X(ttPvLmr, 2230, 2230, 0, 5000) \
    X(ttPvLmrPv, 986, 986, -500, 2500) \
    X(ttPvLmrValue, 889, 889, -500, 2500) \
    X(ttPvLmrDepth, 834, 834, -500, 2500) \
    X(ttPvLmrCut, 933, 933, -500, 2500) \
    X(lmrOffset, 696, 696, -1000, 2500) \
    X(lmrMoveCount, 70, 70, 0, 200) \
    X(lmrCut, 4267, 4267, 1500, 7000) \
    X(lmrCutNoTt, 1031, 1031, -500, 3000) \
    X(lmrTtCapture, 1057, 1057, -500, 3000) \
    X(lmrCutoff, 257, 257, -500, 1500) \
    X(lmrTtMove, 1909, 1909, 0, 4000) \
    X(lmrStat, 429, 429, 100, 900) \
    X(fullNoTt, 1244, 1244, -500, 3000) \
    X(fullReduce, 5114, 5114, 2500, 9000) \
    X(deeper, 58, 58, 0, 160) \
    X(shallower, 8, 8, -10, 40) \
    X(shallowerTwo, 0, 0, -10, 24) \
    X(lmrCorr, 25622, 25622, 8000, 100000) \
    X(lmrCutoffMany, 1061, 1061, -500, 3500) \
    X(lmrCutoffAll, 1154, 1154, -500, 3500) \
    X(statCapture, 973, 973, 300, 2500) \
    X(statMain, 2236, 2236, 500, 5000) \
    X(fullReduceTwo, 5309, 5309, 2000, 12000) \
    /* pruning in the moves loop */ \
    X(lmpBase, 3, 3, 0, 12) \
    X(lmpScale, 1024, 1024, 500, 2000) \
    X(captFutBase, 234, 234, 60, 480) \
    X(captFutDepth, 238, 238, 80, 480) \
    X(captSee, 173, 173, 60, 340) \
    X(histPrune, 4346, 4346, 1500, 9000) \
    X(histLmr, 1024, 1024, 300, 2200) \
    X(quietFutBase, 152, 152, -50, 400) \
    X(quietFutDepth, 112, 112, 40, 240) \
    X(quietFutAlpha, 86, 86, -40, 240) \
    X(quietSee, 25, 25, 5, 60) \
    X(captFutHist, 117, 117, 0, 400) \
    X(pruneMain, 69, 69, 0, 220) \
    /* singular extensions */ \
    X(singBeta, 947, 947, 300, 2200) \
    X(singBetaTtPv, 970, 970, 0, 2400) \
    X(doubleBase, -2, -2, -60, 120) \
    X(doublePv, 191, 191, 0, 480) \
    X(doubleQuiet, 161, 161, 0, 400) \
    X(tripleBase, 70, 70, -40, 280) \
    X(triplePv, 267, 267, 0, 600) \
    X(tripleQuiet, 198, 198, 0, 480) \
    X(singDepth, 6, 6, 3, 10) \
    X(extCorr, 201447, 201447, 60000, 800000) \
    X(doubleTtHist, 383, 383, 0, 1200) \
    X(doublePly, 37, 37, -40, 160) \
    X(tripleTtPv, 79, 79, -40, 300) \
    X(triplePly, 42, 42, -40, 160) \
    /* node level pruning */ \
    X(razor, 339, 339, 120, 700) \
    X(rfpBase, 45, 45, 10, 110) \
    X(rfpCap, 87, 87, 40, 180) \
    X(rfpNoTt, 20, 20, -10, 60) \
    X(rfpImproving, 2790, 2790, 800, 5000) \
    X(nmpDepth, 14, 14, 0, 40) \
    X(nmpBase, 300, 368, 100, 700) \
    X(nmpNear, 57, 57, 0, 160) \
    X(nmpReduce, 7168, 7168, 3072, 11264) \
    X(nmpEvalDiv, 261, 261, 100, 600) \
    X(probCut, 242, 242, 130, 440) \
    X(probCutMin, 3, 3, 2, 8) \
    X(ttCutDepth, 4, 4, 0, 5) \
    X(iirCut, 6, 6, 1, 12) \
    X(iirCutTwo, 99, 99, 1, 99) \
    X(iirPv, 6, 6, 1, 12) \
    X(iirPvTwo, 99, 99, 1, 99) \
    X(iirUpper, 99, 99, 1, 99) \
    X(hindsight, 166, 166, 40, 400) \
    X(hindsightUp, 3, 3, 1, 8) \
    X(recordExt, 1, 1, 0, 1) \
    X(qsFutility, 316, 316, 100, 560) \
    X(qsSee, 74, 74, 0, 200) \
    X(aspiration, 5, 5, 3, 20) \
    X(aspGrow, 49, 49, 44, 160) \
    X(alphaReduce, 3, 3, 0, 5) \
    X(rfpWorsening, 316, 316, 0, 1200) \
    X(rfpCorr, 187260, 187260, 50000, 800000) \
    X(nmpImproving, 46, 46, -40, 200) \
    X(probCutImproving, 66, 66, 0, 120) \
    /* history updates */ \
    X(bonusMult, 133, 133, 40, 300) \
    X(bonusMax, 1379, 1379, 500, 3000) \
    X(malusMult, 968, 968, 300, 2000) \
    X(malusMax, 2244, 2244, 800, 4500) \
    X(lmrCont, 1305, 1305, 300, 3000) \
    X(histAge, 720, 720, 300, 1024) \
    X(lowPlyFill, 105, 105, 0, 400) \
    X(ttHitBonus, 142, 142, 20, 400) \
    X(ttHitMalus, 2240, 2240, 400, 6000) \
    X(evalDiffLow, 191, 191, 40, 500) \
    X(evalDiffHigh, 177, 177, 40, 500) \
    X(evalDiffMain, 10, 10, 0, 40) \
    X(evalDiffPawn, 14, 14, 0, 50) \
    X(ttMoveHit, 948, 948, 200, 2500) \
    X(ttMoveMiss, 786, 786, 200, 2500) \
    X(prevBase, 235, 235, -200, 800) \
    X(prevStat, 109, 109, 40, 400) \
    X(prevDepth, 59, 59, 0, 200) \
    X(prevDepthMax, 431, 431, 100, 1500) \
    X(prevCount, 200, 200, 0, 600) \
    X(prevEval, 152, 152, 0, 500) \
    X(prevEvalGap, 111, 111, 0, 300) \
    X(prevEval2, 153, 153, 0, 500) \
    X(prevEvalGap2, 64, 64, 0, 300) \
    X(prevMult, 148, 148, 40, 400) \
    X(prevOffset, 83, 83, -50, 250) \
    X(prevMax, 1217, 1217, 400, 3500) \
    X(prevCont, 286, 286, 60, 800) \
    X(prevMain, 212, 212, 40, 700) \
    X(prevPawn, 329, 329, 60, 1000) \
    X(bonusTtMove, 378, 378, 0, 1200) \
    X(malusOffset, 235, 235, -200, 800) \
    X(quietBonus, 903, 903, 300, 2400) \
    X(quietMalus, 1168, 1168, 300, 3000) \
    X(quietMalusDecay, 922, 922, 600, 1024) \
    X(captBonus, 1423, 1423, 400, 3500) \
    X(prevMalus, 704, 704, 100, 2200) \
    X(captMalus, 1380, 1380, 400, 3500) \
    X(lowPlyBonus, 734, 734, 200, 2200) \
    X(contBonus, 795, 795, 200, 2200) \
    X(pawnBonus, 1056, 1056, 300, 3000) \
    X(pawnMalus, 423, 423, 80, 1600) \
    /* correction history */ \
    X(corrScale, 1024, 1024, 400, 1700) \
    X(corrRate, 1057, 1057, 300, 2400) \
    X(contCorr2, 8335, 8335, 0, 25000) \
    X(contCorr6, 6237, 6237, 0, 20000) \
    X(contCorrNone, 76511, 76511, -200000, 300000) \
    X(pawnCorr, 14120, 14120, 2000, 30000) \
    X(minorCorr, 9650, 9650, 2000, 25000) \
    X(nonPawnCorr, 12401, 12401, 2000, 30000) \
    X(nonPawnCorrRate, 179, 179, 60, 400) \
    X(minorCorrRate, 144, 144, 40, 320) \
    X(contCorrRate2, 124, 124, 20, 320) \
    X(contCorrRate4, 70, 70, 0, 240) \
    X(contCorrRate6, 32, 32, 0, 160) \
    X(corrNoBest, 19, 19, 4, 48) \
    /* time management, stopping rule */ \
    X(tmFallPrev, 230, 230, 60, 500) \
    X(tmFallIter, 110, 110, 0, 320) \
    X(tmStable, 1712, 1712, 1200, 2400) \
    X(tmInstability, 2229, 2229, 600, 4200) \
    X(tmEffort, 714, 714, 500, 960) \
    X(tmNext, 50, 50, 20, 90)

// The budget of a move is fixed before its first node is searched, so these two follow the
// planned time instead: shallow up to 12 milliseconds, deep from 120.
#define ADAPTIVE_BUDGET(X) \
    X(tmOptimum, 1536, 1024, 600, 3000) \
    X(tmMaximum, 1024, 1024, 500, 4000)

// Blending window, as a base-2 logarithm of searched nodes in 1/256 steps
constexpr int ShallowNodes = 16 * 256;  // 64 thousand
constexpr int DeepNodes    = 21 * 256;  // 2 million

// The same for the planned time of a move
constexpr double ShallowMs = 12;
constexpr double DeepMs    = 120;

// Time management at any time control without periods: the least number of moves to plan ahead
// when short of time, the milliseconds that are never touched, whether to plan with the measured
// lag of the clock, and the share of the clock that a move gets in games without an increment,
// in 1/1024 of what upstream's formula calls 1. Upstream's values are 0, 0, 0 and 0.
#define ADAPTIVE_CLOCK(X) \
    X(tmHorizon, 25, 0, 50) \
    X(tmReserve, 90, 0, 400) \
    X(tmLag, 1, 0, 1) \
    X(tmShare, 563, 0, 1600)

// Fixed point log2: exact at powers of two, linear in between. Integer arithmetic keeps
// the search reproducible on every platform.
inline int log2_nodes(u64 n) {
    if (n < 256)
        return 0;
    const int m = int(msb(n));
    return 256 * m + int((n >> (m - 8)) & 255);
}

#ifdef BOBBY_TUNE

// Products of parameters stay within 32 bits for the values in use, but not for every value
// that tuning may try
using Product = i64;

// In tuning builds every parameter is a UCI option
extern bool Enabled;
extern int  ShallowEnd, DeepStart;

    #define X(name, shallow, deep, min, max) extern int shallow_##name;
ADAPTIVE_PARAMS(X)
ADAPTIVE_BUDGET(X)
    #undef X
    #define X(name, value, min, max) extern int name;
ADAPTIVE_CLOCK(X)
    #undef X

struct Values {
    bool deep = true;  // the upstream search, unmodified

    #define X(name, shallow, deep, min, max) int name = deep;
    ADAPTIVE_PARAMS(X)
    #undef X

    void blend(u64 nodes) {
        const int range = std::max(DeepStart - ShallowEnd, 1);
        const int w =
          Enabled ? std::clamp((DeepStart - log2_nodes(nodes)) * 256 / range, 0, 256) : 0;
        deep = w == 0;
    #define X(name, shallow, dp, min, max) name = dp + (shallow_##name - dp) * w / 256;
        ADAPTIVE_PARAMS(X)
    #undef X
    }
};

#else

using Product = int;

inline bool Enabled = true;

    #define X(name, value, min, max) constexpr int name = value;
ADAPTIVE_CLOCK(X)
    #undef X

template<int Shallow, int Deep>
struct Param {
    int v = Deep;

    constexpr      operator int() const { return v; }
    constexpr void blend(int w) { v = Deep + (Shallow - Deep) * w / 256; }
};

template<int Value>
struct Param<Value, Value> {
    constexpr      operator int() const { return Value; }
    constexpr void blend(int) { }
};

struct Values {
    bool deep = true;  // the upstream search, unmodified

    #define X(name, shallow, deep, min, max) [[no_unique_address]] Param<shallow, deep> name;
    ADAPTIVE_PARAMS(X)
    #undef X

    void blend(u64 nodes) {
        [[maybe_unused]] const int w =
          Enabled
            ? std::clamp((DeepNodes - log2_nodes(nodes)) * 256 / (DeepNodes - ShallowNodes), 0, 256)
            : 0;
        deep = w == 0;
    #define X(name, shallow, dp, min, max) name.blend(w);
        ADAPTIVE_PARAMS(X)
    #undef X
    }
};

#endif

// Factors for the planned and the longest time of a move, given its plan in milliseconds and the
// share of them to apply
struct Budget {
    double weight = 0.0;  // how far the values for short games apply

#define X(name, shallow, deep, min, max) double name = 1.0;
    ADAPTIVE_BUDGET(X)
#undef X

    Budget(double plannedMs, double share) {
        if (plannedMs >= DeepMs)
            return;
        weight = std::clamp(share, 0.0, 1.0)
               * std::min(
                   std::log(DeepMs / std::max(plannedMs, 1.0)) / std::log(DeepMs / ShallowMs), 1.0);
#ifdef BOBBY_TUNE
    #define X(name, shallow, deep, min, max) name += weight * (shallow_##name - deep) / deep;
#else
    #define X(name, shallow, deep, min, max) name += weight * (shallow - deep) / deep;
#endif
        ADAPTIVE_BUDGET(X)
#undef X
    }
};

}  // namespace Stockfish::Adaptive

#endif  // #ifndef ADAPTIVE_H_INCLUDED
