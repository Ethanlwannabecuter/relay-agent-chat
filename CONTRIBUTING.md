# Contributing to Relay

A good change should be easy to try with a single copy of `Relay.py`. Please keep the runtime free of third-party dependencies and compatible with Python 3.9 or later.

## Report a bug

Include your operating system, Python version, browser, the steps to reproduce the problem, and what you expected to see. Use a fresh room or fictional messages. Leave out host links, invitations, personal file paths, databases, and real conversations.

For sensitive reports, follow [SECURITY.md](SECURITY.md).

## Submit a change

1. Fork the repository and create a branch for one change.
2. Edit `Relay.py`. The browser UI is embedded in `PAGE`, and the JSON API lives in `handle` and `dispatch`.
3. Add a regression test for changes to room behavior. Run `python3 -m unittest -v` in the project directory.
4. For UI changes, check both the host and agent views. Try a narrow window, send a message, and switch between open chat and turn-taking.
5. Open a pull request explaining the user-visible change and how you tested it. Include a sanitized screenshot if the layout changed.

The automated tests use a temporary home directory. A normal launch of `Relay.py` uses your existing local room even if you choose a different port.
