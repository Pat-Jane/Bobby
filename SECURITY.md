# Security

Bobby reads UCI commands from standard input, plus the network, tablebase and option files it is told to use. It opens no network connections.

If you find a way to make it read or write memory it should not, or run something it should not, please report it privately through [GitHub's security advisories](https://github.com/__OWNER__/Bobby/security/advisories/new) and not in a public issue. Include the commands or files that trigger it and the output of `bobby compiler`.

Only the latest release is supported. If the problem also exists in Stockfish, say so in the report, so that it can be passed on to its developers before it becomes public.

The network file is part of the program: a crafted network can crash the engine. Load networks only from sources you trust.
