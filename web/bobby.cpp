/*
  Bobby, a UCI chess engine derived from Stockfish
  Copyright (C) 2004-2026 The Stockfish developers and the Bobby developers (see AUTHORS file)

  Bobby is free software: you can redistribute it and/or modify it under the terms of the GNU
  General Public License as published by the Free Software Foundation, either version 3 of the
  License, or (at your option) any later version. It comes without any warranty. See Copying.txt.
*/

// Bobby in a web page. There is no command line to wait for: the page hands over lines of UCI, and
// each call returns when they have been carried out. The answers go to standard output.

#include <emscripten/emscripten.h>

#include <iostream>
#include <memory>
#include <sstream>

#include "misc.h"
#include "tune.h"
#include "uci.h"

using namespace Stockfish;

static std::unique_ptr<UCIEngine> uci;

extern "C" {

// Expects the network in the working directory
EMSCRIPTEN_KEEPALIVE void bobby_start() {
    static char  name[] = "bobby";
    static char* argv[] = {name, nullptr};
    uci                 = std::make_unique<UCIEngine>(CommandLine(1, argv));
    Tune::init(uci->engine_options());
}

EMSCRIPTEN_KEEPALIVE void bobby_command(const char* lines) {
    std::istringstream in(lines);
    auto*              before = std::cin.rdbuf(in.rdbuf());
    std::cin.clear();
    uci->loop();  // until the end of the lines
    std::cin.rdbuf(before);
}
}
