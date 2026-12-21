# Tasks

## 1. Commands that stream and stop (P003-C01-AC5, AC3)

- [x] 1.1 [cloud agent] `shell.py`: the command script in its own process group with its id on stderr behind a marker (design D2), the stop commands (D3), 5 minutes for a streamed command and 30 seconds for the post (D5); verify unit tests for the script, the marker taken out of the output, and the `setsid` fallback (exit code 127)
- [x] 1.2 [cloud agent] `instances.py`: an exec that yields stdout and stderr chunks as they come and its exit code, with the limits; the post path and the limit stop the process group (D3); verify tests with the fake API server's exec (chunks in order, limit reached, output cap)
- [x] 1.3 [cloud agent] `console_socket.py` and its route: `log_socket.py`'s checks (signed-in user, Origin, user's token), the change token in the command message, the worker thread and queue, a heartbeat after 20 s without output, a stop message, the entry recorded in the console state (D1, D4, D6); verify tests: refused without sign-in, from another Origin and without the debugger role; output streamed in order; stop sends `kill -INT` then `kill -KILL` as execs with the user's token; heartbeat; entry on reload

## 2. The page (P003-C01-AC5)

- [x] 2.1 [cloud agent] `templates/console.html`, `static/instance.js`, `static/instance.css`: output appended as it comes, prompt disabled and Stop instead of Run while a command runs, Ctrl+C sends the stop, the form posts when the socket is not there (D7); verify a test that the page still has the posting form and the socket URL, and the existing console tests

## 3. Documents

- [x] 3.1 [cloud agent] PRD-003 capabilities: P003-C01-AC3 (5 minutes, 30 seconds without JavaScript) and new AC5 (output as it comes, Stop and Ctrl+C); verify `openspec validate --all --strict`
- [x] 3.2 [cloud agent] README (the console's limits and Stop), runbook step 12 (`tail -f` then Ctrl+C instead of `sleep 60`); verify the README states only what V-lines show or says "expected"
- [x] 3.3 [cloud agent] `docs/DECISIONS.md`: D52 (streamed console, stop as its own exec) and D53 (5 minutes streamed, 30 seconds posted; supersedes D39's command limit); verify the lines exist and D39 is not rewritten

## 4. On the cluster

- [x] 4.1 [Azure] (V36; first-line delay not measured separately: the numbers came about 2 s apart) Deploy the console; on an instance of each sample app, `command -v setsid`; the scenarios "Output as it comes", "Silent command" (`sleep 90`) and "Ctrl+C on tail -f" with the processes page; record in verification with the measured delay of the first line
- [ ] 4.2 [Azure] (V36: stops audited and SIGINT-ignored case confirmed; outcome at the 5-minute limit still to see on the page) "Long command" (`sleep 600` stopped at 5 minutes) and "Command that ignores SIGINT"; `AKSAudit` shows each command and each stop under the owner; record in verification; archive the change
