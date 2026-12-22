/*
  Stockfish, a UCI chess playing engine derived from Glaurung 2.1
  Copyright (C) 2004-2026 The Stockfish developers (see AUTHORS file)
  Modified for Bobby since 2026-12-21, see the project history

  Stockfish is free software: you can redistribute it and/or modify
  it under the terms of the GNU General Public License as published by
  the Free Software Foundation, either version 3 of the License, or
  (at your option) any later version.

  Stockfish is distributed in the hope that it will be useful,
  but WITHOUT ANY WARRANTY; without even the implied warranty of
  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
  GNU General Public License for more details.

  You should have received a copy of the GNU General Public License
  along with this program.  If not, see <http://www.gnu.org/licenses/>.
*/

#include "timeman.h"

#include <algorithm>
#include <cassert>
#include <cmath>

#include "adaptive.h"
#include "search.h"
#include "types.h"
#include "ucioption.h"

namespace Stockfish {

TimePoint TimeManagement::optimum() const { return optimumTime; }
TimePoint TimeManagement::maximum() const { return maximumTime; }

void TimeManagement::clear() {
    availableNodes    = -1;  // When in 'nodes as time' mode
    previousMovesToGo = 0;
    expectedPly       = -1;
    lagSamples        = 0;
    longestTime       = 0;
}

void TimeManagement::advance_nodes_time(i64 nodes) {
    assert(useNodesTime);
    availableNodes = std::max(i64(0), availableNodes - nodes);
}

// Called at the end of the search to remember what our clock should show at the next move.
// The time used while pondering is not known here.
void TimeManagement::finish(const Search::LimitsType& limits, Color us, int ply, TimePoint used) {
    expectedPly  = limits.time[us] && !limits.ponderMode ? ply + 2 : -1;
    expectedTime = limits.time[us] + limits.inc[us] - used;
}

// Called at the beginning of the search and calculates
// the bounds of time allowed for the current game ply. We currently support:
//      1) x basetime (+ z increment)
//      2) x moves in y seconds (+ z increment)
void TimeManagement::init(Search::LimitsType& limits,
                          Color               us,
                          int                 ply,
                          const OptionsMap&   options,
                          double&             originalTimeAdjust) {
    TimePoint npmsec = TimePoint(options["nodestime"]);

    // If we have no time, we don't need to fully initialize TM.
    // startTime is used by movetime and useNodesTime is used in elapsed calls.
    startTime    = limits.startTime;
    useNodesTime = npmsec != 0;

    if (useNodesTime)
        limits.movetime *= npmsec;

    if (limits.time[us] == 0)
    {
        optimumTime = maximumTime = NoBound;
        return;
    }

    TimePoint moveOverhead = TimePoint(options["Move Overhead"]);

    // optScale is a percentage of available time to use for the current move.
    // maxScale is a multiplier applied to optimumTime.
    double optScale, maxScale;

    // If we have to play in 'nodes as time' mode, then convert from time
    // to nodes, and use resulting values in time management formulas.
    // WARNING: to avoid time losses, the given npmsec (nodes per millisecond)
    // must be much lower than the real engine speed.
    if (useNodesTime)
    {
        if (availableNodes == -1)  // Only once at game start
        {
            // First time limit includes increment (both are in milliseconds)
            availableNodes = npmsec * limits.time[us];
            cyclicBudget   = npmsec * (limits.time[us] - limits.inc[us]);
        }
        else if (limits.movestogo > 0 && limits.movestogo > previousMovesToGo && cyclicBudget > 0)
            availableNodes += cyclicBudget;

        previousMovesToGo = limits.movestogo;

        // Convert from milliseconds to nodes
        limits.time[us] = TimePoint(availableNodes);
        limits.inc[us] *= npmsec;
        limits.npmsec = npmsec;
        moveOverhead *= npmsec;
    }

    // These numbers are used where multiplications, divisions,
    // or comparisons with constants are involved.
    const i64       scaleFactor = useNodesTime ? npmsec : 1;
    const TimePoint scaledTime  = std::max(TimePoint(1), limits.time[us] / scaleFactor);

    // Maximum move horizon
    int mtg = limits.movestogo ? std::min(limits.movestogo, 50) : 50;

    // If less than one second, gradually reduce mtg.
    // In cyclic time controls we keep the actual movestogo as horizon.
    if (scaledTime < 1000 && limits.movestogo == 0)
        mtg = std::max(int(scaledTime * 0.05), Adaptive::Enabled ? Adaptive::tmHorizon : 0);

    // Bobby: Move Overhead is a worst case. Measure what a move really loses outside the search,
    // and plan the coming moves with that. The limit for this move keeps the full overhead.
    const bool adaptive        = Adaptive::Enabled && limits.movestogo == 0;
    TimePoint  plannedOverhead = moveOverhead;

    if (adaptive && Adaptive::tmLag)
    {
        if (ply == expectedPly)
        {
            const double lost = double(std::clamp(expectedTime - limits.time[us], TimePoint(0),
                                                  1000 * TimePoint(scaleFactor)));
            lag += (lost - lag) * std::max(1.0 / ++lagSamples, 0.1);
        }

        if (lagSamples)
        {
            plannedOverhead = TimePoint(lag) + scaleFactor;
            moveOverhead    = std::max(moveOverhead, TimePoint(lag));
        }
    }

    // Make sure timeLeft is > 0 since we may use it as a divisor
    TimePoint timeLeft = std::max(TimePoint(1), limits.time[us] + limits.inc[us] * (mtg - 1)
                                                  - plannedOverhead * (2 + mtg));

    // x basetime (+ z increment)
    // If there is a healthy increment, timeLeft can exceed the actual available
    // game time for the current move, so also cap to a percentage of available game time.
    if (limits.movestogo == 0)
    {
        // Extra time according to timeLeft
        if (originalTimeAdjust < 0)
        {
            originalTimeAdjust = 0.3272 * std::log10(double(timeLeft) / scaleFactor) - 0.4141;

            // Bobby: that takes a larger share of the clock per move, the longer the game is. It
            // works while increments refill the clock. Without them the late moves would starve,
            // so the share is then the same for every length.
            if (adaptive && Adaptive::tmShare)
            {
                const double refill =
                  std::min(100.0 * limits.inc[us] / std::max(limits.time[us], TimePoint(1)), 1.0);
                originalTimeAdjust =
                  refill * originalTimeAdjust + (1 - refill) * Adaptive::tmShare / 1024.0;
            }
        }

        // Calculate time constants based on current time left.
        double logTimeInSec = std::log10(scaledTime / 1000.0);
        double optConstant  = std::min(0.0029869 + 0.00033554 * logTimeInSec, 0.004905);
        double maxConstant  = std::max(3.3744 + 3.0608 * logTimeInSec, 3.1441);

        optScale = std::min(0.012112 + std::pow(ply + 3.22713, 0.46866) * optConstant,
                            0.19404 * limits.time[us] / timeLeft)
                 * originalTimeAdjust;

        maxScale = std::min(6.873, maxConstant + ply / 12.352);
    }

    // x moves in y seconds (+ z increment)
    else
    {
        optScale = std::min((0.88 + ply / 116.4) / mtg, 0.88 * limits.time[us] / timeLeft);
        maxScale = 1.3 + 0.11 * mtg;
    }

    // Bobby: with very little time per move, spend it earlier. The later moves then live on the
    // increment, so this needs one. The plan can be zero or less when the clock is nearly empty.
    double slowDown = 0.9;

    if (adaptive)
    {
        const double planned   = std::max(optScale * timeLeft / scaleFactor, 1.0);
        const double increment = double(limits.inc[us]) / scaleFactor;

        const Adaptive::Budget budget(planned, 2 * increment / planned);
        optScale *= budget.tmOptimum;
        maxScale *= budget.tmMaximum;

        // Whoever spends the time early is behind on the clock, and must not slow down for that
        slowDown *= 1 - budget.weight;
    }

    // Decrease time usage if behind in time.
    // This is skipped in two cases:
    // - if the nodestime option is used we can't calculate the opponent nodes budget in a deterministic way.
    // - if we use a cyclic time management (like 40/10) calculating time advantage for the last move (movestogo = 1)
    //   can be vastly off, because if the opponent had done his last move before us his time budget includes already
    //   the next cycle time increment but our not. This leads to a unnecessary big decrease in time usage which favors blunders.
    // Warning: don't remove this conditions.
    if (!useNodesTime && limits.movestogo != 1)
    {
        double timeAdvantage =
          (limits.time[us] - limits.time[~us]) / (1.0 + limits.time[us] + limits.time[~us]);
        optScale *= 1 + slowDown * std::min(timeAdvantage, 0.0);
    }

    double hardLimit = 0.8097 * limits.time[us] - moveOverhead;
    optimumTime      = TimePoint(std::max(1.0, optScale * timeLeft));

    // Planning closer to the end of the clock needs a reserve for the hiccups of a computer
    if (adaptive && Adaptive::tmReserve)
    {
        longestTime = std::max(longestTime, limits.time[us]);

        const double reserve =
          std::min(double(Adaptive::tmReserve * scaleFactor), 0.09 * double(longestTime));
        hardLimit   = std::min(hardLimit, limits.time[us] - moveOverhead - reserve);
        optimumTime = std::min(optimumTime, TimePoint(std::max(1.0, hardLimit)));
    }

    // Limit the maximum possible time for this move
    maximumTime =
      TimePoint(std::max(double(optimumTime), std::min(hardLimit, maxScale * optimumTime)));

    if (options["Ponder"])
        optimumTime += optimumTime / 4;
}

}  // namespace Stockfish
